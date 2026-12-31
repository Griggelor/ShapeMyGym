"""Standortbezogene Einrichtung und Modellrechnung. Ohne Verwaltung oder Zahlungsanbieter."""
from .common import ensure


BASE = {
    "run1": ("Laufband 1", "cardio"), "run2": ("Laufband 2", "cardio"),
    "bike": ("Ergometer", "cardio"), "rack": ("Kniebeugen", "weights"),
    "bells": ("Kurzhanteln", "weights"), "bench": ("Hantelbank", "weights"),
    "mat1": ("Kursmatte 1", "course"), "mat2": ("Kursmatte 2", "course"),
    "mat3": ("Kursmatte 3", "course"),
}
EXTRA = {"run3": ("Laufband 3", "cardio"), "bells2": ("Kurzhanteln 2", "weights"),
         "mat4": ("Kursmatte 4", "course")}
ALL = dict(BASE, **EXTRA)
# Reine Spielgrößen in Cent. Anschaffung und laufende Kosten pro 1.440 Spielminuten.
PRICES = {"run3": (72000, 600), "bells2": (35000, 200), "mat4": (12000, 50)}
OPENING = 85000
ROOMS = ("cardio", "weights", "course")


def _new():
    return dict(revision=0, orders={k:[i for i in BASE if BASE[i][1] == k] for k in ROOMS},
                ownership={}, purchases=0, proceeds=0, operating=0, archive={}, journal=[])


def active(game):
    """Die interne Auswahlreihenfolge bleibt von der Darstellung unabhängig."""
    owned = game.get("build", {}).get("ownership")
    if not owned:
        return BASE
    return {k:v for k,v in ALL.items() if k in BASE or k in owned}


def layout(game):
    return game.get("build", {}).get("orders") or _new()["orders"]


def _values(game, state, sid):
    price, fee = PRICES[sid]
    age = game["elapsed"] - state["ownership"][sid]
    # Bei Anschaffung 80 % Wiederverkaufswert. Danach linear auf 20 % in 180 Tagen.
    depreciation = price * 60 * min(age, 180 * 1440) // (100 * 180 * 1440)
    return age, price * 80 // 100 - depreciation, age * fee // 1440


def view(game):
    state = game.get("build") or _new()
    sums = game.get("season", {}).get("totals", {})
    net = sums.get("valueCent", 0) - sums.get("costCent", 0)
    resale, costs, daily = 0, state["operating"], 0
    catalog = []
    for sid, (name, zone) in EXTRA.items():
        owned = sid in state["ownership"]
        age, sell, cost = _values(game, state, sid) if owned else (0, 0, 0)
        price, fee = PRICES[sid]
        if owned:
            daily += fee
            costs += cost
            resale += sell
        catalog.append(dict(id=sid, name=name, zone=zone, bought=owned, age=age,
                            priceCent=price, dailyCent=fee, sellCent=sell, operatingCent=cost))
    cash = OPENING + net - state["purchases"] + state["proceeds"] - costs
    return dict(revision=state["revision"], openingCent=OPENING, cashCent=cash, resaleCent=resale,
                netCent=net, worthCent=cash+resale, dailyCent=daily, boughtCent=state["purchases"],
                soldCent=state["proceeds"], operatingCent=costs, catalog=catalog,
                test=game.get("events36", {}).get("mode") == "test",
                orders={k:v.copy() for k,v in state["orders"].items()},
                journal=[r.copy() for r in state["journal"]],
                retired=[dict(id=k, name=EXTRA[k][0], **v) for k,v in state["archive"].items()])


def action(game, world, life, emit, body):
    """Bauen nur nach Adminprüfung und Wiederholungsschutz über sim.life."""
    ensure(not game["running"], "Vor dem Umbau bitte die Uhr anhalten.")
    ensure(type(body) is dict and set(body)-{"quoteCent"} == {"cmd", "action", "target", "revision"}
           and body["cmd"] == "build"
           and ("quoteCent" not in body or (type(body["quoteCent"]) is int and body["action"] in ("buy", "sell")))
           and type(body["target"]) is str and type(body["action"]) is str
           and type(body["revision"]) is int, "Bauauftrag prüfen.")
    state = game.get("build") or _new()
    ensure(state["revision"] == body["revision"], "Der Ausbau wurde geändert. Bitte neu laden.")
    kind, target = body["action"], body["target"]
    order, owned = state["orders"], state["ownership"]
    first = view(game)
    amount = 0
    if kind == "flip":
        ensure(target in ROOMS, "Raum auswählen.")
        zone = target
        order[zone].reverse()
    elif kind == "left":
        ensure(target in active(game), "Aufgestelltes Gerät auswählen.")
        zone = ALL[target][1]
        ids = order[zone]
        i = ids.index(target)
        ids[i-1], ids[i] = ids[i], ids[i-1]
    else:
        ensure(kind in ("buy", "sell") and target in EXTRA, "Kauf oder Verkauf prüfen.")
        zone = EXTRA[target][1]
        if kind == "buy":
            ensure(target not in owned, "Diese Erweiterung steht bereits im Studio.")
            price = PRICES[target][0]
            ensure(first["test"] or first["cashCent"] >= price, "Das Ausbaubudget reicht noch nicht.")
            # Testbetrieb darf negative Mittel zeigen. Die Kosten bleiben beim Moduswechsel erhalten.
            amount = -price
            ensure(body.get("quoteCent", amount) == amount, "Der Kaufpreis hat sich geändert.")
            owned[target] = game["elapsed"]
            order[zone].append(target)
            state["purchases"] += price
            if "training" in game:
                game["training"]["stations"][target] = dict(used=0, busyMinutes=0)
        else:
            ensure(target in owned, "Diese Station ist bereits abgebaut.")
            training = game.get("training", {})
            st = training.get("stations", {}).get(target, {})
            ensure(not life.get("safetyHolds", {}).get(target)
                   and st.get("until", 0) <= game["elapsed"]
                   and not (target == "mat4" and any(c["kind"] == "coach" for c in life["cases"])),
                   "Eine gesperrte Station kann nicht verkauft werden.")
            ensure(not any(g["station"] == target or target in g["plan"][g["index"]:]
                           for g in training.get("guests", {}).values()),
                   "Die Station wird noch gebraucht. Bitte laufende Besuche beenden.")
            _, amount, operating = _values(game, state, target)
            ensure(body.get("quoteCent", amount) == amount, "Der Verkaufswert hat sich geändert.")
            state["operating"] += operating
            state["proceeds"] += amount
            archive = state["archive"].setdefault(target, dict(count=0, used=0, busyMinutes=0, waitMinutes=0))
            archive["count"] += 1
            for key in ("used", "busyMinutes", "waitMinutes"):
                archive[key] += st.get(key, 0)
            del owned[target]
            order[zone].remove(target)
            training.get("stations", {}).pop(target, None)

    state["revision"] += 1
    state["journal"].insert(0, dict(day=game["day"], minute=game["elapsed"],
                                    action=kind, target=target, amountCent=amount))
    del state["journal"][20:]
    game["build"] = state
    emit("build."+kind, dict(zone=zone, day=game["day"], station=target, amount=amount,
                             count=state["revision"]))
