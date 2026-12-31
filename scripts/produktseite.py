"""Statische Produktseite mit den lizenzierten Projektressourcen in ein leeres Ziel kopieren."""
import argparse
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "Marke/ShapeMyGym-Adler.svg", "Marke/ShapeMyGym-auf-Hell.svg",
    "web/sim/DMSans_400Regular.ttf", "web/sim/DMSans_700Bold.ttf",
    "web/sim/SpaceGrotesk_700Bold.ttf", "web/sim/OFL-dm-sans.txt", "web/sim/OFL-space-grotesk.txt",
    "LICENSE.md", "DRITTKOMPONENTEN.md",
)
SOURCE = ("index.html", "site.css", "site.js", "studio.webp")


def build(dest, repository):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*/[a-zA-Z0-9][a-zA-Z0-9_.-]*", repository):
        raise ValueError("Projekt im Format Konto/Projekt angeben.")
    dest = dest.resolve()
    if dest == ROOT or ROOT in dest.parents or (dest.exists() and any(dest.iterdir())):
        raise ValueError("Bitte ein leeres Ziel außerhalb des Quellprojekts wählen.")
    dest.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for name in SOURCE:
        shutil.copyfile(ROOT / "site" / name, dest / name)
    for name in ("index.html", "site.css"):
        file = dest / name
        text = file.read_text(encoding="utf-8")
        if name == "index.html":
            ids = re.findall(r'\sid="([^"]+)"', text)
            if len(ids) != len(set(ids)):
                raise ValueError("Doppelte HTML-Kennung auf der Produktseite.")
            if set(re.findall(r'href="#([^"]+)"', text)) - set(ids):
                raise ValueError("Interner Verweis ohne Ziel auf der Produktseite.")
        for item in ASSETS:
            if not item.endswith(".md"):
                text = text.replace("../" + item, item)
        for link in re.findall(r'href="\.\./([^"]+)"', text):
            if not (ROOT / link).is_file() or not link.endswith(".md"):
                raise ValueError("Verweis der Produktseite prüfen.")
        text = text.replace('href="../', 'href="https://github.com/' + repository + '/blob/main/')
        text = text.replace('>Projekt</a>', '>Projekt auf GitHub</a>')
        file.write_text(text, encoding="utf-8")
    print("Produktseite erstellt. Keine Serverdaten oder Einstellungen übernommen.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ziel", type=Path)
    parser.add_argument("--repository", required=True, help="GitHub-Konto/Projekt für die Verweise")
    args = parser.parse_args()
    build(args.ziel, args.repository)
