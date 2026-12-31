"""Feste Auslieferungslisten für die lokalen Webdienste. Keine Verzeichnissuche beim Start."""
from pathlib import Path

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
    return {key:assets[key] for key in MEMBER}
