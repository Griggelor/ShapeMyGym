"""Die gemeinsame Mitgliederoberfläche als genau ein Android-Asset ausliefern."""
import base64
import hashlib
import re


def page(files):
    source = files["index.html"].decode("utf-8")
    if "script-src 'self'" not in source or "connect-src 'none'" not in source:
        raise ValueError("Inhaltsrichtlinie prüfen.")
    used = {"index.html"}
    hashes, scripts = [], []

    def take(name, tag):
        if name in used:
            raise ValueError("Doppelte Ressource.")
        used.add(name)
        raw = files[name].decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        if "</"+tag in raw.lower() or "\0" in raw:
            raise ValueError("Ressource enthält ein ungültiges Ende.")
        return raw

    def js(match):
        code = take(match[1], "script")
        checksum = base64.b64encode(hashlib.sha256(code.encode("utf-8")).digest()).decode("ascii")
        hashes.append("'sha256-" + checksum + "'")
        scripts.append("<script>" + code + "</script>")
        return ""

    def css(match):
        return "<style>" + take(match[1], "style") + "</style>"

    source = re.sub(r'<script defer src="\./(static/[A-Za-z0-9]+\.js)"></script>', js, source)
    source = re.sub(r'<link rel="stylesheet" href="\./(static/[A-Za-z0-9]+\.css)">', css, source)
    if not hashes or used != set(files) or source.count("</body>") != 1:
        raise ValueError("Die Verweise der gemeinsamen Startseite haben sich geändert.")
    # Dateischemen besitzen je nach WebView unterschiedliche Ursprünge. Keine weiteren
    # Anforderungen auslösen. Wie bei defer muss der gesamte DOM-Baum zuerst vorliegen.
    source = source.replace("script-src 'self'", "script-src " + " ".join(hashes))
    source = source.replace('Studio wird geladen …', 'Offline-Demo startet … Falls diese Meldung bleibt, bitte die Version von Android System WebView prüfen.')
    return source.replace("</body>", "\n".join(scripts) + "\n</body>").encode("utf-8")
