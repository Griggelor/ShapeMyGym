"""Verzögerte Testzahlung in Nord und gleichzeitiger Testzutritt in Sued.

Nur der lokale Testpartner und neue Wegwerfdatenbanken. Messgrenze ist
PartnerService.request, ohne Browser, echte Zahlungsdienste oder Türhardware.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from threading import Event
from time import perf_counter, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.common import sim_time
from app.link_protocol import MANAGER_VERSION
from app.partner_manager import PartnerService

CLOCK = "2026-12-29T12:15"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def measure(manager, delay_ms):
    def login(user):
        return manager.request("", "login", {"login": user})["session"]

    finance, service = login("finanzen"), login("team2")
    invoices = manager.request(finance, "state", {"_site": "Nord"})["finance"]["invoices"]
    bill = next(x["id"] for x in invoices if x["contract_id"] == 7)
    token = manager.request(service, "access.issue", {"_site": "Sued", "contract_id": 11})["token"]

    def scan():
        return manager.request(service, "access.scan", {"_site": "Sued", "token": token})

    def pay():
        with sim_time(CLOCK):
            return manager.request(finance, "finance.pay", dict(
                _site="Nord", invoice_id=bill, method="card", amount=990, request_id="probe-1"))

    answer_ready, scan_starts = Event(), Event()
    client = manager.backend.pay["Nord"]
    local_request = client.request
    released = []

    def delayed_reply(method, path, headers, body):
        result = local_request(method, path, headers, body)
        if method == "POST":
            answer_ready.set()
            check(scan_starts.wait(5), "Kein paralleler Zutritt gestartet")
            sleep(delay_ms / 1000)
            released.append(perf_counter())
        return result

    with ThreadPoolExecutor(max_workers=1) as pool:
        if delay_ms is not None:
            # Ausschließlich die Rückgabe des lokalen Testpartners verzögern.
            client.request = delayed_reply
            payment = pool.submit(pay)
            check(answer_ready.wait(10), "Testzahlung erreichte die lokale Gegenstelle nicht")
        start = perf_counter()
        scan_starts.set()
        decision = scan()
        end = perf_counter()
        check(decision["decision"] == "granted" and not decision["pending"], "Testzutritt fehlgeschlagen")
        if delay_ms is not None:
            order = payment.result(timeout=15)
            check(order["status"] == "pending" and pay() == order and len(released) == 1,
                  "Testauftrag nicht eindeutig oder unerwartet als bezahlt verbucht")
        check(scan()["decision"] == "denied", "Testcode mehrfach akzeptiert")
    held_ms = round((released[0] - start)*1000, 3) if released else None
    return round((end - start)*1000, 3), held_ms, bool(released and end < released[0])


def probe(delay_ms, repeats):
    times, holds, early = [], [], 0
    for _ in range(repeats):
        with tempfile.TemporaryDirectory(prefix="ShapeMyGym Probe ") as folder, sim_time(CLOCK):
            manager = PartnerService(Path(folder)/"manager.sqlite3", {"version": 1, "mode": "local"})
            with closing(manager.backend):
                elapsed, held, before_release = measure(manager, delay_ms)
                times.append(elapsed)
                if held is not None:
                    holds.append(held)
                early += before_release
    return dict(paymentDelayMs=delay_ms, releaseAfterScanStartMs=holds or None,
                scanMs=times, medianScanMs=sorted(times)[repeats // 2],
                scansBeforeRelease=early if delay_ms is not None else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay-ms", type=int, nargs="+", default=[250, 750], help="Je 0 bis 3000 ms")
    parser.add_argument("--runs", type=int, choices=range(1, 16, 2), default=5, help="Je Bedingung")
    parser.add_argument("--strict", action="store_true", help="Bei jeder Zusatzzeit > 0 muss jeder Scan früher enden")
    args = parser.parse_args()
    if not all(0 <= d <= 3000 for d in args.delay_ms):
        parser.error("Bitte je 0 bis 3000 ms wählen")
    if args.strict and not any(args.delay_ms):
        parser.error("Die strenge Prüfung benötigt eine positive Verzögerung.")
    baseline = probe(None, args.runs)
    simultaneous = [probe(d, args.runs) for d in args.delay_ms]
    delayed = [sample for sample in simultaneous if sample["paymentDelayMs"] > 0]
    passed = all(sample["scansBeforeRelease"] == args.runs for sample in delayed) if delayed else None
    print(json.dumps(dict(manager=MANAGER_VERSION, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                          external=False, baseline=baseline, simultaneous=simultaneous,
                          strict=args.strict, passed=passed), indent=2))
    if args.strict and not passed:
        sys.exit("Mindestens eine Zutrittsentscheidung wartete bis zur Zahlungsantwort.")
