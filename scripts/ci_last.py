"""Fachliche Mengentests mit kompakter GitHub-Auswertung, ohne echte Nutzdaten."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import lastprobe322, speicherprobe3223


def summarize(queries, storage):
    lines = [
        "## Last und Speicher je Standort",
        "",
        "Sieben Aufrufe je Abfrage, Median in Millisekunden. Größen in Byte.",
        "",
        "| Standort | Vollansicht | Übersicht | Verringerung | Vollansicht ms | Übersicht ms | Speicherbericht | Speicherbericht ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for site in ("Nord", "Sued"):
        totals, report = queries[site], storage[site]
        full, brief = totals["state"], totals["summary"]
        if not all(0 < totals[k]["bytes"] < full["bytes"] for k in (
                "summary", "bills", "payments", "invoice")):
            raise ValueError(f"{site} – Teilansicht nicht kleiner als der vollständige Datenbestand.")
        if not report["quota25Rejected"] or report["photos"] != 24:
            raise ValueError(f"{site} – abweichende Fotoquote.")
        saved = 100 * (1 - brief["bytes"] / full["bytes"])
        lines.append(f'| {site} | {full["bytes"]} | {brief["bytes"]} | {saved:.1f} % | '
                     f'{full["medianMs"]:.2f} | {brief["medianMs"]:.2f} | '
                     f'{report["replyBytes"]} | {report["medianMs"]:.2f} |')
    lines.extend(["", "Je Standort wurde das 25. Foto abgewiesen. Die Daten des anderen "
                  "Standorts blieben bei jeder Speicherprobe unverändert.", ""])
    return "\n".join(lines)


def main():
    if not __debug__:
        raise RuntimeError("Die Fachprüfungen benötigen aktive Python-Assertions.")
    summary = summarize(lastprobe322.measure(), speicherprobe3223.run())
    print(summary)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(summary)


if __name__ == "__main__":
    main()
