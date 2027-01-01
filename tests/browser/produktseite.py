"""Prüft die gebaute Produktseite in Chrome auf drei unabhängigen Bildschirmbreiten."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from queue import Empty, Queue
import select
import shutil
import subprocess
import sys
import tempfile
from threading import Lock, Thread
from time import monotonic

from headless import browser_profile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.produktseite import build


REPOSITORY = "Beispiel/ShapeMyGym"
WIDTHS = (390, 768, 1366)
KEYS = {"Enter": ("Enter", 13, "\r"), "Space": (" ", 32, " "),
        "Tab": ("Tab", 9, ""), "Escape": ("Escape", 27, "")}
PROBE = r"""
async function phase(frame, name) {
  const result = await fetch('/phase', {method:'POST', body:frame.width + '/' + name});
  if (!result.ok) throw new Error('Messpunkt fehlt');
}
async function check(frame) {
  const d = frame.contentDocument;
  const one = selector => d.querySelector(selector);
  const all = selector => Array.from(d.querySelectorAll(selector));
  const visible = el => el.getClientRects().length > 0;
  function expect(value, label) {
    if (!value) throw new Error(label);
  }
  function fits(label, el = d.documentElement) {
    expect(el.scrollWidth <= el.clientWidth,
           label + ': Überbreite ' + el.scrollWidth + ' > ' + el.clientWidth);
  }
  function select(selector, i) {
    const buttons = all(selector);
    expect(buttons.length === 4 && visible(buttons[i]), selector + ' ' + i);
    buttons[i].click();
    expect(buttons.every((b, n) => b.getAttribute('aria-pressed') === String(n === i)),
           'Auswahl ' + selector + ' ' + i);
  }
  expect(frame.contentWindow.innerWidth === Number(frame.width), 'Fensterbreite');
  expect(one('.building').naturalWidth > 0, 'Studiobild');
  fits('Startseite');
  fits('Schichtvergleich',one('.comparison'));
  const bars=all('.time-row i').map(item=>item.getBoundingClientRect().width);
  expect(bars.length===2 && bars[0]>0 && Math.abs(bars[1]/bars[0]-92/121)<.002,'Wartezeiten');
  expect(all('.time-row b').map(b=>b.textContent).join('/')==='121 min/92 min','Beschriftung');
  const ids = all('[id]').map(element => element.id);
  expect(new Set(ids).size === ids.length, 'Doppelte HTML-Kennung');
  for (const use of all('use')) expect(one(use.getAttribute('href')), 'Fehlendes Symbol');
  const copy = one('button#copy');
  expect(copy && visible(copy), 'Startbefehl kopieren');
  copy.click();
  for (let i=0; i<50 && !one('#copied').textContent; i++)
    await new Promise(done => setTimeout(done, 20));
  expect(one('#copied').textContent.includes('markiert') &&
         frame.contentWindow.getSelection().toString() === one('.command code').textContent,
         'Markierung bei gesperrter Zwischenablage');
  const menu = one('.burger');
  const nav = one('#nav');
  const mobile = Number(frame.width) < 920;
  const expanded = open => menu.getAttribute('aria-expanded') === String(open);
  const links = all('#nav a');
  expect(visible(menu) === mobile && visible(nav) !== mobile, 'Navigation');
  expect(links.map(a => a.hash).join(' ') === '#module #architektur #anbindungen #lizenz',
         'Menüeinträge und Reihenfolge');
  async function press(code) {
    const observed = [];
    function record(event) {
      if (event.isTrusted && event.code === code) observed.push(event.type);
    }
    d.addEventListener('keydown', record, true);
    d.addEventListener('keyup', record, true);
    try {
      const response = await fetch('/key', {method: 'POST', body: code});
      expect(response.ok && observed.join(' ') === 'keydown keyup', 'Chrome-Taste ' + code);
    } finally {
      d.removeEventListener('keydown', record, true);
      d.removeEventListener('keyup', record, true);
    }
  }
  if (keyboard) {
    await phase(frame,'tastatur');
    // Nur den Einstieg setzen. Alle folgenden Wechsel übernimmt Chrome.
    one('.brand').focus();
    if (mobile) {
      await press('Tab');
      expect(d.activeElement === one('.doclink'), 'Geschlossenes Menü überspringen');
      await press('Tab');
    }
    for (const key of mobile ? ['Enter', 'Space'] : ['Tab']) {
      if (mobile) expect(d.activeElement === menu && expanded(false), 'Menüschalter vor ' + key);
      await press(key);
      for (const [i, link] of links.entries()) {
        if (i) await press('Tab');
        expect(d.activeElement === link && visible(link) && expanded(mobile),
               key + ' und Tab bis ' + link.hash);
      }
      await press('Tab');
      expect(d.activeElement === one('.doclink') && visible(nav) !== mobile && expanded(false),
             'Tab nach dem letzten Menüpunkt');
      if (mobile) {
        await press('Tab');
        expect(d.activeElement === menu, 'Erneut beim Menüschalter');
        await press(key);
        expect(d.activeElement === links[0] && expanded(true), 'Erneut öffnen mit ' + key);
        await press('Escape');
        expect(!visible(nav) && expanded(false) && d.activeElement === menu, 'Escape und Fokus');
      }
    }
  }
  if (mobile) {
    menu.click();
    expect(visible(nav) && expanded(true), 'Menü öffnen');
    expect(d.activeElement === links[0], 'Fokus am ersten Menüpunkt');
    fits('Menü');
    links[0].click();
    expect(!visible(nav) && expanded(false), 'Menü schließen');
  }
  for (const a of all('a[href^="#"]')) expect(d.getElementById(a.hash.slice(1)), a.hash);
  ['Laufband gemeldet', 'Yoga am Abend', 'Zutritt bestätigt', 'Training gespeichert']
    .forEach((label, i) => {
      select('[data-spot]', i);
      expect(one('.notice strong').textContent === label, label);
      fits(label);
    });

  const boards = ['Buchungsjournal', 'Studioverwaltung', 'Zeitachse', 'Mitgliederansicht'];
  for (const i of [1, 2, 3, 0]) {
    const page = ['Systemaufbau', 'Funktionen', 'zwilling313', 'Mobil323'][i] + '.md';
    select('[data-module]', i);
    expect(one('#board').textContent === boards[i], boards[i]);
    expect(one('#mod-link').href === docs + page && files.includes(page), 'Dokument ' + page);
    fits(boards[i]);
  }

  await phase(frame,'rundgang');
  const modal = one('#walk');
  one('.demo').click();
  const steps = ['Mitglieder-App', 'Server', 'Empfang', 'Nachgerückt', 'Ergebnis im Frontend'];
  steps.forEach((label, i) => {
    expect(modal.open && one('#perspective').textContent === label, label);
    expect(one('#fill').textContent === (i ? '12 / 12' : '11 / 12'), 'Belegung ' + label);
    fits(label, modal);
    fits(label);
    one('#next').click();
  });
  expect(!modal.open, 'Demo beenden');
  one('#module .demo').click();
  one('#next').click();
  expect(modal.open && visible(one('#reset')), 'Demo erneut starten');
  one('#reset').click();
  expect(one('#fill').textContent === '11 / 12' && !visible(one('#reset')), 'Demo zurücksetzen');
  one('.close').click();
  expect(!modal.open, 'Demo schließen');

  one('#app-tour').click();
  expect(one('[data-module="3"]').getAttribute('aria-pressed') === 'true', 'App-Tour');
  const stage = one('#shift-stage');
  for (const [choices, score] of [[[1, 0, 1], 0], [[0, 1, 0], 3]]) {
    for (const choice of choices) {
      const buttons = all('#shift-stage button');
      expect(buttons.length === 2, 'Zwei Entscheidungen');
      fits('Schichtentscheidung');
      buttons[choice].click();
      expect(d.activeElement === stage.querySelector('button'), 'Fokus nach Entscheidung');
      expect(stage.querySelector('h3').textContent === (score ? 'Gut gelöst!' : 'Das geht besser.'), 'Schichtfeedback');
      fits('Rückmeldung');
      stage.querySelector('button').click();
    }
    expect(stage.textContent.includes(score + ' von 3 gelöst') && stage.querySelectorAll('li').length === 3, 'Schichtbilanz');
    if (score) expect(stage.textContent.includes('Letzte Runde · 0 von 3'), 'Rundenvergleich');
    fits('Auswertung');
    stage.querySelector('button').click();
    expect(stage.querySelector('h3').textContent.includes('17:40'), 'Neustart');
  }

  const items = all('#anbindungen details');
  expect(items.length >= 5, 'Anbindungen');
  for (const item of items) {
    const title = item.querySelector('summary');
    if (item.open) title.click();
    title.click();
    expect(item.open && visible(item.querySelector('p')), title.textContent);
    fits(title.textContent);
    title.click();
    expect(!item.open, 'Anbindung schließen');
  }
}
window.addEventListener('load', async () => {
  const results = [];
  for (const frame of document.querySelectorAll('iframe')) {
    try {
      await phase(frame,'schrift');
      await frame.contentDocument.fonts.ready;
      await phase(frame,'layout');
      await check(frame);
      await phase(frame,'fertig');
      results.push(frame.width);
    } catch (error) {
      results.push(frame.width + ' px: ' + error.message);
    }
  }
  await fetch('/result', {method: 'POST', body: JSON.stringify(results)});
});
"""


class Keyboard:
    """Chrome DevTools über zwei private Prozessleitungen im Linux-Browserjob."""

    def __init__(self, process, url):
        self.process, self.url = process, url
        self.lock = Lock()
        self.buffer = b""
        self.session = None
        self.number = 0

    def call(self, method, **params):
        self.number += 1
        request = dict(id=self.number, method=method, params=params)
        if self.session:
            request["sessionId"] = self.session
        self.process.stdin.write(json.dumps(request).encode() + b"\0")
        self.process.stdin.flush()
        deadline = monotonic() + 5
        while True:
            while b"\0" not in self.buffer:
                delay = deadline - monotonic()
                if delay <= 0 or not select.select([self.process.stdout], [], [], delay)[0]:
                    raise TimeoutError("Chrome-Tastatur")
                chunk = os.read(self.process.stdout.fileno(), 65536)
                if not chunk:
                    raise OSError("Chrome beendet")
                self.buffer += chunk
            packet, _, self.buffer = self.buffer.partition(b"\0")
            answer = json.loads(packet)
            if answer.get("id") == self.number:
                if "error" in answer:
                    raise ValueError(method)
                return answer["result"]

    def press(self, code):
        key, number, text = KEYS[code]
        with self.lock:
            if not self.session:
                pages = self.call("Target.getTargets")["targetInfos"]
                target, = [p for p in pages if p["type"] == "page" and p["url"] == self.url]
                self.session = self.call("Target.attachToTarget", targetId=target["targetId"],
                                         flatten=True)["sessionId"]
            values = dict(key=key, code=code, windowsVirtualKeyCode=number)
            self.call("Input.dispatchKeyEvent", type="keyDown" if text else "rawKeyDown",
                      text=text, **values)
            self.call("Input.dispatchKeyEvent", type="keyUp", **values)


class LocalHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Permissions-Policy", "clipboard-write=()")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        super().end_headers()

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path == "/phase" and 0 < size < 32 and self.headers.get("Origin") == self.server.origin:
            mark = self.rfile.read(size).decode("ascii", "replace")
            if mark not in {f"{width}/{phase}" for width in WIDTHS for phase in
                            ("schrift", "layout", "tastatur", "rundgang", "fertig")}:
                self.send_error(400)
                return
            self.server.phase = mark
            self.send_response(204)
            self.end_headers()
            return
        if (self.path == "/key" and self.server.keyboard and 0 < size <= 6
                and self.headers.get("Origin") == self.server.origin):
            try:
                self.server.keyboard.press(self.rfile.read(size).decode("ascii"))
            except (KeyError, ValueError, OSError):
                self.send_error(500, "Chrome-Tastatur")
                return
            self.send_response(204)
            self.end_headers()
            return
        if self.path != "/result" or size < 1 or size > 4096:
            self.send_error(400)
            return
        data = self.rfile.read(size)
        self.send_response(204)
        self.end_headers()
        self.server.results.put(json.loads(data))

    def log_message(self, *args):
        pass


def main():
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("Chrome oder Chromium fehlt.")
    with tempfile.TemporaryDirectory() as folder, browser_profile() as profile:
        site = Path(folder)
        build(site, REPOSITORY)
        docs = f"https://github.com/{REPOSITORY}/blob/main/docs/"
        files = sorted(path.name for path in (ROOT / "docs").glob("*.md") if path.is_file())
        keyboard = os.name == "posix"
        script = (f"const docs = {json.dumps(docs)}, files = {json.dumps(files)};\n"
                  f"const keyboard = {json.dumps(keyboard)};\n" + PROBE)
        (site / "probe.js").write_text(script, encoding="utf-8")
        frames = "".join(f'<iframe width="{width}" height="900" src="index.html"></iframe>' for width in WIDTHS)
        (site / "probe.html").write_text(
            '<!doctype html><meta charset="utf-8"><script src="probe.js"></script>' + frames,
            encoding="utf-8",
        )
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(LocalHandler, directory=folder)) as server:
            server.results = Queue()
            server.phase = "Laden"
            server.origin = f"http://127.0.0.1:{server.server_port}"
            url = server.origin + "/probe.html"
            args = [chrome, "--headless", "--no-first-run", "--no-default-browser-check",
                    "--disable-background-networking", "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding", "--window-size=1440,1000",
                    "--user-data-dir=" + profile, url]
            if keyboard:
                # Chrome erwartet die Eingabe auf FD 3 und die Ausgabe auf FD 4.
                args.insert(1, "--remote-debugging-pipe")
                args = ["/bin/sh", "-c", 'exec "$@" 3<&0 4>&1 </dev/null >/dev/null', "sh", *args]
            pipe = subprocess.PIPE if keyboard else subprocess.DEVNULL
            thread = Thread(target=server.serve_forever)
            with subprocess.Popen(args, cwd=profile, stdin=pipe, stdout=pipe) as process:
                server.keyboard = Keyboard(process, url) if keyboard else None
                thread.start()
                try:
                    try:
                        results = server.results.get(timeout=40)
                    except Empty:
                        raise SystemExit(f"Keine Rückmeldung der Produktseite in Chrome. Letzte Phase {server.phase}, Prozess {process.poll()}") from None
                    finally:
                        if process.poll() is None:
                            process.terminate()
                            try:
                                process.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                process.kill()
                finally:
                    server.shutdown()
                    thread.join()
        if results != list(map(str, WIDTHS)):
            raise SystemExit(f"Produktseite fehlgeschlagen: {results}")
        print("Produktseite in Chrome bestanden bei", " ".join(results), "px")
        if keyboard:
            print("Chrome-Tastatur bestanden bei 390 und 768 px mit Enter, Leertaste, Tab, Escape "
                  "und bei 1366 px mit Tab.")
        else:
            print("Ohne Tastaturprobe. Diese läuft im Linux-Browserjob.")


if __name__ == "__main__":
    main()
