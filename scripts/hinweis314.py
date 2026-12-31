"""Fotohinweis und Betreiberauftritt im separaten, temporären Labor testen."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, Failure, attach, check, process
from scripts.mitgliedsprobe38 import SITE, account
from scripts.mobileprobe39 import pair
from scripts.sessionprobe310 import Client
from scripts.twinprobe313 import configure, control
from labor_restore import install


def trial(folder,trust=None,schema=False):
    validate=None
    if schema:
        from jsonschema import Draft202012Validator
        document=json.loads((ROOT/"docs/Mitglieder-App.openapi.json").read_bytes())
        validate=Draft202012Validator(document)

    def send(op,**data):
        result=client.call(op,**data)
        if validate is not None:
            method=document["paths"]["/v1/"+op]["post"]
            for block,value in ((method["requestBody"],dict(data,version=1)),
                                (method["responses"]["200"],result)):
                spec=block["content"]["application/json"]["schema"]
                check(validate.evolve(schema=spec).is_valid(value),f"Schemaverletzung bei {op}")
        return result

    # Maximalgröße und schlecht komprimierbare, reproduzierbare Testpixel.
    pixels=b"".join(hashlib.sha256(str(i).encode("ascii")).digest() for i in range(7200))
    photo=dict(width=320,height=240,rgb=base64.urlsafe_b64encode(pixels).decode("ascii"))
    logo=base64.b64encode(bytes((16,84,108,255))*96*96).decode("ascii")
    brand=dict(format="shapemygym.brand/1",site=SITE,operator="Beispielstudio Nord",
               name="Beispielstudio",accent="#10546C",logo=logo)
    msg=dict(topic="device",subject="Ergometer",body="Das Pedal ruckelt.",photo=photo,
             request_id="bild-314-senden")
    src=folder/"Erster Stand"
    src.mkdir()
    with process(ROOT,src,"server",seed_date="2026-12-27") as server, attach(server,ROOT,src) as (mgr,info):
        mgr.call("studio.brandSet",_site=SITE,revision=0,confirmed=True,request_id="markenprofil-314",
                 profile=brand)
        configure(server,True,channels=["app"])
        client=Client(pair(account(mgr,"mitglied"),"Bildtest"),trust)
        owner=send("home")["brand"]
        check(owner["name"]==brand["name"] and owner["logo"]==brand["logo"],"Studioauftritt fehlt")
        mid=send("message",**msg)["id"]
        check(send("message",**msg)["duplicate"],"Doppelte Meldung")
        entry,=send("home")["mailbox"]["items"]
        check(entry["photo"] and entry["id"]==mid,"Fotovermerk fehlt")
        check("image" not in send("inbox",id=mid),"Bild ohne Einwilligung in die Einzelabfrage")
        image=send("inbox",id=mid,photo=True)["image"]
        check(image.startswith("data:image/png;base64,") and len(image)>300000,"Bildgröße oder Format")
        check(mgr.call("ops.photo",_site=SITE,id=mid)["image"]==image,"Bild der App und Leitung unterscheiden sich")
        mgr.call("ops.photo",_site="Sued",id=mid,expect=(403,))
        stranger=Client(pair(account(mgr,"gast"),"Gast"),trust)
        stranger.call("inbox",id=mid,photo=True,status=403)
        twin=control(server,"export")
        check(len(twin["events"])==1 and twin["events"][0]["event"]=="message","Zwillingssignal")
        for raw in (json.dumps(twin),json.dumps(mgr.call("ops.view",_site=SITE)),json.dumps(entry)):
            check(photo["rgb"][:48] not in raw and "data:image/" not in raw,"Bild in Listen oder Spiegel")
        configure(server,False,channels=["app"])
        archive=src/"daten"/"Labor3"/"Sicherungen"/mgr.call("backup",_site=SITE)["name"]

    dst=folder/"Wiederherstellung"
    check(install(1,archive,dst) is None,"Freies Zielverzeichnis")
    with process(ROOT,dst,"server") as server, attach(server,ROOT,dst) as (mgr,_):
        client=Client(pair(account(mgr,"mitglied"),"Rückspiel"),trust)
        check(send("home")["brand"]==owner,"Studioauftritt nach Wiederherstellung")
        check(send("inbox",id=mid,photo=True)["image"]==image,"Unverändertes PNG nach Wiederherstellung")
        params=dict(id=mid,request_id="entfernen-314",confirmed=True)
        check(mgr.call("ops.removePhoto",_site=SITE,**params)["removed"],"Bild entfernen")
        check(mgr.call("ops.removePhoto",_site=SITE,**params)["duplicate"],"Doppelte Entfernung")
        check(send("message",**msg)["duplicate"],"Senden nach Bildlöschung")
        check("photo" not in send("inbox",id=mid)["items"][0],"Bild nach Entfernung zurückgekehrt")
        client.call("inbox",id=mid,photo=True,status=400)
    return dict(passed=True,manager=info["managerVersion"],simulator=info["simulatorVersion"],
                tls=client.tls,schemaValidation=schema,bytesRGB=len(pixels),singleSignal=True,
                brandAndPhotoRestored=True,repeatAndDelete=True,otherAccountAndSiteDenied=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust",type=Path,help="Zertifikat für optionalen lokalen TLS-Test")
    parser.add_argument("--schema",action="store_true",help="Mit jsonschema in der Entwicklungsumgebung prüfen")
    args=parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="ShapeMyGym Bild ") as tmp:
            report=trial(Path(tmp),args.trust,args.schema)
        print(json.dumps(report,indent=2))
    except Failure as err:
        sys.exit("Hinweisprobe fehlgeschlagen. "+str(err))
    except Exception:
        sys.exit("Hinweisprobe abgebrochen. Paket, Testprofil und Laufzeit prüfen.")
