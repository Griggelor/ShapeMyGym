"""Fachwege über echtes HTTPS mit synthetischen Konten gegen zwei App-Verträge prüfen."""
from pathlib import Path
import argparse
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, process, attach, check, one
from scripts.mitgliedsprobe38 import SITE,account,write
from scripts.pilotprobe311 import Client,portal,profile


def extends(section, name, current, previous):
    """Nur die fünf optionalen 1.3-Felder zulassen, bestehende Definitionen unverändert prüfen."""
    if current==previous:return True
    if not isinstance(current,dict) or not isinstance(previous,dict):return False
    if section=="responses" and name=="Error413":
        return dict(current,description=previous.get("description"))==previous
    extensions={"Home":"brand", "MessageRequest":"photo", "Message":"photo",
                "ConversationRequest":"photo", "Mailbox":"image"}
    if section!="schemas" or name not in extensions:return False
    key=extensions[name]
    if key in previous.get("properties",{}) or key in current.get("required",[]):return False
    props=current.get("properties",{}).copy()
    if key not in props:return False
    del props[key]
    base=dict(current,properties=props)
    if name=="MessageRequest" and set(base.get("dependentSchemas",{}))=={"photo"}:
        del base["dependentSchemas"]
    return base==previous


def probe(folder,trust,previous=None,validate=False):
    docs=[json.loads((ROOT/"docs/Mitglieder-App.openapi.json").read_bytes())]
    if previous:
        older=json.loads(previous.read_bytes())
        for part in ("paths","components"):
            for name,value in older[part].items():
                if part=="paths":
                    check(docs[0][part].get(name)==value,"Geänderter Weg im früheren Vertrag")
                else:
                    check(all(extends(name,k,docs[0][part][name].get(k),v) for k,v in value.items()),"Geänderte bisherige Definition")
        docs.append(older)
    if validate:
        from jsonschema import Draft202012Validator
        validators=[Draft202012Validator(doc) for doc in docs]
    walked=[set() for _ in docs]
    pairs=[0 for _ in docs]

    def compare(op,d,answer):
        path="/v1/"+op
        for i,doc in enumerate(docs):
            if path not in doc["paths"]:continue
            post=doc["paths"][path]["post"]
            if validate:
                for slot,data in ((post["requestBody"],d),(post["responses"]["200"],answer)):
                    schema=slot["content"]["application/json"]["schema"]
                    validator=validators[i].evolve(schema=schema)
                    problem=next(validator.iter_errors(data),None)
                    if problem:
                        # Keine Werte oder vollständigen Fehlertexte ausgeben.
                        raise ValueError(f"{op} · Schema {problem.validator} · {len(problem.path)} Ebenen")
            walked[i].add(path)
            pairs[i]+=1

    def send(op,**d):
        if op not in ("login","link","signin","ticket","logout"):d["version"]=1
        result=client.call(op,**d)
        compare(op,d,result)
        if op in ("signin","link"):client.token=result["device"]
        elif op=="logout":client.token=""
        return result

    with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,folder) as (mgr,version):
            user=portal(mgr,SITE,True)
            client=Client(user.call("devices.open",_site=SITE),trust)
            send("signin",**profile(SITE))
            send("home")
            send("logout")
            member=account(mgr,"mitglied")
            grant=member.call("devices.pair",_site=SITE,label="Vertragsprobe")
            send("link",code=grant["code"])
            home=send("home")
            card=next(x for x in home["passes"] if not x["reason"])
            send("ticket",contract_id=card["id"])
            course=next(x for x in home["courses"] if not x["position"] and x["booked"]<x["capacity"])
            cid=course["id"]
            send("booking",id=cid,revision=course["revision"],request_id="contract-311-book",intent="book")
            send("calendar",id=cid,revision=one(send("home")["courses"],id=cid)["revision"])
            mid=send("message",request_id="contract-311-message",topic="device",subject="Rad",body="Pedal prüfen")["id"]
            task=write(mgr,"triage","triage",id=mid,category="device",confirmed=True,member_id=1)
            target=dict(id=mid,task_id=task["task_id"])
            write(mgr,"draft","draft",**target,body="Wir prüfen es.",revision=0)
            write(mgr,"draft","review",**target,reviewed=True,revision=1)
            write(mgr,"postReply","reply",**target,confirmed=True,revision=2)
            send("inbox",id=mid)
            send("read",id=mid,revision=1,request_id="contract-311-read")
            send("followup",id=mid,revision=1,body="Danke.",request_id="contract-311-followup")
            send("inbox",id=mid)
            wid=send("logWorkout",step="start",revision=0,request_id="contract-311-start")["id"]
            send("logWorkout",id=wid,step="add",revision=1,request_id="contract-311-entry",
                 kind="strength",name="Rudern",reps=9,grams=25000)
            send("workout",withTemplate=True)
            send("logWorkout",id=wid,step="finish",revision=2,confirmed=True,request_id="contract-311-end")
            send("workout")
            send("progress",days=28)
            send("privacy")
            send("exportData",sections=["profile","contracts","bookings","training"],month="2026-12",confirmed=True)
            for _ in range(2):
                send("deletion",confirmed=True,previous=0,request_id="contract-311-delete")
            send("receipt",request_id="contract-311-delete")
            send("privacy")
            send("home")
            send("logout")
    check(all(set(doc["paths"])==walked[i] for i,doc in enumerate(docs)),"Vertrag nicht vollständig durchlaufen")
    return dict(passed=True,schemaValidation=validate,manager=version["managerVersion"],contracts=[
        dict(version=doc["info"]["version"],routes=len(walked[i]),pairs=pairs[i]) for i,doc in enumerate(docs)])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust",required=True,type=Path,help="PEM-Vertrauensanker für das lokale Labor")
    parser.add_argument("--previous",type=Path,help="Eigene frühere Mitglieder-App.openapi.json")
    parser.add_argument("--schema",action="store_true",help="Zusätzlich mit jsonschema 4 in einer Entwicklungsumgebung prüfen")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="App Vertrag ") as tmp:
        print(json.dumps(probe(Path(tmp),args.trust,args.previous,args.schema)))
