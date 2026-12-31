"""Verwaltungsfunktionen im direkten Partnerprofil. Keine RFID/TAN in der Studioakte."""
from . import access, providers_wire as wire, wellpass_api as api
from .common import AppError, audit, ensure, now, one, rows


def _membership(manager, site, member):
    if manager.backend.local:
        return "WP-" + str(member)
    return f"SMG-{manager.studio}-{site}-{member}"


def _profile(manager, c, data, recover):
    if manager.backend.local:
        profile = wire.registration(c["site"], c["member_id"])
        ensure(recover or data.get("code") == profile["membership"]["verificationTAN"],
               "Test-TAN 123456789 eingeben.")
    else:
        profile = {k: data.get(k) for k in ("firstName", "lastName", "gender", "email")}
        profile["membership"] = dict(membershipType="CORPORATE_FITNESS", startOfContract=c["start"],
                                     membershipId=_membership(manager, c["site"], c["member_id"]),
                                     verificationTAN=data.get("code"))
    if recover:
        profile["membership"].pop("verificationTAN")
    return api._profile(profile, register=not recover)


def _begin(db, key, cid):
    # Die Markierung überlebt auch einen Prozessabbruch nach externer Annahme.
    ensure(not one(db, "SELECT 1 FROM meta WHERE key=?", (key,)),
           "Ungeklärter Auftrag. Erst die bestehende Zuordnung bei Wellpass prüfen.",
           code="PARTNER_ACCOUNT")
    db.execute("INSERT INTO meta VALUES(?,?)", (key, str(cid)))
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    ensure(one(db, "SELECT 1 FROM meta WHERE key=? AND value=?", (key, str(cid))),
           "Der Auftrag wurde zwischenzeitlich abgeglichen. Die Ansicht aktualisieren.")


def _send(db, key, c, action, *args):
    _begin(db, key, c["id"])
    try:
        return action(*args)
    except api.Error as exc:
        if exc.status in (400, 401, 403, 404, 429):
            # Eindeutige Ablehnung. Bei Timeout, Konflikt oder unklarem Resultat gesperrt lassen.
            db.execute("DELETE FROM meta WHERE key=?", (key,))
            db.commit()
        raise


def _link(manager, db, ctx, client, c, data, recover):
    site, member = c["site"], c["member_id"]
    fields = {"contract_id"}
    if not manager.backend.local:
        fields.update(("firstName", "lastName", "gender", "email"))
    if not recover:
        fields.add("code")
    ensure(set(data) <= fields)
    if access._linked(db, c):
        return {"linked": True}
    profile = _profile(manager, c, data, recover)
    key = f"wp.link.{site}.{member}"
    if recover:
        pending = one(db, "SELECT value FROM meta WHERE key=?", (key,))
        ensure(not pending or pending["value"] == str(c["id"]), "Den ursprünglichen Vertrag auswählen.")
        account = client.lookup(profile)
    else:
        account = _send(db, key, c, client.register, profile)
    ensure(not one(db, """SELECT 1 FROM access_links WHERE site=? AND network='wellpass'
                AND (reference=? OR member_id=?)""", (site, account, member)),
           "Abweichende Zuordnung bei Wellpass. Bitte Vertragsdaten prüfen.", code="PARTNER_ACCOUNT")
    db.execute("INSERT INTO access_links VALUES(?,?,?,?,?)", (site, member, "wellpass", account, now()))
    db.execute("DELETE FROM meta WHERE key=?", (key,))
    audit(db, ctx, "access.wpRecover" if recover else "access.link", f"Wellpass · Vertrag {c['id']}")
    return {"linked": True}


def _expiring(manager, db, site, client, data):
    ensure(set(data) == {"endDateFrom", "endDateTo"})
    entries = client.expiring(data["endDateFrom"], data["endDateTo"])
    by_owner = {}
    for c in rows(db, """SELECT c.id,c.member_id,l.reference FROM contracts c JOIN access_links l
                       ON c.member_id=l.member_id AND c.site=l.site AND c.kind=l.network
                       WHERE c.site=? AND c.kind='wellpass'""", (site,)):
        pair = c["reference"], _membership(manager, site, c["member_id"])
        by_owner.setdefault(pair, []).append(c["id"])
    out = []
    for row in entries:
        found = by_owner.get((row["accountId"], row["membershipId"]), ())
        if len(found) == 1:
            out.append(dict(contract_id=found[0], end=row["end"]))
    out.sort(key=lambda x: (x["end"], x["contract_id"]))
    return dict(contracts=out, unmatched=len(entries)-len(out))


def _cards(db, client, c, account, tag):
    key = f"wp.card.{c['site']}.{c['member_id']}"
    existing = client.rfids(account)
    if tag:
        if not existing:
            _send(db, key, c, client.add_rfid, account, tag)
            existing = client.rfids(account)
        ensure(len(existing) == 1 and existing[0]["rfid"].lower() == tag["rfid"].lower()
               and existing[0].get("tagFormat") == tag["tagFormat"],
               "Die Kartenliste weicht ab. Bitte vor einer Änderung beim Testanbieter prüfen.")
    if existing:
        db.execute("DELETE FROM meta WHERE key=?", (key,))
    return len(existing)


def handle(manager, db, ctx, action, data):
    site = ctx["site"]
    local = manager.backend.local
    ensure(site in manager.backend.visits and
           (ctx["role"] in access.FRONT or (local and action == "link" and ctx["role"] == "member")),
           "Wellpass ist für dieses Profil nicht verfügbar.", code="ACCESS_DENIED", status=403)
    client = manager.backend.visits[site]
    if action == "wpExpiring":
        return _expiring(manager, db, site, client, data)
    c = access._contract(db, ctx, data.get("contract_id"))
    ensure(c["kind"] == "wellpass", "Wellpass-Vertrag wählen.")
    if action in ("wpRecover", "link"):
        return _link(manager, db, ctx, client, c, data, recover=action == "wpRecover")
    link = one(db, "SELECT reference FROM access_links WHERE site=? AND member_id=? AND network='wellpass'",
               (site, c["member_id"]))
    ensure(link, "Zuerst ein Wellpass-Testkonto verknüpfen.")
    account = link["reference"]
    tag = None
    if action == "wpBenefit":
        ensure(local and set(data) == {"contract_id", "scenario"}
               and data["scenario"] in ("active", "ending", "expired", "future", "plus1", "network"),
               "Testfälle sind nur im lokalen Profil verfügbar.", code="ACCESS_DENIED", status=403)
        local._control("/v1/wpBenefit", dict(site=site, accountId=account, scenario=data["scenario"]))
    elif action == "wpRfid":
        ensure(set(data) == {"contract_id", "rfid", "tagFormat"} and data["tagFormat"] is not None)
        tag = api._tags([dict(rfid=data["rfid"], tagFormat=data["tagFormat"])])[0]
    else:
        ensure(action == "wpLookup" and set(data) == {"contract_id"})
    validity = client.benefit(account, _membership(manager, site, c["member_id"]))
    count = _cards(db, client, c, account, tag)
    if action != "wpLookup":
        audit(db, ctx, "access."+action, f"Wellpass · Vertrag {c['id']}")
    return dict(linked=True, rfidCount=count, **validity)


def failure(action, exc):
    if isinstance(exc, api.Error) and exc.code == "invalidInput":
        message = {"wpRfid": "Kartenwert in Hexadezimalpaaren eingeben, z. B. 0x1234. Kartentyp prüfen.",
                   "wpExpiring": "Zeitraum in der Form JJJJ-MM-TT und Reihenfolge der Daten prüfen.",
                   "wpRecover": "Ursprüngliche Testkontodaten eingeben."}.get(
                       action, "Testprofil und neunstellige Test-TAN prüfen.")
    elif isinstance(exc, api.Error) and exc.status == 429:
        message = "Das Anfragelimit von Wellpass ist erreicht. Bitte den Abgleich später erneut versuchen."
    elif action == "link":
        message = "Zuordnung bei Wellpass prüfen. Nach einem Abbruch das Konto über den Abruf abgleichen."
    elif action == "wpRfid":
        message = "Karte nicht bestätigt. Bitte erst die Zuordnung abrufen und den Testzugang prüfen."
    else:
        message = "Wellpass-Abgleich fehlgeschlagen. Testzugang, Standort und Zuordnung prüfen."
    return AppError(message, code="PARTNER_ACCOUNT")
