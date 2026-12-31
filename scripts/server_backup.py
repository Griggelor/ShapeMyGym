"""Offline-Werkzeug für die geschützten Serversicherungen von ShapeMyGym."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import server_backup as backup


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for name, description in (
        ("keygen", "Einmalig eine neue Schlüsseldatei erzeugen"),
        ("verify", "Sicherung samt beider Datenbanken prüfen"),
        ("restore", "In einen neuen, noch nicht existierenden Profilordner zurückspielen"),
    ):
        sub = commands.add_parser(name, help=description, allow_abbrev=False)
        sub.add_argument("--key", required=True, type=Path, help="Pfad zur Schlüsseldatei")
        if name != "keygen":
            sub.add_argument("--archive", required=True, type=Path, help="Verschlüsselte Serversicherung")
        if name == "restore":
            sub.add_argument("--target", required=True, type=Path, help="Neuer Speicherort für beide Datenbanken")
    args = parser.parse_args()
    try:
        if args.action == "keygen":
            backup.create_key(args.key)
            result = {"keyCreated": True}
        elif args.action == "verify":
            result = backup.verify_backup(args.archive, args.key)
        else:
            result = backup.restore_backup(args.archive, args.target, args.key)
        print(json.dumps({"ok": True, **result}))
        return 0
    except backup.BackupError as exc:
        print(json.dumps({"ok": False, "code": exc.code, "message": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
