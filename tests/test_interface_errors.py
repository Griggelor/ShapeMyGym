"""Prüfung der Schnittstellen ohne Netzwerk, Zugangsdaten oder Bestandsdateien."""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, nullcontext
from pathlib import Path
from urllib import error

import mcp_stdio
from app import ai, db, diagnostics, finance_mollie as mollie
from app.common import AppError

ROOT = Path(__file__).resolve().parents[1]
SECRET = "GeheimesTestwort"
ADMIN = dict(user="admin", role="admin", site="Nord", member_id=None)


@contextmanager
def substitute(obj, name, value):
    """Ohne unittest.mock, das asyncio aus dem großen Standardpaket importiert."""
    old = getattr(obj, name)
    try:
        setattr(obj, name, value)
        yield
    finally:
        setattr(obj, name, old)


class FakeHTTP:
    def __init__(self, response, status=200):
        self.response = response
        self.status = status
        self.sent = 0

    def request(self, *args, **kwargs):
        self.sent += 1
        if isinstance(self.response, Exception):
            raise self.response

    def open(self, *args, **kwargs):
        self.request()
        return nullcontext(self)

    def getresponse(self):
        return self

    def close(self):
        pass

    def read(self, n):
        if isinstance(self.response, bytes):
            return self.response[:n]
        return json.dumps(self.response).encode()[:n]


def choice(name="studio_status", arguments="{}"):
    call = {"type": "function", "function": {"name": name, "arguments": arguments}}
    return {"choices": [{"message": {"tool_calls": [call]}}]}


class InterfaceErrors(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "studio.sqlite3"
        db.setup(self.path)
        self.conn = db.connect(self.path)
        self.addCleanup(self.conn.close)
        cfg = ai.view(self.conn, ADMIN)["settings"]
        ai.handle(self.conn, ADMIN, "configure", dict(cfg, model=SECRET, rev=1, unit_cost=1))
        self.client = mollie.TestClient("test_" + SECRET)

    def assert_log(self, ref, expected):
        report = diagnostics.report(self.path, ref)
        self.assertTrue(report["available"])
        self.assertNotIn(SECRET, json.dumps(report))
        self.assertNotIn(SECRET.encode(), diagnostics.store_path(self.path).read_bytes())
        records = [row for row in report["events"] if row["code"] == expected]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["ref"], ref)
        return records[0]

    def infer(self, response, code, status=200):
        fake = FakeHTTP(response, status)
        with diagnostics.trace(self.path, "ai.infer") as t:
            with substitute(ai.http.client, "HTTPConnection", lambda *a, **k: fake):
                result = ai.handle(self.conn, ADMIN, "infer", {"query": SECRET, "rev": 2})
        self.assertEqual(fake.sent, 1)
        self.assertEqual(result["code"], code)
        self.assertNotIn(SECRET, json.dumps(result))
        self.assertIn("Direktabfragen", result["error"])
        self.assertNotIn("facts", result)
        self.assertFalse(self.conn.in_transaction)
        return self.assert_log(t.ref, code)

    def test_model_outages_charge_reservation_once(self):
        self.infer(ConnectionRefusedError(SECRET), "MODEL_REFUSED")
        self.infer(TimeoutError(SECRET), "MODEL_TIMEOUT")
        self.infer(ConnectionResetError(SECRET), "MODEL_NETWORK")
        rec = self.infer(SECRET.encode(), "MODEL_HTTP", 503)
        self.assertEqual(rec["status"], 503)
        self.assertEqual(ai.view(self.conn, ADMIN)["usage"]["cost"], 4)

    def test_model_encoding_size_shape_and_duplicates(self):
        self.infer(b"x" * 65537, "MODEL_SIZE")
        self.infer(b"\xff", "MODEL_JSON")
        self.infer(b'{"choices":[],"choices":[]}', "MODEL_JSON")
        self.infer({"error": SECRET}, "MODEL_SCHEMA")
        self.infer({"choices": choice()["choices"] * 2}, "MODEL_SCHEMA")
        self.infer({"choices": [{"message": {"content": SECRET}}]}, "MODEL_SELECTION")

    def test_model_denies_excess_tools_and_arguments(self):
        extra = choice()
        extra["choices"][0]["message"]["tool_calls"] *= 2
        self.infer(extra, "MODEL_SELECTION")
        self.infer(choice(arguments=json.dumps({"x": SECRET})), "MODEL_ARGUMENTS")
        self.infer(choice(arguments="[]"), "MODEL_ARGUMENTS")
        self.infer(choice(name=SECRET), "MODEL_DENIED")
        self.assertFalse(ai.view(self.conn, ADMIN)["cases"])

    def test_incomplete_replies_rejected_before_use(self):
        for component, response, code in (
                ("model", choice(), "MODEL_NETWORK"), ("mollie", {"mode": "test"}, "MOLLIE_NETWORK")):
            fake = FakeHTTP(response)
            fake.length = 12345  # Unvollständig übertragenes, aber syntaktisch gültiges JSON.
            with diagnostics.trace(self.path, "ai.infer" if component == "model" else "mollie.request") as t:
                if component == "model":
                    with substitute(ai.http.client, "HTTPConnection", lambda *a, **k: fake):
                        result = ai.handle(self.conn, ADMIN, "infer", {"query": SECRET, "rev": 2})
                        self.assertEqual(result["code"], code)
                else:
                    with substitute(mollie.request, "build_opener", lambda *a: fake):
                        with self.assertRaises(AppError):
                            self.client.verify("tr_" + SECRET, "TEST-" + SECRET, 100)
            self.assert_log(t.ref, code)

    def test_bad_query_not_sent_or_charged(self):
        fake = FakeHTTP(choice())
        with substitute(ai.http.client, "HTTPConnection", lambda *a, **k: fake):
            for value in (None, {}, [SECRET], "", " ", "name@example.invalid", "1234", "x" * 401):
                with self.assertRaises(AppError):
                    ai.handle(self.conn, ADMIN, "infer", {"query": value, "rev": 2})
        self.assertEqual(fake.sent, 0)
        self.assertEqual(ai.view(self.conn, ADMIN)["usage"]["cost"], 0)

    def test_bad_model_port_identifies_field(self):
        cfg = ai.view(self.conn, ADMIN)["settings"]
        with self.assertRaises(AppError) as caught:
            ai.handle(self.conn, ADMIN, "configure", dict(cfg, rev=2, port="1e3"))
        self.assertEqual(caught.exception.field, "port")
        self.assertIn("1024", str(caught.exception))

    def mollie_failure(self, response, expected, mandates=False):
        fake = FakeHTTP(response)
        with diagnostics.trace(self.path, "mollie.request") as t:
            with substitute(mollie.request, "build_opener", lambda *a: fake):
                with self.assertRaises(AppError) as caught:
                    if mandates:
                        self.client.mandates("cst_" + SECRET)
                    else:
                        self.client.verify("tr_" + SECRET, "TEST-" + SECRET, 100)
        self.assertEqual(fake.sent, 1)
        self.assertEqual(caught.exception.code, expected)
        self.assertNotIn(SECRET, str(caught.exception))
        return self.assert_log(t.ref, expected)

    def test_mollie_distinguishes_timeout_network_http(self):
        self.mollie_failure(error.URLError(TimeoutError(SECRET)), "MOLLIE_TIMEOUT")
        self.mollie_failure(error.URLError(SECRET), "MOLLIE_NETWORK")
        record = self.mollie_failure(error.HTTPError(SECRET, 429, SECRET, {}, io.BytesIO(SECRET.encode())), "MOLLIE_HTTP")
        self.assertEqual(record["status"], 429)

    def test_mollie_size_encoding_schema_mode(self):
        self.mollie_failure(b"x" * (mollie.LIMIT + 1), "MOLLIE_SIZE")
        self.mollie_failure(b'{"mode":"live","mode":"test"}', "MOLLIE_JSON")
        self.mollie_failure([], "MOLLIE_SCHEMA")
        self.mollie_failure({"mode": "live"}, "MOLLIE_MODE")
        self.mollie_failure({"_embedded": {"mandates": [SECRET]}}, "MOLLIE_SCHEMA", mandates=True)
        self.mollie_failure({"_embedded": {"mandates": [{"mode": "live"}]}}, "MOLLIE_MODE", mandates=True)

    def test_mollie_rejects_unknown_status_links_and_mismatch(self):
        base = dict(id="tr_" + SECRET, amount=mollie.amount(100), mode="test", status="paid",
                    metadata={"reference": "TEST-" + SECRET})
        self.mollie_failure(dict(base, status=SECRET), "MOLLIE_SCHEMA")
        self.mollie_failure(dict(base, _links={"checkout": {"href": "https://x.invalid/" + SECRET}}), "MOLLIE_SCHEMA")
        self.mollie_failure(dict(base, amount=mollie.amount(101)), "MOLLIE_MISMATCH")

    def test_mollie_bad_input_never_sent(self):
        fake = FakeHTTP(None)
        with substitute(mollie.request, "build_opener", lambda *a: fake):
            self.assertRaises(AppError, self.client.verify, "tr_test", "TEST-A", True)
            self.assertRaises(AppError, self.client.verify, "tr_test", SECRET, 100)
            self.assertRaises(AppError, self.client.payment, "TEST-A", 100, "paypal", "https://[")
        self.assertEqual(fake.sent, 0)

    def run_process(self, args, data=b""):
        env = dict(os.environ, SHAPEMYGYM_DB=str(self.path), SHAPEMYGYM_MCP_TOKEN=SECRET,
                   SHAPEMYGYM_MOLLIE_TEST_KEY="test_" + SECRET)
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], input=data, capture_output=True,
                             cwd=ROOT, timeout=15, env=env)
        self.assertNotIn(SECRET.encode(), run.stdout + run.stderr)
        self.assertNotIn(b"Traceback", run.stdout + run.stderr)
        return run

    def test_mollie_argument_error_no_raw_value(self):
        run = self.run_process(["-m", "app.finance_mollie", "verify", "--cents", SECRET])
        self.assertEqual(run.returncode, 2)
        ref = re.search(r"SMG-[A-F0-9]{12}", run.stderr.decode()).group()
        self.assert_log(ref, "MOLLIE_INPUT")

    def test_mcp_invalid_data_recovers_and_hides_credentials(self):
        raw = (b'{"jsonrpc":"2.0","id":2,"id":3,"method":"ping"}\n'
               b'{"jsonrpc":"2.0","id":1,"method":"initialize"}\n'
               b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n'
               b'{"jsonrpc":"2.0","id":3,"method":"ping"}\n')
        run = self.run_process(["mcp_stdio.py"], raw)
        self.assertEqual(run.returncode, 0)
        first, init, denied, ping = [json.loads(row) for row in run.stdout.splitlines()]
        self.assertEqual(first["error"]["code"], -32700)
        self.assert_log(first["error"]["data"]["ref"], "MCP_JSON")
        self.assertIn("result", init)
        self.assertEqual(denied["error"]["code"], -32001)
        self.assert_log(denied["error"]["data"]["ref"], "MCP_ACCESS")
        self.assertEqual(ping["result"], {})

    def test_mcp_oversize_stops_without_reading_tail(self):
        run = self.run_process(["mcp_stdio.py"], b"x" * 65537 + b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        self.assertEqual(run.returncode, 2)
        self.assert_log(json.loads(run.stdout)["error"]["data"]["ref"], "MCP_SIZE")

    def test_mcp_invalid_arguments_reported_without_request_details(self):
        token = ai.handle(self.conn, ADMIN, "issue", dict(rev=2, login="admin", days=1))["token"]
        for name, args in (("studio_status", {"site": SECRET}),
                           (ai.SUGGEST, dict(tool="partner_abgleich", ref=True, stamp=SECRET))):
            request = dict(jsonrpc="2.0", method="tools/call", id=3, params=dict(name=name, arguments=args))
            with diagnostics.trace(self.path, "mcp.request") as t:
                result = mcp_stdio.process(self.conn, token, request, {"ready": True})["result"]
            self.assertTrue(result["isError"])
            self.assertNotIn(SECRET, json.dumps(result))
            self.assert_log(t.ref, "MCP_PARAMS")
            self.assertFalse(self.conn.in_transaction)
        self.assertNotIn(token.encode(), diagnostics.store_path(self.path).read_bytes())
        self.assertFalse(ai.view(self.conn, ADMIN)["cases"])

    def test_mcp_unexpected_exception_rolls_back(self):
        def broken(conn, *args):
            conn.execute("DELETE FROM tasks")
            raise ValueError(SECRET)
        old = self.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        with diagnostics.trace(self.path, "mcp.request") as t, substitute(ai, "mcp_call", broken):
            res = mcp_stdio.process(self.conn, SECRET, dict(jsonrpc="2.0", method="tools/call", id=3), {"ready": True})
        self.assertEqual(res["error"]["code"], -32603)
        self.assertNotIn(SECRET, json.dumps(res))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], old)
        self.assertFalse(self.conn.in_transaction)
        self.assertEqual(self.assert_log(t.ref, "MCP_INTERNAL")["exception"], "ValueError")
