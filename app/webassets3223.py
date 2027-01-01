"""Feste Auslieferungslisten für die lokalen Webdienste. Externe Pakete vor dem Start prüfen."""
import hashlib
from pathlib import Path
import re
import stat

from . import verwaltung325
from .common import AppError, ensure, strict_json
from .link_protocol import MANAGER_VERSION

PACKAGE = "MODUL.json"
MANIFEST = "SHA256SUMS.txt"
FORMAT = "shapemygym.web-package/1"
FRONTEND_DOCS = {"LICENSE.md", "DRITTKOMPONENTEN.md", "START.md"}
INVALID = "Bitte das vollständige, geprüfte Modulpaket auswählen."
MISMATCH = "Frontend und Backend sind nicht kompatibel. Ein Frontend für die Verwaltungs-API " + verwaltung325.CURRENT + " auswählen."

TYPES = {".ttf":"font/ttf",".html":"text/html",".css":"text/css",".js":"text/javascript"}
SHARED = frozenset("shell.js style.css feedback.css access.js".split())
MEMBER = SHARED | frozenset("""
    member.html member.js member.css interval.css interval.js privacy.js privacy.css
    recovery.js workout.js workout.css mail39.js mail39.css
""".split())
MANAGER = SHARED | frozenset("""
    index.html main.js ai.css ai.js altfaelle3222.css altfaelle3222.js analysis.css analysis.js
    assets37.css aufgaben321.css aufgaben321.js devices.js finance.js finanz319.css finanz319.js
    incidents.css incidents.js leitung319.css leitung319.js operations.css operations.js
    reception.js remote315.css remote315.js server315.css server315.js settings322.css
    settings322.js vertrag319.css vertrag319.js
""".split())
LAB = frozenset("sim/"+name for name in """
    index.html campaign.css campaign.js editor.js events.css events.js game.css game.js life.css
    life.js link.js play.css play.js replay.css replay.js series.css series.js training.css
    training.js ui.js variants.js wait.js world.js twin.html twin.css twin.js
    DMMono_400Regular.ttf DMSans_400Regular.ttf DMSans_700Bold.ttf SpaceGrotesk_700Bold.ttf
""".split())


def load(root,simulator,split):
    """Der Einzelplatz bietet auch die Mitgliedervorschau. Das getrennte Labor lädt nur die Spielwelt."""
    names = LAB if simulator and split else MANAGER | MEMBER | (LAB if simulator else frozenset())
    result = {}
    for name in sorted(names):
        path = Path(root)/name
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Verknüpfte Webdatei. Bitte die portable Kopie prüfen.")
        result[name] = path.read_bytes(),TYPES[path.suffix]
    return result


def member_files(assets):
    # Native Clients verwenden die App-API auch im Backend ohne Browserseiten.
    return {key:assets[key] for key in MEMBER} if assets else {}


def backend_descriptor():
    return dict(format=FORMAT,module="backend",version=MANAGER_VERSION,
                managerApi=list(verwaltung325.VERSIONS),memberApi="/v1/")


def frontend_descriptor(version):
    ensure(type(version) is str and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}",version),INVALID)
    return dict(format=FORMAT,module="frontend",version=version,
                managerApi="/api/v1",memberApi="/v1/")


def check_shell(data):
    """Prüft die Pfade der tatsächlich ausgelieferten Browseraufrufe."""
    paths = re.findall(rb"""fetch\(\s*['"](/(?:api|v)[^'"]*)['"]""",data)
    ensure(set(paths)=={verwaltung325.CURRENT.encode(),b"/v1/"},MISMATCH)


def checksums(files):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name,data in sorted(files.items())).encode("utf-8")


def _regular(path,directory=False):
    info=path.lstat()
    kind=stat.S_ISDIR if directory else stat.S_ISREG
    ensure(kind(info.st_mode) and not getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
           INVALID)
    if not directory:
        ensure(0<info.st_size<=4*1024*1024,INVALID)
        return path.read_bytes()


def _frontend(root):
    # Nur die ausdrücklich freigegebenen Namen laden. Aus der Prüfliste werden
    # keine Dateipfade übernommen. Der Server erhält die geprüften Bytes.
    _regular(root,True)
    _regular(root/"web",True)
    ensure({p.name for p in root.iterdir()}==FRONTEND_DOCS|{"web",PACKAGE,MANIFEST}
           and {p.name for p in (root/"web").iterdir()}==MANAGER|MEMBER,INVALID)
    files={PACKAGE:_regular(root/PACKAGE)}
    descriptor=strict_json(files[PACKAGE])
    ensure(type(descriptor) is dict and descriptor==frontend_descriptor(descriptor.get("version")),MISMATCH)
    backend=backend_descriptor()
    ensure(descriptor["managerApi"] in backend["managerApi"] and descriptor["memberApi"]==backend["memberApi"],
           MISMATCH)
    files.update((name,_regular(root/name)) for name in FRONTEND_DOCS)
    files.update(("web/"+name,_regular(root/"web"/name)) for name in MANAGER|MEMBER)
    check_shell(files["web/shell.js"])
    ensure(checksums(files)==_regular(root/MANIFEST),
           "Die Prüfsummen des Frontends stimmen nicht. Bitte das Paket erneut prüfen.")
    return {name:(files["web/"+name],TYPES[Path(name).suffix]) for name in MANAGER|MEMBER}


def manager_assets(root,frontend):
    """None lädt den gemeinsamen Lieferumfang, {} betreibt ausschließlich die API."""
    try:
        package=root/PACKAGE
        separate=package.exists() or package.is_symlink()
        ensure(separate or (root/"web").is_dir(),"Backend-Paket unvollständig. Bitte MODUL.json prüfen.")
        if separate:
            ensure(strict_json(_regular(package))==backend_descriptor(),
                   "Das Backend-Paket passt nicht zu diesem Dienst. Bitte die Version prüfen.")
        if frontend is not None:
            return _frontend(Path(frontend))
        return {} if separate else None
    except AppError:
        raise
    except OSError:
        raise AppError(INVALID) from None
