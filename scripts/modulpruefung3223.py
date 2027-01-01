"""Reproduzierbares Verzeichnis der Modulgrenzen. Liest ausschließlich Quelltexte."""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import diagnostics, app319, link_protocol, mobile, settings322, storage3223, webassets3223 as web

DEST=ROOT/"docs"/"MODULVERZEICHNIS3223.json"
LAB={"lab","lab_store","lab_bridge322","link_server","link_trial","link_manager","manager_node",
     "simulator","twin","labor_restore"}
LANGUAGES={".py",".js",".html",".css",".java",".swift"}
TABLE=re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE|TABLE(?: IF NOT EXISTS)?)\s+([A-Za-z_][A-Za-z_0-9]*)",re.I)
JS_CALL=re.compile(r"""\b(?:call|api|post|request|fetch)\s*\(\s*(?:["']([a-zA-Z0-9_./-]+)["']\s*([+,)]))?""")
STORE=re.compile(r"\b(localStorage|sessionStorage|indexedDB|caches|SharedPreferences|UserDefaults|FileManager|openDatabase)\b")
VAR=re.compile(r"SHAPEMYGYM_[A-Z0-9_]+|NOTIFY_SOCKET|WATCHDOG_PID")
OPS={"execute","executemany","executescript","one","rows","connect","backup"}
FILES={"open","read_text","write_text","read_bytes","write_bytes","unlink","rename","mkdir",
       "rmdir","rmtree","copyfile","copy2","mkstemp","NamedTemporaryFile","TemporaryDirectory",
       "replace_status","remove_status"}


def source_paths(root):
    for p in root.glob("*.py"):
        yield p
    for p in (root/"app").rglob("*.py"):
        yield p
    for p in (root/"web").rglob("*"):
        if p.suffix in LANGUAGES:
            yield p
    for sub,ext in (("android/app/src/main/java","*.java"),("ios/Sources","*.swift")):
        yield from (root/"mobile"/sub).rglob(ext)
    yield root/"mobile/android-offline/OfflineActivity.java"


def is_lab(name):
    return name in LAB or name.startswith("sim_")


def owner(name):
    path=Path(name)
    if name.startswith("mobile/"):
        return "Mitglieder-App"
    if name.startswith("web/"):
        f=name[4:]
        if f in web.SHARED:return "Gemeinsame Darstellung"
        if f in web.MEMBER or f.startswith(("app319.","native311.")):return "Mitglieder-App"
        if f in web.LAB or f.startswith("edge316."):return "Studio und Labor"
        if f in web.MANAGER:return "Verwaltung"
        return "Betriebsoberfläche"
    if is_lab(path.stem) or path.stem in ("edge316_client","standort316"):
        return "Studio und Labor"
    if name=="mitglieder319.py":return "Mitglieder-App"
    if path.stem in ("aggregator_lab","providers_local","wellpass_local"):
        return "Testpartner"
    return "Backend"


def collect_py(text):
    tree=ast.parse(text)
    imports=set()
    calls={}
    tables=set()
    variables=set()
    constants=set()
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports.update(x.name for x in node.names)
        elif isinstance(node,ast.ImportFrom):
            base=("app." if node.level else "")+(node.module or "")
            if base.rstrip(".") in ("app","scripts"):
                imports.update(base.rstrip(".")+"."+x.name for x in node.names)
            else:
                imports.add(base)
        elif isinstance(node,ast.Constant) and isinstance(node.value,str):
            if VAR.fullmatch(node.value):variables.add(node.value)
            if re.match(r"\s*(SELECT|INSERT|DELETE|UPDATE|CREATE|REPLACE)\b",node.value,re.I):
                tables.update(v.lower() for v in TABLE.findall(node.value)
                              if v.upper() not in ("SET","OR","IF"))
        elif isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name) and target.id.isupper():
                    constants.add(target.id)
        elif isinstance(node,ast.Call):
            name=getattr(node.func,"attr",getattr(node.func,"id",""))
            if name in OPS or name in FILES or name in ("getenv","get","pop","replace"):
                dotted=ast.unparse(node.func)
                if name in ("get","pop") and not dotted.startswith("os.environ."):continue
                if name=="replace" and dotted!="os.replace":continue
                if name=="connect" and dotted in ("socket.connect","sock.connect"):continue
                if name in ("getenv","get","pop"):
                    name="environment"
                calls.setdefault(name,[]).append(node.lineno)
        elif isinstance(node,ast.Subscript) and isinstance(node.value,ast.Attribute):
            if ast.unparse(node.value)=="os.environ":
                calls.setdefault("environment",[]).append(node.lineno)
    return dict(imports=sorted(imports),tables=sorted(tables),constants=sorted(constants),
                variables=sorted(variables),locations={k:sorted(set(v)) for k,v in calls.items()})


def collect_client(text,ext):
    locations={}
    calls=set()
    assets=set()
    for no,line in enumerate(text.splitlines(),1):
        for storage in set(STORE.findall(line)):
            locations.setdefault(storage,[]).append(no)
        if ext==".js":
            for m in JS_CALL.finditer(line):
                literal,tail=m.groups()
                if not literal or tail=="+":
                    locations.setdefault("dynamicCall",[]).append(no)
                if literal:
                    calls.add(literal+("*" if tail=="+" else ""))
        if ext==".html":
            assets.update(re.findall(r"""(?:src|href)=["'](?:/static/)?([\w./-]+\.(?:js|css))["']""",line))
    return dict(assets=sorted(assets),calls=sorted(calls),locations=locations)


def journal_markers(text):
    """Nur registrierte Schlüsselnamen übernehmen, unbekannte Werte nicht ausgeben."""
    markers={}
    for node in ast.parse(text).body:
        if not isinstance(node,ast.Assign) or not isinstance(node.value,ast.Constant):
            continue
        value=node.value.value
        if not isinstance(value,str) or not value.startswith(storage3223.JOURNAL):
            continue
        for target in node.targets:
            if isinstance(target,ast.Name):
                name=target.id
                markers[name]=value if storage3223.JOURNAL_KEYS.get(name)==value else None
    return markers


def inspect(root=ROOT):
    files={}
    markers={}
    for path in sorted(source_paths(root)):
        name=path.relative_to(root).as_posix()
        if path.is_symlink() or root.resolve() not in path.resolve().parents:
            raise ValueError("Verknüpfte Quelle prüfen")
        text=path.read_text(encoding="utf-8-sig")
        if name=="app/kontrolljournal330.py":
            markers=journal_markers(text)
        info=collect_py(text) if path.suffix==".py" else collect_client(text,path.suffix)
        files[name]=dict(owner=owner(name),**{k:v for k,v in info.items() if v})
    # Auch Hilfsprogramme und Starter gehören zur Inventur. Keine Werte lesen.
    extra=set()
    for path in [*(root/"scripts").glob("*.py"),*root.glob("*.sh"),*root.glob("*.cmd")]:
        if path.is_symlink() or root.resolve() not in path.resolve().parents:
            raise ValueError("Verknüpfte Quelle prüfen")
        text=path.read_text(encoding="utf-8-sig")
        extra.update(re.findall(r"\bSHAPEMYGYM_[A-Z0-9_]*[A-Z0-9]\b",text))
    registry=dict(
        startupReferences=sorted(extra),
        member=dict(version=1,entry="web/member.html",files=sorted(web.MEMBER),routes=mobile.ROUTES),
        testSeat=dict(version=1,entry="mitglieder319.py",prefix=app319.PREFIX,routes=app319.ROUTES),
        diagnostics=dict(operationNames=sorted(diagnostics.OPS)),
        manager=dict(entry="web/index.html",files=sorted(web.MANAGER),version=link_protocol.MANAGER_VERSION),
        lab=dict(entry="web/sim/index.html",files=sorted(web.LAB),version=link_protocol.V,
                 storage=link_protocol.STORAGE,features=list(link_protocol.REQUIRED)),
        profiles=dict(version=settings322.FORMAT,fields=settings322.profile_fields()),
        process=settings322.process_registry(),
        storage=dict(version=1,areas={k:dict(title=v[0],owner=v[1]) for k,v in storage3223.AREAS.items()},
                     prefixes=[storage3223.PROFILE,storage3223.BRAND,*storage3223.SITE_PREFIXES,storage3223.JOURNAL],
                     journal=dict(owner="kontrolljournal330",scope="instance",keys=markers)))
    return dict(format="shapemygym.module/1",counts=dict(Counter(i["owner"] for i in files.values())),
                registry=registry,files=files)


def problems(report):
    files=report["files"]
    errors=[]
    routes=report["registry"]["member"]["routes"]
    allowed=set(routes.values()) | {key.removeprefix("/v1/") for key in routes} | {"member.*"}
    for name,item in files.items():
        if item["owner"]=="Backend" and name.startswith("app/"):
            for target in item.get("imports",()):
                if not target.startswith("app."):continue
                dep=target.split(".")[1]
                if is_lab(dep) and not (name=="app/server.py" and dep=="lab_bridge322"):
                    errors.append(name+" → "+target)
        if item["owner"]=="Mitglieder-App" and name.startswith("web/"):
            ops=allowed|{"/v1/*","/v1/check"} if name=="web/app319.js" else allowed
            for call in item.get("calls",()):
                if call not in ops:
                    errors.append(name+" → "+call)
    reg=report["registry"]
    if reg["profiles"].get("fields")!=settings322.profile_fields():
        errors.append("Standortfelder und Fotogrenzen")
    process=reg.get("process",{})
    if process!=settings322.process_registry() or set(reg["startupReferences"])-process.keys():
        errors.append("Zuständigkeiten der Startvariablen")
    for item in files.values():
        for key in item.get("variables",()):
            if key not in process:
                errors.append("Unbekannte Startvariable "+key)
    storage=reg["storage"]
    if storage.get("prefixes")!=[storage3223.PROFILE,storage3223.BRAND,*storage3223.SITE_PREFIXES,storage3223.JOURNAL]:
        errors.append("Speicherpräfixe")
    if storage.get("journal")!=dict(owner="kontrolljournal330",scope="instance",keys=storage3223.JOURNAL_KEYS):
        errors.append("Kontrolljournal · Speicherschlüssel und Geltungsbereich")
    tables=files.get("app/kontrolljournal330.py",{}).get("tables",())
    if not {"head","events"}.issubset(tables):
        errors.append("Kontrolljournal · Tabellen")
    for path,op in routes.items():
        if not path.startswith("/v1/") or not (op.startswith("member.") or op in
                ("devices.signin","devices.activate","devices.logout","access.issue")):
            errors.append("App-Route "+path)
    if reg["testSeat"]["routes"]!={**routes,"/v1/check":"devices.check"}:
        errors.append("Testplatz-Schnittstelle")
    member=set(reg["member"]["files"])
    manager=set(reg["manager"]["files"])
    lab=set(reg["lab"]["files"])
    if member & manager != web.SHARED or lab & (member|manager):
        errors.append("Dateigrenzen")
    for group,names in (("member",member),("manager",manager),("lab",lab)):
        entry=reg[group]["entry"]
        links=set(files[entry].get("assets",[]))
        expected=names-{entry[4:]}
        if group=="lab":
            expected={k for k in expected if not k.startswith("sim/twin.") and not k.endswith(".ttf")}
        if links!=expected:
            errors.append(entry+" → "+", ".join(sorted(links^expected)))
    for name in member:
        if name.endswith(".js"):
            loc=files["web/"+name].get("locations",{})
            blocked={"localStorage","indexedDB","openDatabase"}
            if name not in ("shell.js","recovery.js"):
                blocked.add("sessionStorage")
            if set(loc)&blocked:
                errors.append(name+" → lokaler Speicher")
    return sorted(errors)


def encoded(report):
    return json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+"\n"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="Geprüften Quellstand neu erfassen")
    args=parser.parse_args()
    data=inspect()
    violations=problems(data)
    if violations:
        raise SystemExit("Modulgrenzen prüfen\n"+"\n".join(violations))
    if args.write:
        DEST.write_text(encoded(data),encoding="utf-8")
    elif not DEST.exists() or DEST.read_text(encoding="utf-8")!=encoded(data):
        raise SystemExit("Das Modulverzeichnis weicht vom Quellstand ab. Änderungen vor Übernahme prüfen.")
    print("OK ·",len(data["files"]),"Quelldateien · Modulgrenzen und Verzeichnis geprüft.")


if __name__=="__main__":
    main()
