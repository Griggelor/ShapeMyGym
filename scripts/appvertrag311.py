"""Fachwege über echtes HTTPS mit synthetischen Konten gegen zwei App-Verträge prüfen."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, process, attach, check, one
from scripts.pilotprobe311 import Client,portal,profile,SITES


def extends(section, name, current, previous):
    """Optionale Erweiterungen aus 1.3 bis 1.5 vom unveränderten Grundvertrag trennen."""
    if current==previous:return True
    if not isinstance(current,dict) or not isinstance(previous,dict):return False
    if section=="responses" and name=="Error413":
        return dict(current,description=previous.get("description"))==previous
    if section=="schemas" and name in ("ExportRequest","PersonalData") and "part" not in previous.get("properties",{}):
        base=deepcopy(current)
        keys={"part","snapshot"}
        if name=="ExportRequest":
            for key in keys:
                base.get("dependentSchemas",{}).pop(key,None)
        else:
            keys.update(("counts","more"))
            for key in ("dependentRequired","if","then","else"):
                base.pop(key,None)
            profile=base["properties"]["data"]["properties"]["profile"]
            if profile.get("type")!=["object","null"]:return False
            profile["type"]="object"
        for key in keys:
            if not base["properties"].pop(key,None):return False
        return base==previous
    extensions={"Privacy":"reviews", "Home":"brand", "MessageRequest":"photo", "Message":"photo",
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
                    actual=deepcopy(docs[0][part].get(name))
                    if name=="/v1/privacy" and "PrivacyQuery" not in older["components"]["schemas"]:
                        query=deepcopy(docs[0]["components"]["schemas"]["PrivacyQuery"])
                        for prop in ("reviews","before"):
                            query["properties"].pop(prop)
                        query.pop("dependentRequired")
                        check(query==older["components"]["schemas"]["V1"],"Grundvertrag der Auskunft geändert")
                        schema=actual["post"]["requestBody"]["content"]["application/json"]["schema"]
                        check(schema=={"$ref":"#/components/schemas/PrivacyQuery"},"Auskunftsanfrage prüfen")
                        schema["$ref"]="#/components/schemas/V1"
                    check(actual==value,"Geänderter Weg im früheren Vertrag")
                else:
                    check(all(extends(name,k,docs[0][part][name].get(k),v) for k,v in value.items()),"Geänderte bisherige Definition")
        docs.append(older)
    if validate:
        from jsonschema import Draft202012Validator
        validators=[Draft202012Validator(doc) for doc in docs]
    else:
        validators=None
    with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,folder) as (mgr,version):
            rows=[row for site in SITES for row in exercise(mgr,site,trust,docs,validators)]
    return dict(passed=True,schemaValidation=validate,manager=version["managerVersion"],contracts=rows)


def response_schema(doc,slot):
    if "$ref" in slot:
        prefix="#/components/responses/"
        check(slot["$ref"].startswith(prefix),"Lokale Fehlerantwort erforderlich")
        slot=doc["components"]["responses"][slot["$ref"][len(prefix):]]
    return slot["content"]["application/json"]["schema"]


def exercise(mgr,site,trust,docs,validators):
    walked=[set() for _ in docs]
    pairs=[0 for _ in docs]
    errors=[{} for _ in docs]

    def compare(op,d,answer,status=200):
        path="/v1/"+op
        for i,doc in enumerate(docs):
            if path not in doc["paths"]:continue
            if op=="privacy" and d and "reviews" in d and "PrivacyQuery" not in doc["components"]["schemas"]:
                continue
            if op=="exportData" and d and "part" in d and "part" not in doc["components"]["schemas"]["ExportRequest"]["properties"]:
                continue
            post=doc["paths"][path]["post"]
            slots=[(post["responses"][str(status)],answer)]
            if status==200:
                slots.insert(0,(post["requestBody"],d))
            for slot,data in slots:
                schema=response_schema(doc,slot)
                if validators:
                    problem=next(validators[i].evolve(schema=schema).iter_errors(data),None)
                    if problem:
                        raise ValueError(f"{site} · {op} · HTTP {status} · Schema {problem.validator} · {len(problem.path)} Ebenen")
            if status==200:
                walked[i].add(path)
                pairs[i]+=1
            else:
                errors[i][str(status)]=errors[i].get(str(status),0)+1

    def write(action,rid,**payload):
        return mgr.call("ops."+action,_site=site,request_id="contract-311-"+site+"-"+rid,**payload)

    def send(op,**d):
        if op not in ("login","link","signin","ticket","logout"):d["version"]=1
        result=client.call(op,**d)
        compare(op,d,result)
        if op in ("signin","link"):client.token=result["device"]
        elif op=="logout":client.token=""
        return result

    user=portal(mgr,site,True)
    state=mgr.call("state",_site=site)
    member=one(state["members"],email=profile(site)["login"]+"@example.invalid")
    tariff=one(state["tariffs"],kind="monthly")
    contract=mgr.call("studio.contract",_site=site,member_id=member["id"],tariff_id=tariff["id"],
                      confirm="yes",request_id="contract-311-create-"+site)
    mgr.call("finance.pay",_site=site,invoice_id=contract["invoice_id"],method="card",
             request_id="contract-311-pay-"+site)
    client=Client(user.call("devices.open",_site=site),trust)
    send("signin",**profile(site))
    send("home")
    send("logout")
    grant=user.call("devices.pair",_site=site,label="Vertragsprobe")
    send("link",code=grant["code"])
    home=send("home")
    check(home["site"]==site,"Standort der App")
    card=one(home["passes"],id=contract["id"])
    check(not card["reason"],"Vertrag nicht bereit")
    body=json.dumps(dict(version=1))
    for status,raw,media in ((400,"{}","application/json"),(413,None,"application/json"),
                             (415,body,"text/plain")):
        # Bei einer abgewiesenen Größe schließt der Dienst vor dem Lesen des Inhalts.
        result=client.request("home",raw,status,media=media,declared=32769 if status==413 else None)
        check(result.get("code") and result.get("error"),"Fehlerantwort fehlt")
        compare("home",None,result,status)
    send("ticket",contract_id=card["id"])
    course=next(x for x in home["courses"] if not x["position"] and x["booked"]<x["capacity"])
    cid=course["id"]
    send("booking",id=cid,revision=course["revision"],request_id="contract-311-book",intent="book")
    send("calendar",id=cid,revision=one(send("home")["courses"],id=cid)["revision"])
    mid=send("message",request_id="contract-311-message",topic="device",subject="Rad",body="Pedal prüfen")["id"]
    task=write("triage","triage",id=mid,category="device",confirmed=True,member_id=member["id"])
    target=dict(id=mid,task_id=task["task_id"])
    write("draft","draft",**target,body="Wir prüfen es.",revision=0)
    write("draft","review",**target,reviewed=True,revision=1)
    write("postReply","reply",**target,confirmed=True,revision=2)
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
    page=send("exportData",sections=["profile","contracts","bookings","training"],month="2026-12",confirmed=True,part=1)
    check(page["site"]==site and page["part"]==1 and not page["more"] and page["counts"]["profile"]==1
          and len(page["snapshot"])==64,"Unvollständige Teilauskunft")
    for _ in range(2):
        deletion=send("deletion",confirmed=True,previous=0,request_id="contract-311-delete")
    send("receipt",request_id="contract-311-delete")
    send("privacy")
    task=write("triage","assign-deletion",id=deletion["id"],category="other",confirmed=True,member_id=member["id"])
    write("close","close-deletion",id=deletion["id"],note="Interne Prüfung")
    write("deletionDecision","review-photo",id=deletion["id"],task_id=task["task_id"],
          area="photos",reason="empty",revision=0,confirmed=True)
    status=send("privacy",reviews=True)
    areas=one(status["reviews"]["items"],id=deletion["id"])["areas"]
    check(status["request"]["state"]=="closed" and one(areas,area="photos")["result"]=="done"
          and one(areas,area="finance")["result"]=="pending","Gespräch und Bereichsentscheidung getrennt prüfen")
    send("home")
    send("logout")
    check(all(set(doc["paths"])==walked[i] for i,doc in enumerate(docs)),"Vertrag nicht vollständig durchlaufen")
    check(all(result=={"400":1,"413":1,"415":1} for result in errors),"Fehlerantworten unvollständig")
    return [dict(site=site,version=doc["info"]["version"],routes=len(walked[i]),pairs=pairs[i],
                 errors=errors[i]) for i,doc in enumerate(docs)]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust",required=True,type=Path,help="PEM-Vertrauensanker für das lokale Labor")
    parser.add_argument("--previous",type=Path,help="Eigene frühere Mitglieder-App.openapi.json")
    parser.add_argument("--schema",action="store_true",help="Zusätzlich mit jsonschema 4 in einer Entwicklungsumgebung prüfen")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="App Vertrag ") as tmp:
        print(json.dumps(probe(Path(tmp),args.trust,args.previous,args.schema)))
