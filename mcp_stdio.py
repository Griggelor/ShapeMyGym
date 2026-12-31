"""Portable MCP-Brücke. JSON-RPC über stdio, keine zusätzlichen Pakete."""
import json
import os
import sqlite3
import sys
from pathlib import Path
from app import ai, db
from app.common import AppError, strict_json
from app.diagnostics import VERSION, current, event, trace
from restore import lock_mcp

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
LIMIT = 65536
ERRORS = {
    "MCP_SIZE": (-32600, "Nachricht zu groß. Höchstens 64 KiB pro Zeile senden und die Verbindung neu starten."),
    "MCP_JSON": (-32700, "Nachricht nicht lesbar. Ein gültiges JSON-Objekt je Zeile in UTF-8 senden."),
    "MCP_REQUEST": (-32600, "JSON-RPC 2.0 mit einem Methodennamen als Text verwenden."),
    "MCP_ID": (-32600, "Die Aufruf-ID muss eine ganze Zahl oder ein Text sein."),
    "MCP_PARAMS": (-32602, "Parameter als JSON-Objekt übergeben."),
    "MCP_INIT": (-32600, "Verbindung zuerst mit initialize einrichten."),
    "MCP_METHOD": (-32601, "Unbekannte Methode. Unterstützt werden initialize, ping, tools/list und tools/call."),
    "MCP_ACCESS": (-32001, "Kein gültiger MCP-Zugang. Schlüssel und Freigabe am Standort prüfen."),
    "MCP_DB": (-32603, "Kein Zugriff auf die Studiobasis. Datenbank und laufende Wiederherstellung prüfen."),
    "MCP_INTERNAL": (-32603, "Lokale Verarbeitung fehlgeschlagen. Bitte die Support-ID an die Technik weitergeben."),
}


def err(number, code, exc=None):
    rpc_code, message = ERRORS[code]
    step = "access" if code == "MCP_ACCESS" else "execute" if rpc_code == -32603 else "protocol"
    if exc is not None and current():
        current().record("mcp", step, code, level="ERROR", exc=exc)
    else:
        event("mcp", step, code, level="ERROR" if rpc_code == -32603 else "WARN")
    return {"jsonrpc": "2.0", "id": number, "error": {"code": rpc_code, "message": message,
                                                        "data": {"code": code}}}


def process(conn, token, payload, session):
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
        return err(None, "MCP_REQUEST")
    method = payload["method"]
    if "id" not in payload:
        return None
    ident = payload["id"]
    if type(ident) not in (int, str):
        return err(None, "MCP_ID")
    p = payload.get("params", {})
    if not isinstance(p, dict):
        return err(ident, "MCP_PARAMS")
    result = {}
    if method == "initialize":
        requested = p.get("protocolVersion")
        result = {"protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[0],
                  "serverInfo": {"name": "shapemygym", "version": VERSION},
                  "capabilities": {"tools": {"listChanged": False}},
                  "instructions": "Lokales Teststudio. Keine echten Buchungen. Vorschläge benötigen Freigabe."}
        session["ready"] = True
    elif method == "ping":
        pass
    elif not session.get("ready"):
        return err(ident, "MCP_INIT")
    elif method in ("tools/list", "tools/call"):
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE" if method == "tools/call" else "BEGIN")
                if method == "tools/list":
                    result = {"tools": ai.mcp_tools(conn, token)}
                else:
                    value = ai.mcp_call(conn, token, p.get("name"), p.get("arguments", {}))
                    result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
                    if session.get("structured"):
                        result["structuredContent"] = value
        except AppError as exc:
            if method == "tools/list":
                return err(ident, "MCP_ACCESS" if isinstance(exc, ai.MCPProblem) else "MCP_INTERNAL")
            # Keine beliebigen Bibliotheks- oder Datenbanktexte ausgeben.
            code, message = "MCP_REJECTED", "Vorgang nicht mehr verfügbar. Erneut abrufen und Freigabe prüfen."
            if isinstance(exc, ai.MCPProblem):
                code, message = exc.code, str(exc)
            event("mcp", "access" if code == "MCP_ACCESS" else "validate", code)
            result = {"content": [{"type": "text", "text": message}], "isError": True}
        except sqlite3.Error as exc:
            return err(ident, "MCP_DB", exc)
        except Exception as exc:
            return err(ident, "MCP_INTERNAL", exc)
    else:
        return err(ident, "MCP_METHOD")
    if method == "initialize":
        session["structured"] = result["protocolVersion"] in PROTOCOLS[:2]
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def main():
    key = os.environ.pop("SHAPEMYGYM_MCP_TOKEN", "")
    path = Path(db.default_path())
    try:
        if not key or not path.is_file():
            raise AppError("MCP-Konfiguration fehlt.")
        with lock_mcp(path):
            return serve(path, key)
    except (ValueError, OSError, sqlite3.Error) as exc:
        with trace(path, "mcp.startup") as t:
            busy = isinstance(exc,AppError) and exc.code=="START_BUSY"
            t.record("mcp", "startup", "START_BUSY" if busy else "MCP_START", level="ERROR", exc=exc)
            support = f"Support-ID {t.ref}" if t.available else "Diagnose konnte nicht gespeichert werden."
            message = ("Datenbank belegt. Bitte die laufende Sicherung oder Wiederherstellung abwarten und MCP danach neu starten."
                       if busy else "MCP nicht verfügbar. Studio zuerst starten, Datenbankpfad, Zugriff und SHAPEMYGYM_MCP_TOKEN im Host prüfen.")
            print(message, support, file=sys.stderr)
        return 2


def serve(path, key):
    con = db.connect(path)
    session = {}
    try:
        while True:
            line = sys.stdin.buffer.readline(LIMIT + 1)
            if not line:
                break
            with trace(path, "mcp.request") as t:
                if len(line) > LIMIT:
                    response = err(None, "MCP_SIZE")
                else:
                    try:
                        payload = strict_json(line)
                    except AppError:
                        response = err(None, "MCP_JSON")
                    else:
                        response = process(con, key, payload, session)
                if response is None:
                    continue
                if "error" in response:
                    response["error"]["data"].update(ref=t.ref, logged=t.available)
                elif response["result"].get("isError"):
                    support = f" Support-ID {t.ref}" if t.available else " Diagnose konnte nicht gespeichert werden."
                    response["result"]["content"][0]["text"] += support
                else:
                    step = {"tools/list": "access", "tools/call": "execute"}.get(payload["method"], "protocol")
                    event("mcp", step, "MCP_OK", level="INFO")
                try:
                    sys.stdout.buffer.write((json.dumps(response, ensure_ascii=True) + "\n").encode())
                    sys.stdout.buffer.flush()
                except OSError as exc:
                    t.record("mcp", "reply", "REPLY_LOST", level="ERROR", exc=exc)
                    return 2
                if len(line) > LIMIT:
                    return 2  # Keine Fragmente einer überlangen Nachricht als neuen Auftrag lesen.
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
