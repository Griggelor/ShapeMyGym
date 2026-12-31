"""Abgleich von Mitgliedsvorgängen und Sperre ausgegebener Testausweise."""
import re
import time

from . import operations as store
from .common import audit, bound, ensure


def handle(db,ctx,op,d):
    mid,site=ctx.get("member_id"),ctx["site"]
    ensure(ctx["role"]=="member" and mid,"Nur mit einem Mitgliedskonto verfügbar.",
           code="ACCESS_DENIED",status=403)
    bound(db,ctx,"members",mid)
    ensure(type(d.get("version")) is int and d["version"]==1,"Version der Mitgliederschnittstelle prüfen.")
    owner=[ctx["user"],mid]
    if op=="member.binding":
        ensure(set(d)=={"version"})
        return dict(binding=store._digest([site,*owner]))
    rid=d.get("request_id")
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid),"Vorgangskennung prüfen.")
    key=store._digest([*owner,rid])
    if op=="member.receipt":
        ensure(set(d)=={"request_id","version"},"Nur die Vorgangskennung übergeben.")
        # Nur eine Zustandsauskunft. Kein Lesen von ursprünglichen Nutzdaten.
        found=store._get(db,site,"appReceipt",key)
        return dict(version=1,status="confirmed" if found else "unconfirmed")
    ensure(op=="member.lockTickets" and db.in_transaction and set(d)=={"request_id","version","confirmed"}
           and d["confirmed"] is True,"Bitte das Trennen und Sperren bestätigen.")
    previous=store._get(db,site,"appLock",key)
    if previous:return dict(previous,duplicate=True)
    count=db.execute("""DELETE FROM access_tickets WHERE site=? AND used=0 AND expires>=?
        AND contract_id IN (SELECT id FROM contracts WHERE site=? AND member_id=?)""",
        (site,time.time(),site,mid)).rowcount
    result=dict(version=1,tickets=count)
    store._save(db,site,"appLock",key,result)
    audit(db,ctx,op,f"Ungenutzte Ausweise zurückgezogen · {count}")
    return result
