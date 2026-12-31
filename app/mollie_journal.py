"""Korrekturen im Partnerprofil. Alle Buchungen laufen in der Transaktion der Verwaltung."""
import json
from . import finance
from .common import ensure, one, now, audit, strict_json

REFUND_REVIEW = "Forderung nach Erstattung prüfen"
RETURN_REVIEW = "Forderung nach Rückbuchung prüfen"
CREDIT_REVIEW = "Guthaben nach Rückbuchung prüfen"


def _key(aid):
    return "mollie.corrections." + str(aid)


def known(db, aid):
    obj = one(db,"SELECT value FROM meta WHERE key=?",(_key(aid),))
    return strict_json(obj["value"]) if obj else {}


def total(corrections):
    # Ein negativer Einzelbetrag kennzeichnet eine aufgehobene Rückbuchung.
    return sum(max(value,0) for value in corrections.values())


def bind(db, site, aid, payment_id):
    duplicate = one(db,"""SELECT 1 FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
                          JOIN meta m ON m.key='mollie.id.'||a.id WHERE m.value=? AND i.site=?""",
                    (payment_id,site))
    ensure(not duplicate,"Diese Zahlung gehört bereits zu einem anderen Vorgang.",code="PROVIDER_MISMATCH")
    db.execute("INSERT INTO meta(key,value) VALUES(?,?)",("mollie.id."+str(aid),payment_id))


def record(db, ctx, aid, old, current):
    """Änderungen einzeln dokumentieren, keine Buchung löschen oder überschreiben."""
    a, invoice = finance._attempt(db,ctx,aid)
    ensure(ctx["role"] in finance.STAFF and a["status"] in ("paid","returned","refunded"))
    if current == old:
        return a["status"]
    iid = a["invoice_id"]
    active = total(current)
    any_returns = any(key.startswith("chb_") and n>0 for key,n in current.items())
    state = ("returned" if any_returns else "refunded") if active == a["amount"] else "paid"
    paid = invoice["paid"] - active + total(old)
    ensure(paid >= 0 and active <= a["amount"])
    entries = one(db,"SELECT COUNT(*) AS n FROM fin_ledger WHERE attempt_id=?", (aid,))["n"]
    for key, cents in sorted(current.items()):
        if old.get(key) == cents:
            continue
        if key.startswith("re_"):
            label = "Erstattung"
        else:
            label = "Rückbuchung" if cents > 0 else "Rückbuchung aufgehoben"
            if cents < 0 and key not in old:
                # Bereits aufgehoben, bevor der erste Abgleich erfolgt ist.
                entries += 1
                finance._book(db,iid,f"Rückbuchung {entries}",-cents,aid)
        entries += 1
        finance._book(db,iid,f"{label} {entries}",cents,aid)
    review = invoice["review"]
    if review in ("", REFUND_REVIEW, RETURN_REVIEW, CREDIT_REVIEW, "Erstattung prüfen"):
        if paid > invoice["amount"] - invoice["credit"]:
            review = CREDIT_REVIEW
        elif paid == invoice["amount"] - invoice["credit"]:
            review = ""
        elif active:
            review = RETURN_REVIEW if any_returns else REFUND_REVIEW
        elif not any(total(strict_json(row[0])) for row in db.execute(
                """SELECT m.value FROM fin_attempts a JOIN meta m ON m.key='mollie.corrections.'||a.id
                   WHERE a.invoice_id=? AND a.id<>?""",(iid,aid))):
            review = ""
    finance._update(db,iid,paid=paid,review=review,stage=0)
    db.execute("UPDATE fin_attempts SET status=?,updated=? WHERE id=?", (state,now(),aid))
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (_key(aid),json.dumps(current,sort_keys=True,separators=(",",":"))))
    audit(db,ctx,"finance.correction",f"Vorgang {aid} · Korrektursaldo {active} Cent")
    return state


def reversible(previous):
    return len(previous)==1 and any(k.startswith("chb_") and n>0 for k,n in previous.items())


def simulate(local, site, order, previous, data):
    """Nur die lokale Gegenstelle erzeugt das Ergebnis. Der Manager fragt es anschließend ab."""
    target = data.get("result")
    ensure(local and target in ("refunded","returned","reversed"))
    if target=="reversed":
        ensure(reversible(previous) and "amount" not in data)
        cents=total(previous)
    else:
        ensure(not previous)
        cents=data.get("amount",order.cents)
    answer=local._control("/v1/correction",dict(site=site,txn=order.reference,invoice=order.invoice,
                          method=order.method,amount=order.cents,target=target,correction=cents))
    ensure(answer.get("ok") is True)
