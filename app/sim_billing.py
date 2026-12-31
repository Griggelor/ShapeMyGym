"""Spielzeit für SEPA und Mahnwesen. Nur die Verwaltung schreibt ins Nebenbuch.

Das Labor koordiniert Warteschlange und Verwaltungsbuchungen per Quittung. Die Spielwelt gibt niemals einen Mahnentwurf frei.
"""
import secrets
from contextlib import contextmanager, nullcontext
from datetime import timedelta

from . import finance, providers, sim_actions, studio
from .common import AppError, berlin, ensure, one, rows, sim_time, today


def _guard(db, ctx):
    sim_actions._guard(db, ctx)
    ensure(db.in_transaction and one(db, "SELECT 1 FROM meta WHERE key='sim.slot'"),
           "Der Spielbetrieb benötigt einen separaten Spielstand und eine Schreibtransaktion.")


@contextmanager
def _step(db):
    """Fachliche Sperren betreffen einen Schritt. Technische Fehler gehen an den Server."""
    db.execute("SAVEPOINT spiel_beitrag")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK TO spiel_beitrag")
        raise
    finally:
        db.execute("RELEASE spiel_beitrag")


def enroll(db, ctx, contract_id, emit):
    """Einmaliges Testmandat nach Erstzahlung eines automatisch erzeugten Abos."""
    _guard(db, ctx)
    item = one(db, """SELECT id FROM contracts c WHERE id=? AND site=?
                   AND kind IN ('monthly','flex','u18') AND status='active'
                   AND request_id LIKE 'sim-%' AND price>0
                   AND NOT EXISTS (SELECT 1 FROM fin_mandates WHERE contract_id=c.id)""",
               (finance.number(contract_id), ctx["site"]))
    if not item or not finance.is_paid(db, item["id"]):
        return False
    try:
        with _step(db):
            finance.handle(db, ctx, "mandate", {"contract_id": item["id"]})
    except AppError:
        emit("billing.skipped", dict(code="MANDATE_BLOCKED", contract_id=item["id"]))
        return False
    emit("billing.mandate", dict(contract_id=item["id"], pilot=0))
    return True


def _pilot(db, ctx, b, emit):
    # Die Vorgeschichte enthält das Testmandat samt Vorinformation. Einzug und
    # Rückgabe folgen der Spieluhr. Die Finanzregeln werden dabei nie geändert.
    site = ctx["site"]
    tariff = one(db, """SELECT id,price+fee amount FROM tariffs
                     WHERE site=? AND enabled=1 AND kind IN ('flex','monthly') AND price+fee>0
                     ORDER BY (kind='flex') DESC,id DESC LIMIT 1""", (site,))
    if not tariff:
        emit("billing.skipped", dict(code="NO_TARIFF", pilot=1))
        return
    start = today()
    lead = finance.rules(db, site)["lead"]
    earlier = (berlin().date() - timedelta(days=lead)).isoformat() + "T09:00"
    ref = secrets.token_hex(12)
    try:
        with _step(db), (sim_time(earlier) if lead else nullcontext()):
            m = studio.handle(db, ctx, "member", {
                "name": "Musterfall SEPA", "email": f"spiel-{ref}@example.invalid"})
            c = studio.handle(db, ctx, "contract", {
                "member_id": m["id"], "tariff_id": tariff["id"], "start": start,
                "request_id": "sim-" + ref, "confirm": "yes"})
            finance.handle(db, ctx, "mandate", {"contract_id": c["id"]})
            finance.handle(db, ctx, "sepa_notice", {"invoice_id": c["invoice_id"]})
    except AppError:
        emit("billing.skipped", dict(code="PILOT_BLOCKED", pilot=1))
        return
    b.update(pilotInvoice=c["invoice_id"], pilotContract=c["id"])
    emit("billing.pilot", dict(invoice_id=c["invoice_id"], contract_id=c["id"],
                              pilot=1, amount=tariff["amount"], lead=lead))
    emit("billing.mandate", dict(contract_id=c["id"], pilot=1))


def _active_debit(db, ctx, b, aid, emit):
    a = one(db, """SELECT a.id attempt_id,a.amount,i.id invoice_id,i.contract_id
                FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
                WHERE a.id=? AND i.site=? AND a.method='sepa' AND a.status='paid'""",
            (aid, ctx["site"]))
    if a:
        a["pilot"] = int(a["invoice_id"] == b["pilotInvoice"])
    else:
        # Beispielsweise hat das Team die Rückgabe schon selbst gebucht.
        emit("billing.skipped", dict(code="ALREADY_CLOSED", attempt_id=aid))
    return a


def _plan(ctx, b, job, payment, emit):
    # Bei einer Störung exakt denselben Auftrag wiederholen. Auch eine später
    # geänderte Quote ändert eine schon beauftragte Testentscheidung nicht.
    try:
        delay = providers.return_delay(ctx["site"], job["seed"], job["debits"],
                                       job["rate"], job["forced"])
    except AppError:
        b["planning"].append(job)
        emit("billing.skipped", dict(code="PLAN_RETRY", **payment))
        return
    if delay:
        due = job["day"] + delay
        b["queue"].append(dict(return_day=due, attempt_id=job["attempt_id"]))
        emit("billing.scheduled", dict(return_day=due, **payment))


def _returns(db, ctx, b, day, emit):
    # Ein Versuch je offener Planung und Spieltag. Bereits überfällige
    # Rückgaben ebenfalls noch vor der Erzeugung neuer Mahnentwürfe buchen.
    retry, b["planning"] = b.get("planning", []), []
    for job in retry:
        a = _active_debit(db, ctx, b, job["attempt_id"], emit)
        if a:
            _plan(ctx, b, job, a, emit)
    remaining = []
    for job in b["queue"]:
        if job["return_day"] > day:
            remaining.append(job)
            continue
        a = _active_debit(db, ctx, b, job["attempt_id"], emit)
        if not a:
            continue
        try:
            with _step(db):
                result = finance.handle(db, ctx, "return", {"attempt_id": a["attempt_id"]})
                ensure(result["status"] == "returned", "Rückmeldung für Rückgabe ausstehend.")
        except AppError:
            remaining.append(job)
            emit("billing.skipped", dict(code="RETURN_RETRY", **a))
            continue
        b["returns"] += 1
        emit("billing.return", a)
    b["queue"] = remaining


def _payments(db, ctx, b, state, emit):
    # Das Journal erfasst auch Zahlungen aus der Verwaltung und verspätet
    # bestätigte Versuche. Eine bloße Einzugsanforderung ist noch kein Erfolg.
    end = db.execute("SELECT IFNULL(MAX(id),0) FROM fin_ledger").fetchone()[0]
    payments = rows(db, """SELECT a.id attempt_id,a.amount,i.id invoice_id,i.contract_id,
                        a.method,i.amount-i.paid-i.credit balance,l.id entry
                        FROM fin_ledger l JOIN fin_attempts a ON a.id=l.attempt_id
                        JOIN fin_invoices i ON i.id=l.invoice_id
                        WHERE l.id>? AND l.id<=? AND i.site=? AND l.code='Zahlung'
                        AND a.status='paid' ORDER BY l.id""",
                    (b["ledger"], end, ctx["site"]))
    settling = {}
    for p in payments:
        entry, balance, method = p.pop("entry"), p.pop("balance"), p.pop("method")
        p["pilot"] = int(p["invoice_id"] == b["pilotInvoice"])
        if not balance:
            settling[p["invoice_id"]] = (entry, p)
        if method != "sepa":
            continue
        b["debits"] += 1
        emit("billing.debit", p)
        # Die Rückgabequote gilt für normale Einzüge. Nur der allererste
        # Piloteinzug wird unabhängig von der Quote fest zurückgegeben.
        forced = bool(p["pilot"] and not b["pilotAttempt"])
        if forced:
            b["pilotAttempt"] = p["attempt_id"]
        job = dict(attempt_id=p["attempt_id"], seed=state["seed"], debits=b["debits"],
                   rate=state["returnRate"], forced=forced, day=state["day"])
        _plan(ctx, b, job, p, emit)
    # Auch bei mehreren Teilzahlungen nur den letzten Ausgleich melden.
    # Pro Tageslauf eine Sammelabfrage statt einer Journalabfrage je Zahlung.
    if settling:
        for iid, last in db.execute("""SELECT l.invoice_id,MAX(l.id) FROM fin_ledger l
                    JOIN fin_invoices i ON i.id=l.invoice_id
                    WHERE l.code='Rücklastschrift' AND i.site=? AND l.id<=?
                    GROUP BY l.invoice_id""", (ctx["site"], end)):
            if iid in settling and last < settling[iid][0]:
                emit("billing.settled", settling[iid][1])
    b["ledger"] = end


def _mail(db, ctx, b, emit):
    end = db.execute("SELECT IFNULL(MAX(id),0) FROM fin_mail").fetchone()[0]
    for m in rows(db, """SELECT m.id message_id,m.amount,m.stage,m.invoice_id,i.contract_id
                       FROM fin_mail m JOIN fin_invoices i ON i.id=m.invoice_id
                       WHERE m.id>? AND m.id<=? AND i.site=? ORDER BY m.id""",
                  (b["mail"], end, ctx["site"])):
        m["pilot"] = int(m["invoice_id"] == b["pilotInvoice"])
        if m["stage"]:
            b["drafts"] += 1
            emit("billing.draft", m)
        else:
            emit("billing.notice", m)
    b["mail"] = end


def daily(db, ctx, state, emit):
    """Ein Tageslauf je Standort und Spieltag. Aufruf innerhalb der Berliner Spielzeit."""
    _guard(db, ctx)
    day = state["day"]
    ensure(type(day) is int and day >= 1 and type(state["seed"]) is int and 1 <= state["seed"] <= 999999
           and type(state["returnRate"]) is int and 0 <= state["returnRate"] <= 100
           and type(state["pilot"]) is bool, "Spieltag und Rückgabequote prüfen.")
    if not state.get("billing"):
        state["billing"] = dict(site=ctx["site"], lastDay=0, queue=[],
            pilotInvoice=0, pilotContract=0, pilotAttempt=0, debits=0, returns=0, drafts=0,
            ledger=db.execute("SELECT IFNULL(MAX(id),0) FROM fin_ledger").fetchone()[0],
            mail=db.execute("SELECT IFNULL(MAX(id),0) FROM fin_mail").fetchone()[0])
    b = state["billing"]
    ensure(b["site"] == ctx["site"], "Falscher Standort für den Finanzlauf.")
    if day <= b["lastDay"]:
        return
    if state["pilot"] and not b["pilotInvoice"]:
        _pilot(db, ctx, b, emit)
        _mail(db, ctx, b, emit)
    _returns(db, ctx, b, day, emit)
    try:
        with _step(db):
            result = finance.handle(db, ctx, "run", {})
    except AppError:
        result = None
        emit("billing.skipped", dict(code="RUN_RETRY"))
    count = b["debits"]
    _mail(db, ctx, b, emit)
    _payments(db, ctx, b, state, emit)
    if result is not None:
        emit("billing.run", dict(result, debits=b["debits"] - count))
    b["lastDay"] = day
