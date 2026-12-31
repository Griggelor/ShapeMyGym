"""Prüft die gebaute Produktseite in Chrome auf drei unabhängigen Bildschirmbreiten."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
import tempfile
from threading import Thread

from headless import browser_profile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.produktseite import build


REPOSITORY = "Beispiel/ShapeMyGym"
WIDTHS = (390, 768, 1366)
PROBE = r"""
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
  expect(visible(menu) === mobile && visible(nav) !== mobile, 'Navigation');
  if (mobile) {
    menu.click();
    expect(visible(nav) && menu.getAttribute('aria-expanded') === 'true', 'Menü öffnen');
    fits('Menü');
    d.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}));
    expect(!visible(nav) && d.activeElement === menu, 'Escape und Fokus');
    menu.click();
    one('#nav a').click();
    expect(!visible(nav) && menu.getAttribute('aria-expanded') === 'false', 'Menü schließen');
  }
  expect(all('#nav a').length === 4, 'Menüeinträge');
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
      await frame.contentDocument.fonts.ready;
      await check(frame);
      results.push(frame.width);
    } catch (error) {
      results.push(frame.width + ' px: ' + error.message);
    }
  }
  await fetch('/result', {method: 'POST', body: JSON.stringify(results)});
});
"""


class LocalHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Permissions-Policy", "clipboard-write=()")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        super().end_headers()

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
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
        script = f"const docs = {json.dumps(docs)}, files = {json.dumps(files)};\n" + PROBE
        (site / "probe.js").write_text(script, encoding="utf-8")
        frames = "".join(f'<iframe width="{width}" height="900" src="index.html"></iframe>' for width in WIDTHS)
        (site / "probe.html").write_text(
            '<!doctype html><meta charset="utf-8"><script src="probe.js"></script>' + frames,
            encoding="utf-8",
        )
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(LocalHandler, directory=folder)) as server:
            server.results = Queue()
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                # Rückmeldung nach den Prüfungen abwarten, unabhängig von der virtuellen Browseruhr.
                with subprocess.Popen(
                    [chrome, "--headless", "--no-first-run", "--no-default-browser-check",
                     "--disable-background-networking", "--disable-background-timer-throttling",
                     "--disable-renderer-backgrounding", "--window-size=1440,1000",
                     "--user-data-dir=" + profile,
                     f"http://127.0.0.1:{server.server_port}/probe.html"],
                    cwd=profile, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                ) as process:
                    try:
                        results = server.results.get(timeout=40)
                    except Empty:
                        raise SystemExit("Keine Rückmeldung der Produktseite in Chrome.") from None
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


if __name__ == "__main__":
    main()
