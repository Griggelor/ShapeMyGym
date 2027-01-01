"""Build the offline German manual. Only the documentation build needs Pandoc."""
from pathlib import Path
import subprocess
from html import escape, unescape
import re
from urllib.parse import unquote, urlsplit

root = Path(__file__).resolve().parents[1]
sections = [
    ('Erste Schritte', 'docs/Einstieg323.md'), ('Projektübersicht', 'README.md'), ('Sicher erproben', 'SECURITY.md'),
    ('Postfach nach Rückspiel','docs/Wiederanlauf356.md'),('Gemeinsame Gerätefreigaben','docs/Mitgliederverbund359.md'),
    ('Schreibdienst übergeben','docs/Schreibwechsel357.md'),('Kurzlauf und Diagnose','docs/Kurzpruefung358.md'),
    ('Stabilisierung 3.27.0 R6', 'docs/Stabilisierung349.md'),
    ('Mitgliederdienst im Labor','docs/Mitgliederdienst352.md'),('Paketwechsel und Herkunft','docs/Paketwechsel352.md'),
    ('Übernahme und Archivreserve','docs/Uebergabe354.md'),('Erweiterte Prüfungen','docs/ErweiterteTests.md'),
    ('Gesamtreview 3.27.0 R3', 'docs/Gesamtreview345.md'), ('Backlog', 'docs/BACKLOG.md'),
    ('Studios einrichten', 'docs/Standorte323.md'), ('Mitglieder-App 3.27', 'docs/Mobil323.md'),
    ('Ältere Bestände übernehmen', 'docs/Migration323.md'), ('Freigabe prüfen', 'docs/Freigabe323.md'),
    ('Module und Speicher','docs/module3223.md'),('Altfälle','docs/altfaelle3222.md'),('Finanzlisten und Post','docs/listen3221.md'),('Standortprofil 3.22','docs/standorte322.md'),('Eigenbetrieb planen','docs/Architektur_Eigenbetrieb.md'),('Übernahme 3.21','docs/uebernahme321.md'),('Fachdaten prüfen','docs/abgleich321.md'),
    ('Vertragsparteien','docs/parteien321.md'),('Aufgaben filtern','docs/aufgaben321.md'),
    ('Dauerbetrieb 3.20','docs/betrieb320.md'),('Archivvorschau','docs/archiv320.md'),
    ('Profilwechsel','docs/wechsel320.md'),('Wiederanlauf','docs/anlauf320.md'),
    ('Standorte 3.19','docs/leitung319.md'),('Mitglieder und Verträge','docs/vertrag319.md'),
    ('Finanzen und Mahnstopp','docs/finanz319.md'),('App am Testplatz','docs/app319.md'),
    ('Gesamtprüfung 3.19','docs/Konzeptreview319.md'),('Entwicklungsziel','docs/ENTWICKLUNGSZIEL.md'),
    ('Einrichtung 3.18','docs/einrichtung318.md'),('Mehrere Rechner','docs/netz318.md'),
    ('Zertifikatswechsel','docs/erneuerung318.md'),('Notfallwechsel','docs/notfall318.md'),
    ('Betrieb 3.17','docs/betrieb317.md'),('Prozessaufsicht','docs/aufsicht317.md'),
    ('Kontrollstelle','docs/monitor317.md'),('Rückspiel prüfen','docs/rueckspiel317.md'),('Zweitkopie','docs/archiv317.md'),
    ('Testverbund 3.16','docs/verbund316.md'),('Teamzugang','docs/team316.md'),
    ('Alarmempfang','docs/alarm316.md'),('HTTPS-Testmelder','docs/melder316.md'),('Standortdienst','docs/standort316.md'),
    ('Buchungen abgleichen','docs/abgleich316.md'),('Testzertifikate','docs/testcert316.md'),
    ('Server 3.15','docs/dienst315.md'),('Ferndienst 3.15','docs/ferndienst315.md'),
    ('Serversicherung','docs/sicherung315.md'),('Zahlung und Zutritt','docs/zahlung315.md'),
    ('Monatsabgleich','docs/monatsabgleich315.md'),('Konzept 3.14.1','docs/server3141.md'),('Rundgang 3.14','docs/studio314.md'),('Betreiber & Marke','docs/marke314.md'),
    ('Hinweis mit Foto','docs/hinweis314.md'),('Zugriff auf Bilder','docs/foto314.md'),
    ('Ferndienst und Spielwelt','docs/studio313.md'),('Standorte','docs/standorte313.md'),
    ('Digitaler Zwilling','docs/zwilling313.md'),('Managervergleich','docs/vergleich313.md'),
    ('Spielwelt 3.13','docs/grafik313.md'),('Studiohilfe','docs/app313.md'),
    ('Rundgang 3.12','docs/studio312.md'),('Android-Demo','docs/host312.md'),
    ('Intervalltraining','docs/training312.md'),('Wartezeiten','docs/warten312.md'),('Schichtanalyse','docs/simulator312.md'),
    ('Rundgang 3.11','docs/studio311.md'),('Zugänge und Vertrag','docs/app311.md'),
    ('Android-Pilot','docs/android311.md'),('iOS-Pilot','docs/ios311.md'),('Meine Daten','docs/datenschutz311.md'),
    ('Schichten sammeln','docs/sammlung311.md'),('Rundgang 3.10','docs/studio310.md'),('Verbindung und Geräte','docs/app310.md'),
    ('Trainingsfortschritt','docs/training310.md'),('Post und Werkstatt','docs/service310.md'),
    ('Schichten vergleichen','docs/schichten310.md'),('Rundgang 3.9','docs/studio39.md'),('App verbinden','docs/app39.md'),
    ('Trainingstagebuch','docs/training39.md'),('Nachrichten','docs/dialog39.md'),
    ('Schichtstudio','docs/schichten39.md'),('Rundgang 3.8','docs/studio38.md'),('Android und iOS','docs/app-roadmap38.md'),
    ('Mitgliederschnittstelle','docs/mitglied38.md'),('Schichtserien','docs/schichten38.md'),
    ('Reparaturaufträge','docs/reparatur38.md'),('Monatsberichte','docs/berichte38.md'),
    ('Erste Schicht 3.7','docs/studio37.md'),('Studio-Liga','docs/kampagne37.md'),
    ('Dateieingang','docs/eingang37.md'),('Antwortentwürfe','docs/antwort37.md'),
    ('Geräteakte','docs/geraete37.md'),('Monatsanalyse','docs/analyse37.md'),
    ('Spiel oder Test','docs/studio36.md'),('Studiobetrieb','docs/betrieb36.md'),
    ('Studio ausbauen','docs/ausbau36.md'),('Betriebskonzept','docs/konzept36.md'),
    ('Im Studio','docs/spielwelt35.md'),('Bilanz und Ziele','docs/saison35.md'),('Trainingsmodell','docs/training35.md'),('Reparaturvergleich','docs/vergleich35.md'),('Protokolle 3.4','docs/protokolle34.md'),
    ('Wellpass 3.4','docs/wellpass34.md'),('Mollie 3.4','docs/mollie34.md'),
    ('Kapri CLOUD','docs/kapri34.md'),('Partnerprofile','docs/partnerprofile33.md'),
    ('Mollie testen','docs/mollie33.md'),('Wellpass testen','docs/wellpass33.md'),
    ('Kapri prüfen','docs/kapri33.md'), ('Zwei Fenster','docs/ansichten32.md'),
    ('Manager wechseln','docs/kopplung32.md'), ('Versionen vergleichen','docs/generationstest.md'),
    ('Testpartner anbinden','docs/partner32.md'), ('Spielanleitung','docs/simulator.md'),
    ('Studio ohne Personal','docs/nachtschicht.md'), ('Fälle prüfen','docs/fallansicht.md'),
    ('Fallregeln und Belege','docs/faelle.md'),('Kopplung im Labor','docs/kopplung31.md'),
    ('Spielmodus','docs/spielmodus.md'),('Schicht auf der Karte','docs/spiel-ui.md'),('Spielregeln und Vorfälle','docs/leben.md'),('Laborprozesse','docs/labor3.md'),('Testnetz','docs/partner3.md'),('SEPA-Simulation','docs/sim-billing.md'), ('Prüfkatalog','docs/sim_cases.md'),
    ('Eigene Testfolgen','docs/sim_custom.md'), ('Schnittstellen','docs/simulator-api.md'),
    ('Windows 11', 'docs/windows.md'), ('Linux','docs/linux.md'),
    ('Fehler und Support','docs/diagnose.md'), ('Beiträge und Mahnwesen','docs/finance.md'), ('Zutritt und Firmenfitness','docs/access.md'),
    ('KI und MCP','docs/ai.md'), ('Sicherung','docs/sicherung.md'),
    ('Browserprüfung','tests/browser/README.md'),('Teststand','STATUS.md'),('Roadmap','ROADMAP.md'),
    ('Architektur','docs/entwicklung.md'),('Git und Paketbau','docs/git.md'),
    ('Privatlizenz 1.0', 'LICENSE.md'), ('Drittkomponenten', 'DRITTKOMPONENTEN.md')]
# Zusätzliche Fachkapitel bei der nächsten Auslieferung automatisch einschließen.
known = {path for _, path in sections}
if len(known) != len(sections):
    raise ValueError("Ein Kapitel ist doppelt eingetragen.")
for source in sorted((root / "docs").glob("*.md")):
    path = source.relative_to(root).as_posix()
    if path not in known:
        title = source.read_text(encoding="utf-8").splitlines()[0].lstrip("# ")
        sections.append((title, path))

chapters = {path: f"kapitel-{n}" for n, (_, path) in enumerate(sections, 1)}
reference = re.compile(r'(?P<attr>href|src)="(?P<url>[^"]*)"')


def local_link(match, path):
    """Kapitel offline anspringen und Anlagen neben dem Handbuch öffnen."""
    address = urlsplit(unescape(match["url"]))
    if address.scheme in {"https", "http", "mailto"}:
        if match["attr"] != "href":
            raise ValueError(f"{path} enthält eine externe Ressource.")
        return match[0]
    if address.scheme or address.netloc or address.path.startswith("/"):
        raise ValueError(f"{path} enthält ein unerlaubtes Linkziel.")
    if not address.path:
        return match[0]  # Pandoc versieht lokale Überschriften mit dem Dokumentpräfix.
    target = (root / path).parent / unquote(address.path)
    name = target.resolve().relative_to(root.resolve()).as_posix()
    if not target.exists():
        raise FileNotFoundError(f"{path} verweist auf die fehlende Datei {name}.")
    if name in chapters:
        url = "#doc-" + address.fragment if address.fragment else "#" + chapters[name]
    else:
        url = name + ("/" if target.is_dir() else "")
        if address.query:
            url += "?" + address.query
        if address.fragment:
            url += "#" + address.fragment
    return match["attr"] + '="' + escape(url, quote=True) + '"'


# Ein gemeinsamer Pandoc-Lauf vermeidet pro Kapitel einen neuen Prozess.
delimiter = "<!-- ShapeMyGym-chapter -->"
sources = [(root / path).read_text(encoding="utf-8") for _, path in sections]
if any(delimiter in source for source in sources):
    raise ValueError("Kapitel enthält die reservierte Abschnittsmarke.")
book = ("\n\n" + delimiter + "\n\n").join(sources)
rendered = subprocess.run(
    ["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none", "--id-prefix", "doc-"],
    input=book.encode("utf-8"), capture_output=True, check=True
).stdout.decode("utf-8").split(delimiter)
if len(rendered) != len(sections):
    raise ValueError("Kapitelgrenze fehlt. Markdown-Quellen auf offene Codeblöcke prüfen.")
content = []
links = []
for i, ((title, path), body) in enumerate(zip(sections, rendered), 1):
    key = chapters[path]
    body = reference.sub(lambda match: local_link(match, path), body)
    links.append(f'<a href="#{key}">{i:02} · {escape(title)}</a>')
    content.append(f'<section id="{key}"><span class="label">ShapeMyGym &nbsp; / &nbsp; {i:02}</span>{body}<a href="#start">Zum Anfang ↑</a></section>')

html="""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShapeMyGym · Handbuch 3.27.0</title><style>
*{box-sizing:border-box}html{scroll-padding-top:2rem}body{margin:0;color:#122f38;background:#f3f7f6;font:16px/1.6 "Segoe UI",sans-serif}
nav{display:flex;flex-direction:column;background:#192941;padding:2rem 1.4rem;position:fixed;inset:0 auto 0 0;width:278px;overflow:auto}
nav small{color:#c1d3e2;margin:.2rem 0 1.15rem}nav label{color:white;font-weight:bold}
nav input{margin:.4rem 0;padding:.65rem;border:1px solid #8bb9b4;border-radius:.45rem;width:100%;font:inherit}
nav output{color:#d8ece6;font-size:.88rem;margin:.1rem 0 .7rem}#toc{display:flex;flex-direction:column;overflow:auto;min-height:0}
nav a[aria-current="location"]{background:#a7eddc;color:#132f3d}

nav a{color:white;text-decoration:none;padding:.4rem .6rem;border-radius:.5rem;font-size:15px}nav a:hover,nav a:focus{background:#ffa66b;color:#0f3236}
main{margin-left:278px;max-width:1220px;padding:2rem clamp(16px,4vw,85px)}
section{border:1px solid #dfe9e6;background:white;padding:clamp(16px,3vw,60px);border-radius:1rem;margin-bottom:2rem;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.16;letter-spacing:-.03em}h1{font-size:clamp(28px,3vw,43px);margin-top:.55rem}h2{font-size:24px;margin-top:1.8em}
h3{font-size:19px;color:#0b665a}.label{font-weight:bold;font-size:13px;text-transform:uppercase;letter-spacing:.13em;color:#00705c}
img{max-width:100%;border-radius:.7rem;border:1px solid #deebe8}table{border-collapse:collapse;font-size:.95em;width:100%;margin:1em 0}
th{background:#e2f5ee;text-align:left}th,td{border-bottom:1px solid #c9ded8;padding:.6rem;vertical-align:top}
a{color:#006854}li{margin-bottom:8px}code{font: .9em/1.55 Consolas,monospace;background:#eff4f4;border-radius:.3em;padding:.1em .3em}pre{padding:1rem;background:#eff4f4;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:.6em}
@media(max-width:870px){nav{position:static;width:auto;padding:1rem 1.4rem}#toc{max-height:12rem}main{margin:0;padding:10px}table{display:block;overflow:auto}td{min-width:120px}}
@media print{body{background:white;font-size:10pt}nav{display:none}main{margin:0;padding:0}section{border:0;break-before:page;padding:0}section:first-child{break-before:auto}tr,h2,h3,pre{break-inside:avoid}h2,h3{break-after:avoid}}
</style></head><body id="start"><nav><img style="border:0;border-radius:0;width:180px;margin-bottom:8px" src="Marke/ShapeMyGym-auf-Dunkel.svg" alt="ShapeMyGym"><small>Handbuch · 3.27.0 · Testbetrieb</small>
<label for="toc-search">Kapitel suchen</label>
<input id="toc-search" type="search" autocomplete="off" placeholder="z. B. Sicherung">
<output id="toc-count" aria-live="polite"></output><div id="toc">"""
index_script = """<script>
(() => {
  const box=document.getElementById('toc-search');
  const links=Array.from(document.querySelectorAll('#toc a'));
  const count=document.getElementById('toc-count');
  function filter(){
    const query=box.value.trim().toLocaleLowerCase('de');
    let n=0;
    for(const a of links){
      a.hidden=!a.textContent.toLocaleLowerCase('de').includes(query);
      if(!a.hidden)n++;
    }
    count.textContent=n+' von '+links.length+' Kapiteln';
  }
  function mark(){
    for(const a of links){
      if(a.hash===location.hash)a.setAttribute('aria-current','location');
      else a.removeAttribute('aria-current');
    }
  }
  box.addEventListener('input',filter);
  window.addEventListener('hashchange',mark);
  filter();
  mark();
})();
</script>"""
out = html + ''.join(links) + '</div></nav><main>' + ''.join(content) + '</main>' + index_script + '</body></html>'
# Interactive, read-only introduction. It does not open a database or server.
intro="""<section class="intro"><span class="label">ShapeMyGym / Interaktive Vorschau</span>
<h1>ShapeMyGym kennenlernen</h1>
<p><a href="#kapitel-1">Erste Schritte</a> · <a href="#kapitel-3">Studios einrichten</a> · <a href="#kapitel-4">Mitglieder-App</a></p>
<p>Für beide Studios <b>Start_Windows.cmd</b> oder <b>sh Start_Linux.sh</b> öffnen und in der Demo <b>Studioleitung → Standorte</b> wählen. Für die Zentrale <b>49_Einrichtung.cmd</b> oder <b>sh Einrichtung.sh</b> starten. Für die Spielwelt <b>01_Simulator.cmd</b> oder unter Linux <b>sh Simulator.sh</b> starten. Hier im Handbuch kannst du die Karte ohne Spielstand erkunden.</p>
<canvas id="tour" style="width:100%;display:block;border:3px solid #192941;border-radius:12px;image-rendering:pixelated" tabindex="0" aria-label="Interaktive Studiokarte"></canvas>
<p id="info" role="status">Klicke auf einen Raum oder auf den Eingang.</p>
<button id="walk">Einlass zeigen</button> <button id="night">Tag / Nacht</button> <button id="pause">Pause</button></section>
<style>.intro button{background:#ffad75;font:700 15px sans-serif;border:2px solid #192941;padding:10px;border-radius:7px;cursor:pointer;margin-bottom:6px}@media print{.intro{display:none}}</style>
<script src="web/sim/world.js"></script><script>
(function(){
const info=document.getElementById('info');
const jobs={entry:'Am Eingang wählst du einen Gast und dessen Vertrag.',reader:'Der QR-Leser verarbeitet ein kurzlebiges Ticket.',door:'Die Türmeldung wird unabhängig von der Zutrittsentscheidung erfasst.',emergency:'Die Notfreigabe bleibt im Modell bis zur Rückstellung aktiv.',desk:'Am Empfang legst du Verträge an und prüfst Testzahlungen.',lockers:'Ein Spind bleibt bis zur Rückgabe oder zum Ausgang reserviert.',exit:'Wer auscheckt, gibt den Platz und den Spind frei.',weights:'Wähle ein eingechecktes Mitglied für das Krafttraining.',cardio:'In der Spielwelt kannst du Gäste hierher schicken.',course:'Das Gruppentraining läuft im Spiel. Manuelle Kursbuchungen liegen in der Verwaltung.'};
const scene=window.createWorld(document.getElementById('tour'),key=>{info.textContent=jobs[key]});
scene.update({brand:{name:'ShapeMyGym',label:'Studio Nord'},signKey:'demo'});
let night=false,paused=false;
document.getElementById('walk').onclick=()=>{scene.play({name:'Mara',member_id:1,allowed:true});info.textContent='Beispielanimation mit bestätigtem Eintritt. Diese Vorschau erzeugt keinen Beleg.'};
document.getElementById('night').onclick=()=>scene.update({hour:(night=!night)?23:14});
document.getElementById('pause').onclick=e=>{paused=!paused;scene.update({speed:paused?0:1});e.target.textContent=paused?'Weiter':'Pause'};
})();
</script>"""
out = out.replace('<main>', '<main>' + intro, 1)
targets = set(re.findall(r' id="([^"]+)"', out))
unresolved = set(re.findall(r' href="#([^"]+)"', out)) - targets
if unresolved:
    raise ValueError("Fehlende Kapitelziele: " + ", ".join(sorted(unresolved)))
(root / 'Handbuch.html').write_text(out, encoding="utf-8")
print(f"ShapeMyGym · {len(sections)} Kapitel mit geprüften lokalen Links.")
