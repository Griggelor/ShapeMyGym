"""Studioalltag im Simulator. Nur JSON-Zustand, Spielzeit und fachliche Aufträge.

Der Prozess, der den Zustand hält, sichert auch die Reihenfolge der Befehle,
ihre Wiederholsicherheit und die Auslieferung der zurückgegebenen Effekte.
"""
from datetime import datetime, timezone
from .passage import SIGNALS
from hashlib import sha256
from typing import NamedTuple

from .common import TZ, ensure


MAX_OPEN = 12
BOARD_SIZE = 40
FEED_SIZE = 50
HIDDEN = {"intruder", "side_entry"}
EXTRA = HIDDEN | {"tailgate", "refused"}
SOCIAL = {"buddy", "community", "referral", "rumour"}
RANKS = ("Einarbeitung", "Schichtleitung", "Studioprofi", "Stammteam", "Lieblingsstudio")
NAMES = ("Nordlicht", "Eisenfuchs", "Kurskind", "Pulsuhr", "Studioeule", "Hantelheld",
         "Wellenreiter", "Kraftwerk", "Morgenrot", "Radwind", "Eichhörnchen", "Salto")


class Scene(NamedTuple):
    group: str
    zone: str
    minutes: int
    title: str
    detail: str
    # Entscheidung, Beschriftung, Reaktion aus Gästesicht.
    care: tuple
    quick: tuple
    missed: str


SCENES = {
    "intruder": Scene("Zutritt", "weights", 60, "Training ohne Zutritt",
        "Eine Person trainiert ohne Scan und ohne gültige Berechtigung. Auf der Einlassliste fehlt sie.",
        ("desk", "Zum Empfang begleiten", "Das Team hat die Berechtigung diskret geprüft und den Besuch beendet."),
        ("escort", "Training beenden", "Das Team hat die Person nach draußen begleitet."),
        "Jemand hat ohne Berechtigung bis zum Schluss mittrainiert."),
    "tailgate": Scene("Zutritt", "cardio", 30, "Zwei Gäste, ein Scan",
        "Eine zweite Person ist durch den offenen Eingang mitgegangen. Ein Gast meldet den Vorfall.",
        ("check", "Einlass gemeinsam prüfen", "Danke für die ruhige Klärung. Die zweite Person hat das Studio verlassen."),
        ("escort", "Person hinausbegleiten", "Das Team hat den zweiten Besuch beendet."),
        "Die zweite Person durfte einfach mittrainieren."),
    "side_entry": Scene("Zutritt", "course", 45, "Über den Nebeneingang",
        "Im Kurs trainiert jemand ohne Einlass. Nur ein Rundgang deckt diesen Fall auf.",
        ("trace", "Besuch beenden und Zugang prüfen", "Beim Rundgang wurde auch der Nebeneingang geprüft."),
        ("escort", "Besuch beenden", "Die zusätzliche Person ist gegangen. Die Ursache bleibt offen."),
        "Der Kurs endete ohne Abgleich der Teilnehmerliste."),
    "refused": Scene("Zutritt", "lockers", 25, "Trotz Ablehnung im Studio",
        "Nach abgelehntem Zutritt wird die Person in der Umkleide gesehen. Die Ablehnung bleibt bestehen.",
        ("clarify", "Zum Empfang und Grund klären", "Am Empfang wurde der abgelehnte Zutritt erklärt. Der Besuch ist beendet."),
        ("escort", "Person hinausbegleiten", "Die Person hat das Studio wieder verlassen."),
        "Trotz Ablehnung war jemand bis zum Ende im Studio."),
    "chip": Scene("Zutritt", "desk", 40, "Verlorener Transponder",
        "Ein Stammgast hat den Chip verloren und möchte ohne Nachweis ins Studio.",
        ("verify", "Zum Identitätsabgleich begleiten", "Der Empfang hat mir den Ablauf für einen Ersatz erklärt."),
        ("refer", "An die Verwaltung verweisen", "Ich kenne jetzt die Anlaufstelle für den Ersatz."),
        "Niemand konnte mir sagen, was ich mit dem verlorenen Chip tun soll."),
    "denied": Scene("Zutritt", "desk", 35, "Rückfrage nach Ablehnung",
        "Ein Gast möchte verstehen, warum der Einlass heute nicht geklappt hat.",
        ("explain", "Ergebnis gemeinsam ansehen", "Der Empfang hat sich für mein Problem Zeit genommen."),
        ("contact", "Kontakt zur Klärung nennen", "Ich weiß jetzt, wo ich nachfragen kann."),
        "Nach dem gescheiterten Check-in blieb meine Frage unbeantwortet."),
    "youth": Scene("Zutritt", "desk", 30, "Jugendtarif mit Zeitfenster",
        "Ein jugendlicher Gast möchte klären, zu welchen Zeiten sein Tarif gilt.",
        ("guide", "Zusammen passende Trainingszeiten suchen", "Für den nächsten Besuch haben wir eine gute Zeit gefunden."),
        ("schedule", "Trainingszeiten zeigen", "Ich kenne jetzt die Zeiten für meinen Tarif."),
        "Ich konnte niemanden zu meinem Tarif fragen."),
    "wrong_site": Scene("Zutritt", "desk", 45, "Am falschen Standort",
        "Der Tarif gilt am anderen Standort. Der Gast hat sich auf Angaben in der App verlassen.",
        ("options", "Standorte und Alternativen zeigen", "Jetzt weiß ich, wo ich trainieren kann."),
        ("explain", "Standortgrenze erklären", "Die Einschränkung wurde mir zumindest erklärt."),
        "Für diesen Weg hätte ich mir bessere Informationen gewünscht."),
    "partner": Scene("Empfang", "desk", 35, "Partnernachweis unklar",
        "Der Gast zeigt eine Bestätigung, am Empfang fehlt die Rückmeldung des Firmenfitnesspartners.",
        ("compare", "Status mit dem Gast abgleichen", "Das Team hat mir gezeigt, wie wir eine doppelte Anmeldung vermeiden."),
        ("wait", "Auf Rückmeldung verweisen", "Ich muss später noch einmal nach dem Status fragen."),
        "Ich bin mit ungeklärtem Partnerstatus nach Hause gegangen."),
    "daypass": Scene("Empfang", "desk", 30, "Tageskarte in der Warteschlange",
        "Der Gast wartet auf den Beleg und fragt, ob noch einmal gezahlt werden muss.",
        ("check", "Vorgang am Empfang erläutern", "Die offene Zahlung wurde erklärt. Ich musste nichts doppelt anstoßen."),
        ("receipt", "Belegprüfung empfehlen", "Ich soll mit dem Beleg wiederkommen."),
        "Die Unsicherheit mit der Tageskarte hat mich den Kurs gekostet."),
    "charge": Scene("Empfang", "desk", 90, "Beschwerde über Abbuchung",
        "Ein Selbstzahler widerspricht dem Betrag auf dem Kontoauszug. Der Gast ist hörbar aufgebracht.",
        ("private", "Vertrauliches Gespräch anbieten", "Endlich jemand, der mir in Ruhe den Klärungsweg erklärt hat."),
        ("office", "Sprechzeit nennen", "Die Abrechnung kann wohl nur das Büro klären."),
        "Ich warte noch auf eine Reaktion zu meiner Abbuchung."),
    "pause": Scene("Empfang", "desk", 75, "Kündigung statt Pause?",
        "Eine Stammkundin kann vorerst nicht trainieren und überlegt zu kündigen.",
        ("consult", "Optionen in Ruhe besprechen", "Ich kenne jetzt die Möglichkeiten und kann mich in Ruhe entscheiden."),
        ("form", "Kontaktweg nennen", "Ich weiß jetzt, wo ich meine Anfrage stellen kann."),
        "Bei Fragen zur Pause fühlte ich mich allein gelassen."),
    "crowd": Scene("Betrieb", "desk", 25, "Andrang nach Feierabend",
        "Mehrere Gäste möchten gleichzeitig hinein. Niemand kennt die Wartezeit.",
        ("queue", "Warteliste und Zeitfenster anbieten", "Die Wartezeit wurde transparent und fair organisiert."),
        ("update", "Wartezeit durchsagen", "Jetzt kennen wir wenigstens die Wartezeit."),
        "Ich bin nach langer Wartezeit wieder gegangen."),
    "locker": Scene("Betrieb", "lockers", 40, "Spind lässt sich nicht öffnen",
        "Ein Gast muss zum Bus. Das Schloss reagiert nicht, die Tasche ist noch im Spind.",
        ("help", "Spindservice organisieren", "Der Spindservice hat mir noch rechtzeitig geholfen."),
        ("support", "Servicestelle nennen", "Zumindest wusste ich, wo die zuständige Stelle ist."),
        "Wegen des Spinds habe ich meinen Bus verpasst."),
    "clean": Scene("Betrieb", "lockers", 50, "Beschwerde über Sauberkeit",
        "Nach dem großen Kurs liegen nasse Handtücher in der Umkleide.",
        ("clean", "Zwischenreinigung veranlassen", "Nach der Rückmeldung war die Umkleide schnell wieder sauber."),
        ("sign", "Andere Umkleide ausweisen", "Zum Glück gab es noch eine freie Umkleide."),
        "Die Umkleide war beim Gehen noch genauso schmutzig."),
    "machine": Scene("Betrieb", "cardio", 25, "Laufband ausgefallen",
        "Das Laufband ist außer Betrieb. Der nächste Gast wartet auf eine Alternative.",
        ("coach", "Ersatzgerät erklären", "Das Team hat mir direkt ein anderes Gerät gezeigt."),
        ("label", "Defekt kennzeichnen", "Das defekte Band ist nun klar gekennzeichnet."),
        "Ich habe auf ein defektes Gerät gewartet."),
    "heat": Scene("Betrieb", "cardio", 45, "Stickige Luft",
        "Im Cardio-Bereich häufen sich Beschwerden über die ausgefallene Lüftung.",
        ("move", "Technik rufen und Training verlegen", "Die Gruppe konnte in einen anderen Bereich wechseln."),
        ("announce", "Ausfall bekannt geben", "Ich komme nach der Reparatur wieder."),
        "Wegen der schlechten Luft bin ich früher gegangen."),
    "shift": Scene("Betrieb", "desk", 60, "Schicht ohne Ablösung",
        "Die Ablösung verspätet sich. Am Empfang warten Anfragen und eine Einweisung.",
        ("cover", "Vertretung koordinieren", "Trotz Engpass hat das Team alle Termine geschafft."),
        ("delay", "Einweisung verschieben", "Der Termin musste verschoben werden."),
        "Nach dem Schichtwechsel hat sich niemand mehr gekümmert."),
    "open_day": Scene("Betrieb", "desk", 90, "Tag der offenen Tür",
        "Eine Gruppe möchte das Studio kennenlernen. Die Fläche bleibt für das Training reserviert.",
        ("tour", "Geführte Rundgänge anbieten", "Die Führung hat mir richtig Lust auf das Studio gemacht."),
        ("info", "Infomaterial geben", "Ich konnte etwas zum Nachlesen mitnehmen."),
        "Wir haben am Eingang gewartet und sind wieder gegangen."),
    "first": Scene("Training", "weights", 45, "Zum ersten Mal im Studio",
        "Ein neuer Gast steht unschlüssig am Gerätepark und überlegt, wieder zu gehen.",
        ("intro", "Persönliche Einweisung anbieten", "Mein erster Besuch war dank der Einweisung richtig gut."),
        ("plan", "Orientierungsplan zeigen", "Mit dem Plan habe ich mich zurechtgefunden."),
        "Beim ersten Besuch habe ich mich verloren gefühlt."),
    "queue": Scene("Training", "weights", 35, "Streit um die Hantelbank",
        "Zwei Gruppen streiten über reservierte Geräte und lange Satzpausen.",
        ("mediate", "Wechsel gemeinsam vereinbaren", "Jetzt wechseln wir uns fair ab."),
        ("rules", "Hausregeln erklären", "Der Hinweis hat den Streit beendet."),
        "Der Streit um die Bank hat den Abend verdorben."),
    "privacy": Scene("Training", "weights", 20, "Ungewollt im Video",
        "Eine Person beschwert sich über eine Aufnahme auf der Trainingsfläche.",
        ("talk", "Beteiligte getrennt ansprechen", "Meine Beschwerde wurde diskret und ernsthaft behandelt."),
        ("stop", "Aufnahme beenden lassen", "Das Filmen wurde beendet."),
        "Meinen Hinweis auf die Aufnahme hat niemand aufgegriffen."),
    "noise": Scene("Training", "course", 35, "Musik zu laut",
        "Im Kursraum versteht die Gruppe die Ansagen kaum. Die Nachbarn melden sich ebenfalls.",
        ("sound", "Ton mit der Gruppe abstimmen", "Die Lautstärke passt jetzt und wir verstehen die Ansagen."),
        ("lower", "Lautstärke senken", "Immerhin war es danach leiser."),
        "Mit der lauten Musik konnte ich dem Kurs kaum folgen."),
    "overflow": Scene("Kurse", "course", 20, "Kurs überbucht",
        "Für die letzte Matte melden sich mehrere Gäste mit Reservierung.",
        ("waitlist", "Reihenfolge klären und Ersatz anbieten", "Wir haben eine faire Lösung für den vollen Kurs gefunden."),
        ("next", "Nächsten Kurs nennen", "Vielleicht klappt es beim nächsten Termin."),
        "Mit Reservierung kam ich trotzdem nicht zum Zug."),
    "absent": Scene("Kurse", "course", 15, "Warteliste trotz freier Plätze",
        "Zwei Plätze sind reserviert, doch die Teilnehmenden erscheinen nicht.",
        ("standby", "Nachrückende persönlich informieren", "Ich konnte über die Warteliste kurzfristig mitmachen."),
        ("call", "Freie Plätze ausrufen", "Die offenen Plätze wurden ausgerufen."),
        "Wir standen vor dem Kursraum und drinnen blieben Plätze frei."),
    "coach": Scene("Kurse", "course", 30, "Kursleitung fällt aus",
        "Die Gruppe wartet bereits im Raum. Der geplante Kurs kann so nicht stattfinden.",
        ("replace", "Ersatzprogramm organisieren", "Das Ersatzprogramm hat uns positiv überrascht."),
        ("cancel", "Gruppe über Ausfall informieren", "Zumindest wurde der Ausfall erklärt."),
        "Die Kursleitung kam nicht und niemand hat uns informiert."),
    "buddy": Scene("Gemeinschaft", "desk", 60, "Training zu zweit",
        "Ein Stammgast möchte eine Freundin mitbringen. Sie interessiert sich für ein Probetraining.",
        ("refer", "Gemeinsames Kennenlernen anbieten", "Zusammen fällt der erste Schritt viel leichter."),
        ("info", "Infos zum Probetraining geben", "Meine Freundin hat die Informationen mitgenommen."),
        "Wir hätten gern zusammen angefangen. Jetzt schauen wir uns anderswo um."),
    "referral": Scene("Gemeinschaft", "desk", 90, "Empfehlung aus dem Verein",
        "Ein Vereinsmitglied fragt nach einem unverbindlichen Kennenlerntermin für den Trainingspartner.",
        ("invite", "Gemeinsamen Termin besprechen", "Wir haben unseren ersten gemeinsamen Besuch geplant."),
        ("times", "Öffnungszeiten nennen", "Die Öffnungszeiten passen vielleicht."),
        "Schade, auf unsere Empfehlung kam keine Reaktion."),
    "community": Scene("Gemeinschaft", "course", 90, "Kursgruppe sucht Anschluss",
        "Die neuen Kursteilnehmenden hätten gern jemanden zum gemeinsamen Training.",
        ("match", "Freiwillige Tandems vermitteln", "Wir haben uns für das nächste Training verabredet."),
        ("board", "Auf die Pinnwand hinweisen", "Vielleicht finde ich über den Aushang jemanden."),
        "Die neue Gruppe blieb unter sich."),
    "rumour": Scene("Gemeinschaft", "lockers", 40, "Gerücht in der Umkleide",
        "Eine unbestätigte Meldung über wegfallende Kurse sorgt für Unruhe.",
        ("clarify", "Kursplan persönlich erklären", "Nach der Erklärung herrscht wieder Klarheit."),
        ("notice", "Auf aktuellen Plan verweisen", "Ich schaue noch einmal auf den Aushang."),
        "Über die Gerüchte zum Kursplan spricht schon die ganze Gruppe."),
}


REMOTE = dict(unstaffed=False, detection="sensor", signal="normal", window=45, followRate=5)
ON_SITE = {"shift", "first", "open_day", "chip", "coach"}
DETAILS = {
    "intruder": "Die Belegung stimmt nicht mit den Check-ins überein. Wer die Tür geöffnet hat, bleibt zu prüfen.",
    "tailgate": "Zwei Personen sind am Eingang durchgegangen. Es gab nur eine Freigabe.",
    "side_entry": "Eine Person ist über den Nebeneingang gekommen. Ein Scan am Haupteingang reicht für die Zuordnung nicht aus.",
    "refused": "Trotz Ablehnung ist jemand im Studio. Es gibt keinen gesicherten Bezug zu einer Türöffnung.",
}


def scene(kind, remote):
    sc = SCENES[kind]
    if not remote:
        return sc
    if kind in EXTRA:
        return sc._replace(detail=DETAILS[kind],
            care=(sc.care[0], "Per Gegensprechanlage klären", "Nach dem Gespräch hat der zusätzliche Gast das Studio verlassen."),
            quick=(sc.quick[0], "Zum Verlassen auffordern", "Die Durchsage hat den Besuch beendet."))
    def text(t):
        return t.replace("am Empfang", "im Ferndienst").replace("Der Empfang", "Der Ferndienst").replace("Empfang", "Ferndienst")
    return Scene(*(text(t) if type(t) is str else tuple(map(text, t)) if type(t) is tuple else t for t in sc))


def initial():
    return dict(**REMOTE, reports=[], automatic=True, social=False, rate=12, last=0, seq=0, cases=[], reviews=[],
                feed=[], friends=[], ratings=0, star_sum=0, replies=0, referrals=0, solved=0,
                missed=0, discoveries=0, on_time=0, streak=0, record=0, xp=0, reputation=70,
                mood=75, work=0, arrivals=0, next_complaint=0)


def _clamp(value):
    return min(100, max(0, value))


def unregistered(life):
    """Diese Personen fehlen in der regulären Anwesenheitsliste."""
    return sum(c["kind"] in EXTRA for c in life["cases"])


def demand(life, visits):
    """Tatsächliche Sollbesuche am nächsten Planungslauf. Null bleibt null."""
    if not life["social"] or not visits:
        return visits
    # Ausgangsprofil ist neutral. Höchstens drei aktive Tandems zählen.
    change = int((life["reputation"] + life["mood"] - 145) / 12) + min(3, len(life["friends"]))
    return min(80, max(1, visits + min(6, max(-6, change))))


def _load(life, world):
    physical = len(world["inside"]) + unregistered(life)
    occupancy = min(40, 40 * physical // max(1, world["config"]["capacity"]))
    return _clamp(occupancy + 6 * len(life["cases"]) + life["work"])


def _reply_choices(r):
    if r["stars"] < 3:
        personal = "Es tut uns leid, dass dein Besuch so lief. Wir würden das gern persönlich am Empfang mit dir klären."
    elif r["stars"] == 3:
        personal = "Danke für deinen Hinweis. Wir möchten beim nächsten Besuch nachfragen, was wir verbessern können."
    else:
        personal = "Vielen Dank für das Lob! Wir geben es gern an die Schicht weiter. Bis zum nächsten Training!"
    return [dict(id="personal", label="Persönlich antworten", text=personal),
            dict(id="short", label="Kurz bedanken", text="Danke für deine Rückmeldung.")]


def _options(life, world, case):
    sc = scene(case["kind"], life["unstaffed"])
    overloaded = _load(life, world) >= 75
    extra = ""
    if case["kind"] in {"buddy", "community", "referral"}:
        extra = " · Tandem" if life["social"] else " · Soziale Effekte aus"
    # Wer sich bei hoher Last besonders viel Zeit nimmt, lässt andere warten.
    care = ("Andere Gäste warten · +22 Last" if overloaded else "Mehr Betreuung · +22 Last") + extra
    quick = "Team schonen · +5 Last"
    return [dict(id=k, label=label, hint=hint)
            for (k, label, _), hint in ((sc.care, care), (sc.quick, quick))]


def view(life, game, world):
    """Öffentliche, abgeleitete Werte. Alle Zähler und IDs sind standortlokal."""
    cases, extras, reviews = [], [], []
    for c in life["cases"]:
        sc = scene(c["kind"], life["unstaffed"])
        cases.append(dict(id=c["id"], kind=c["kind"], title=sc.title, detail=sc.detail,
                          zone=sc.zone, at=c["at"], detected=c["detected"], late=c["late"],
                          evidence=c.get("evidence"), incident_id=c.get("incident_id"),
                          remaining=max(0, c["due"] - game["elapsed"]),
                          choices=_options(life, world, c) if c["detected"] else []))
        if c["kind"] in EXTRA:
            extras.append(dict(id=c["id"], member_id=-c["id"], name="Unbekannt",
                               zone=sc.zone, detected=c["detected"]))
    for r in life["reviews"]:
        reviews.append(dict(r, choices=[] if r["reply"] else _reply_choices(r)))
    catalog = [dict(kind=k, group=sc.group, title=sc.title, detail=sc.detail, zone=sc.zone,
                    minutes=sc.minutes, hidden=k in HIDDEN) for k in SCENES if not life["unstaffed"] or k not in ON_SITE
               for sc in [scene(k, life["unstaffed"])]]
    goals = [
        ("Einen Zutritt aus der Ferne erkennen" if life["unstaffed"] else "Auf einem Rundgang eine Person entdecken", life["discoveries"] > 0),
        ("Drei Fälle vor der ersten Beschwerde lösen", life["on_time"] >= 3),
        ("Auf eine Bewertung antworten", life["replies"] > 0),
        ("Fünf Fälle in Folge lösen", life["record"] >= 5),
        ("Zehn Situationen klären", life["solved"] >= 10),
    ]
    if life["social"] or life["referrals"]:
        goals.append(("Eine Empfehlung gewinnen", life["referrals"] > 0))
    visits = game.get("visits", 0)
    level = min(len(RANKS), 1 + life["xp"] // 100)
    out = {k: life[k] for k in ("automatic", "social", "rate", "solved", "missed", "xp", "mood",
                                 "reputation", "ratings", "referrals", "streak", "replies")}
    return dict(out, **{k: life[k] for k in REMOTE}, reports=life["reports"], booked=len(world["inside"]), physical=len(world["inside"]) + len(extras),
                unregistered=len(extras), extras=extras, demand=demand(life, visits) - visits,
                stars=round(life["star_sum"] / max(1, life["ratings"]), 2),
                level=level, rank=RANKS[level - 1], load=_load(life, world), open=len(cases),
                goals=[dict(title=title, done=done) for title, done in goals],
                cases=cases, reviews=reviews, feed=[dict(e) for e in life["feed"]], catalog=catalog,
                friends=[dict(pair) for pair in life["friends"]])


class _Shift:
    """Kurzlebige Verarbeitung eines Befehls oder Zeitschrittes."""
    def __init__(self, life, game, world, emit):
        self.life = life
        self.allow_reviews=game.get("events36",{}).get("reviews",True)
        self.selection = game.get("events36",{}).get("scenes")
        self.world = world
        self.emit = emit
        self.effects = []
        self.seed = f"{world['site']}/{game['seed']}"
        self.end = self.minute = game["elapsed"]
        now = datetime.fromisoformat(game["at"]).replace(tzinfo=TZ, fold=game.get("fold", 0))
        self.epoch = now.timestamp() - self.end * 60

    def stamp(self):
        return datetime.fromtimestamp(self.epoch + self.minute * 60, TZ)

    def at(self):
        return self.stamp().strftime("%Y-%m-%dT%H:%M")

    def roll(self, salt, n=100):
        """Unabhängige Lose. Kein Zufallsfortschritt durch Statusabfragen oder kleinere Ticks."""
        key = f"{self.seed}/{self.minute}/{salt}"
        return int.from_bytes(sha256(key.encode()).digest()[:8], "big") % n

    def number(self):
        self.life["seq"] += 1
        return self.life["seq"]

    def log(self, event, **data):
        self.emit("life." + event, dict(data, elapsed=self.minute, mood=self.life["mood"],
                  reputation=self.life["reputation"], xp=self.life["xp"],
                  load=_load(self.life, self.world), unregistered=unregistered(self.life)))

    def feed(self, title, text, tone="neutral"):
        items = self.life["feed"]
        items.insert(0, dict(id=self.number(), at=self.at(), title=title, text=text, tone=tone))
        del items[FEED_SIZE:]

    def score(self, mood=0, reputation=0, work=0, xp=0):
        for key, delta in (("mood", mood), ("reputation", reputation), ("work", work)):
            self.life[key] = _clamp(self.life[key] + delta)
        self.life["xp"] += xp

    def review(self, stars, text, source, case=0, alias=None):
        if not self.allow_reviews:
            return
        s = self.life
        rid = self.number()
        if alias is None:
            alias = NAMES[self.roll(f"alias/{rid}", len(NAMES))] + str(10 + self.roll(f"suffix/{rid}", 90))
        s["ratings"] += 1
        s["star_sum"] += stars
        s["reviews"].insert(0, dict(id=rid, at=self.at(), alias=alias, stars=stars, text=text,
                                    reply="", case_id=case))
        del s["reviews"][BOARD_SIZE:]
        self.score(reputation=stars - 3)
        self.log("review", id=rid, source=source, stars=stars, event_id=case)

    def reply(self, rid, choice):
        r = next((r for r in self.life["reviews"] if r["id"] == rid), None)
        ensure(r and not r["reply"], "Die Bewertung ist beantwortet oder nicht mehr auf dem Board.")
        answer = next((o for o in _reply_choices(r) if o["id"] == choice), None)
        ensure(answer, "Bitte eine der angebotenen Antworten wählen.")
        r.update(reply=answer["text"], replied_at=self.at())
        self.life["replies"] += 1
        if choice == "personal":
            self.score(mood=2 if r["stars"] < 3 else 1, reputation=1, work=7, xp=5)
            msg = "Der Gast gibt dem Team eine weitere Chance." if r["stars"] < 3 else "Die persönliche Antwort kommt gut an."
        else:
            self.score(work=1, xp=2)
            msg = "Die kurze Rückmeldung ist auf dem Board sichtbar."
        self.feed("Antwort an " + r["alias"], msg, "good")
        self.log("reply", id=rid, action=choice, stars=r["stars"])

    def spawn(self, kind, source, detected=None):
        s = self.life
        remote = s["unstaffed"] and kind in EXTRA
        ensure(not s["unstaffed"] or kind not in ON_SITE, "Vor-Ort-Szene im Ferndienst nicht verfügbar.")
        sc = scene(kind, s["unstaffed"])
        ensure(len(s["cases"]) < MAX_OPEN, "Bitte zuerst einen offenen Fall abschließen.")
        found = kind not in HIDDEN if detected is None else detected
        new = dict(id=self.number(), kind=kind, at=self.at(), due=self.minute + sc.minutes,
                   warning=self.minute + sc.minutes // 2, detected=found, late=False)
        if remote:
            found = False
            new.update(detected=False, evidence="waiting", capture=dict(
               source=s["detection"], signal=s["signal"], window=s["window"],
               at=self.stamp().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               reader=self.world["config"]["reader"]))
            if s["detection"] != "witness":
                self.effects.append(dict(op="sense", id=new["id"]))
        s["cases"].append(new)
        self.feed(sc.title if found else "Ungezählter Gast", sc.detail if found else
                  ("Der Ferndienst wartet auf eine Meldung." if remote else
                   "Die Belegung weicht von den Check-ins ab. Ein Rundgang hilft."), "warn")
        self.log("spawn", id=new["id"], kind=kind, detected=found, source=source, zone=sc.zone)
        if found:
            self.task(new)

    def task(self, case):
        if "capture" in case:
            self.effects.append(dict(op="witness", id=case["id"]))
            return
        self.effects.append(dict(op="task", id=case["id"], title=SCENES[case["kind"]].title))

    def detect(self, case, source):
        case["detected"] = True
        self.task(case)
        sc = scene(case["kind"], self.life["unstaffed"])
        self.feed(sc.title, sc.detail, "warn")
        self.log("detect", id=case["id"], kind=case["kind"], zone=sc.zone, source=source)

    def inspect(self):
        found = [c for c in self.life["cases"] if not c["detected"]]
        if found:
            self.life["discoveries"] += len(found)
            self.score(work=6, xp=5 * len(found))
            for c in found:
                self.detect(c, "inspect")
        else:
            self.feed("Ferndienst" if self.life["unstaffed"] else "Rundgang", "Keine weiteren Abweichungen festgestellt.")
        booked = len(self.world["inside"])
        self.log("inspect", new=len(found), booked=booked, physical=booked + unregistered(self.life))

    def friends(self, case):
        s = self.life
        fid = case["id"]
        i = self.roll(f"duo/{fid}", len(NAMES))
        j = (i + 1 + self.roll(f"friend/{fid}", len(NAMES) - 1)) % len(NAMES)
        duo = f"{NAMES[i]} & {NAMES[j]}"
        s["friends"].insert(0, dict(id=fid, name=duo, due=self.minute + 1440))
        del s["friends"][12:]
        self.feed("Trainingsduo", duo + " verabreden sich für morgen.", "good")
        self.log("friends", id=fid, kind=case["kind"])
        if case["kind"] != "community":
            s["referrals"] += 1
            self.effects.append(dict(op="lead", id=fid))
            self.feed("Empfehlung", "Ein Gast möchte das Studio kennenlernen.", "good")
            self.log("lead", id=fid, referrals=s["referrals"])

    def reunion(self, duo):
        s = self.life
        s["friends"].remove(duo)
        if s["mood"] >= 55 and s["reputation"] >= 50:
            self.feed("Wiedersehen", duo["name"] + " bestätigen ihren Trainingsplan. Das motiviert die Gruppe.", "good")
            self.score(mood=2, xp=5)
            self.review(5, "Seit wir uns hier verabreden, bleiben wir am Ball!", "friends", duo["id"], duo["name"])
        else:
            self.feed("Absage", duo["name"] + " sagen wegen der Stimmung im Studio ab.", "warn")
            self.score(mood=-1)
        self.log("reunion", id=duo["id"])

    def resolve(self, cid, choice):
        s = self.life
        c = next((c for c in s["cases"] if c["id"] == cid), None)
        ensure(c, "Der Fall ist abgeschlossen oder nicht verfügbar.")
        ensure(c["detected"], "Zuerst eine Meldung auslösen." if s["unstaffed"] else "Zuerst einen Rundgang machen.")
        sc = scene(c["kind"], self.life["unstaffed"])
        ensure(choice in (sc.care[0], sc.quick[0]), "Bitte eine der angebotenen Maßnahmen wählen.")
        care = choice == sc.care[0]
        overloaded = care and _load(s, self.world) >= 75
        s["cases"].remove(c)
        s["solved"] += 1
        s["on_time"] += int(not c["late"])
        s["streak"] += 1
        s["record"] = max(s["record"], s["streak"])
        self.score(mood=(-2 if overloaded else 4) if care else 1,
                   work=22 if care else 5, xp=(15 if care else 10) + (0 if c["late"] else 5))
        _, label, reaction = sc.care if care else sc.quick
        self.effects.append(dict(op="done", id=cid))
        self.feed(sc.title + " · " + label, reaction, "good")
        self.log("resolve", id=cid, action=choice, kind=c["kind"], stage="late" if c["late"] else "early")
        self.review((5 if care else 4) - int(c["late"]), reaction, "resolve", cid)
        if overloaded:
            self.feed("Warteschlange im Ferndienst" if s["unstaffed"] else "Stau am Empfang", "Während der Betreuung mussten andere Gäste warten.", "warn")
            self.review(2, "Das Team war beschäftigt und die Schlange wurde immer länger.", "load", cid)
        if care and s["social"] and c["kind"] in {"buddy", "referral", "community"}:
            self.friends(c)

    def warn(self, c):
        c["late"] = True
        if not c["detected"] and c["kind"] == "intruder":
            self.detect(c, "complaint")
        if c["detected"]:
            self.score(mood=-2)
            self.feed(SCENES[c["kind"]].title, "Eine Beschwerde ist eingegangen. Die Zeit wird knapp.", "warn")
        self.log("escalate", id=c["id"], kind=c["kind"], detected=c["detected"])

    def miss(self, c):
        s = self.life
        sc = scene(c["kind"], self.life["unstaffed"])
        s["cases"].remove(c)
        s["missed"] += 1
        s["streak"] = 0
        self.score(mood=-4 if c["detected"] else -1)
        text = sc.missed + (" Die zusätzliche Person ist gegangen." if c["kind"] in EXTRA else "")
        self.feed("Verpasst · " + sc.title, text, "bad")
        self.log("missed", id=c["id"], kind=c["kind"], detected=c["detected"])
        # Ohne Entdeckung gibt es weder eine Meldung an die Verwaltung noch eine öffentliche Beschwerde.
        if c["detected"]:
            self.review(1 if c["kind"] in EXTRA else 2, sc.missed, "missed", c["id"])

    def selected(self,kind):
        return self.selection is None or kind in self.selection

    def hour(self):
        s = self.life
        hour = self.stamp().hour
        if not s["automatic"] or not 6 <= hour < 22 or self.roll("hour") >= s["rate"]:
            return
        if len(s["cases"]) >= MAX_OPEN:
            self.log("limit", stage="hour")
            return
        # Eine Szene wird pro Ziehung höchstens einmal eröffnet. Tageszeit und
        # tatsächliche Auslastung gewichten die Auswahl, kein Profil ist Pflicht.
        pool = [k for k in SCENES if s["social"] or k not in SOCIAL]
        if _load(s, self.world) >= 55:
            pool += ["crowd", "locker", "queue", "overflow"] * 3
        if hour < 10:
            pool += ["first", "machine", "daypass", "clean"]
        elif hour >= 16:
            pool += ["crowd", "tailgate", "coach", "noise", "overflow", "absent"]
        if s["social"] and s["reputation"] >= 75:
            pool += ["buddy", "community", "referral"] * 2
        if s["social"] and s["mood"] < 45:
            pool += ["rumour"] * 3
        if s["unstaffed"]:
            pool = [k for k in pool if k not in ON_SITE]
        pool = [k for k in pool if self.selected(k)]
        if pool:
            self.spawn(pool[self.roll("scene", len(pool))], "hour")

    def arrival(self, arrival):
        s = self.life
        if not s["automatic"]:
            return
        s["arrivals"] += 1
        granted = bool(arrival.get("allowed"))
        if (granted and self.selected("tailgate") and s["unstaffed"] and len(s["cases"]) < MAX_OPEN
                and self.roll(f"passage/{s['arrivals']}") < s["followRate"]):
            self.spawn("tailgate", "arrival")
        full = len(self.world["inside"]) + unregistered(s) >= self.world["config"]["capacity"]
        busy = full or _load(s, self.world) >= 75
        # Reaktionen hängen an der laufenden Nummer, nie an personenbezogenen Daten.
        roll = self.roll(f"arrival/{s['arrivals']}")
        if (not granted or busy) and roll < s["rate"] and self.minute >= s["next_complaint"] and len(s["cases"]) < MAX_OPEN:
            if full or granted:
                kind = "crowd"
            elif self.roll("unregistered", 5) == 0:
                kind = "refused"
            elif arrival.get("kind") in ("epassi", "hansefit", "wellpass"):
                kind = "partner"
            elif arrival.get("kind") == "day":
                kind = "daypass"
            elif arrival.get("kind") == "u18":
                kind = "youth"
            else:
                kind = "charge" if arrival.get("decision") == "payment" else "denied"
            if self.selected(kind):
                self.spawn(kind, "arrival")
                s["next_complaint"] = self.minute + 60
        elif roll < (20 if not granted else 12):
            if not granted:
                self.review(3, "Heute hat der Einlass nicht geklappt. Ich versuche es noch einmal.", "arrival")
            elif busy:
                self.review(3, "Die Fläche war heute voll. Nächstes Mal komme ich früher.", "arrival")
            elif s["mood"] < 50:
                self.review(3, "Genug Platz, die Stimmung könnte aber besser sein.", "arrival")
            else:
                self.review(4, "Der Check-in ging schnell und ich konnte direkt loslegen.", "arrival")

    def advance(self):
        s = self.life
        cursor = s["last"]
        ensure(cursor <= self.end, "Die Spieluhr darf im selben Spielstand nicht zurücklaufen.")
        while cursor < self.end:
            # Sprung exakt zur nächsten Frist. Die Reihenfolge bei gleicher Minute
            # gilt auch dann, wenn der Aufrufer alle Minuten einzeln übergibt.
            due = [c["due"] if c["late"] else c["warning"] for c in s["cases"]]
            due.extend(duo["due"] for duo in s["friends"])
            self.minute = min([self.end, (cursor // 60 + 1) * 60] + due)
            self.score(work=cursor // 2 - self.minute // 2)
            for c in s["cases"][:]:
                if self.minute == c["due"]:
                    self.miss(c)
                elif self.minute == c["warning"]:
                    self.warn(c)
            for duo in s["friends"][:]:
                if self.minute == duo["due"]:
                    self.reunion(duo)
            if self.minute % 60 == 0:
                self.hour()
            cursor = self.minute
        s["last"] = self.end

    def settings(self, patch):
        ensure(type(patch) is dict and patch and patch.keys() <= ({"automatic", "social", "rate"} | REMOTE.keys()),
               "Bitte bekannte Einstellungen für den Studioalltag wählen.")
        for k, v in patch.items():
            ensure(type(v) is type(self.life[k]), "Datentyp in den Einstellungen für den Studioalltag prüfen.")
            if k == "unstaffed" and v != self.life[k]:
                ensure(not any(c["kind"] in EXTRA or v and c["kind"] in ON_SITE for c in self.life["cases"]),
                       "Erst zusätzliche Personen und offene Vor-Ort-Fälle klären oder die Zeit weiterlaufen lassen.")
            if k == "detection":
                ensure(v in ("witness", "video", "sensor"), "Quelle der Meldung prüfen.")
            if k == "signal":
                ensure(v in SIGNALS, "Signalart prüfen.")
            if k == "window":
                ensure(1 <= v <= 300, "Zeitfenster von 1 bis 300 Sekunden wählen.")
            if k in ("rate", "followRate"):
                ensure(0 <= v <= 100, "Häufigkeit zwischen 0 und 100 wählen.")
        self.life.update(patch)
        if not self.life["social"]:
            self.life["friends"].clear()
        self.log("settings", **{k: self.life[k] for k in ("automatic", "social", "rate", *REMOTE)})


def training_review(life, game, world, emit, review):
    """Erlebnis aus abgeschlossener Trainingseinheit im regulären Spielboard."""
    shift=_Shift(life,game,world,emit)
    shift.review(review["stars"],review["text"],"training",alias=review["author"])


def tick(life, game, world, emit, arrival=None):
    """Spieluhr vorrücken. Eine Ankunft genau einmal nach ihrer Einlassentscheidung übergeben."""
    shift = _Shift(life, game, world, emit)
    shift.advance()
    if arrival is not None:
        shift.arrival(arrival)
    return shift.effects


def apply(life, game, world, d, emit):
    """Befehl an der aktuellen Spielminute ausführen. Die Spieluhr wird extern gestellt."""
    ensure(type(d) is dict and type(d.get("cmd")) is str, "Aktion für den Studioalltag wählen.")
    cmd = d["cmd"]
    fields = {"spawn": {"cmd", "kind", "detected"}, "inspect": {"cmd"},
              "settings": {"cmd", "settings"}, "resolve": {"cmd", "id", "choice"},
              "reply": {"cmd", "id", "choice"}}
    ensure(cmd in fields and d.keys() <= fields[cmd], "Aktion und Felder für den Studioalltag prüfen.")
    shift = _Shift(life, game, world, emit)
    if cmd == "settings":
        shift.settings(d.get("settings"))
    elif cmd == "inspect":
        shift.inspect()
    elif cmd == "spawn":
        kind = d.get("kind")
        ensure(type(kind) is str and kind in SCENES, "Einen Vorfall aus dem Katalog wählen.")
        if "detected" in d:
            ensure(type(d["detected"]) is bool and kind in EXTRA,
                   "Erkennung nur für eine zusätzliche Person wählen.")
        shift.spawn(kind, "manual", d.get("detected"))
    else:
        ensure(type(d.get("id")) is int and d["id"] > 0 and type(d.get("choice")) is str,
               "Fall oder Bewertung und Antwort prüfen.")
        if cmd == "resolve":
            shift.resolve(d["id"], d["choice"])
        else:
            shift.reply(d["id"], d["choice"])
    return shift.effects
