"use strict";
(() => {
  const view = id => document.getElementById(id);
  const key = location.hash.slice(1);
  history.replaceState(null, "", "/");
  let online = false, busy = false, pending = false;
  const messages = {
    opened: ["Einlass bestätigt", "Die Testtür hat geöffnet und wieder geschlossen."],
    denied: ["Kein Einlass", "Der Manager hat die Freigabe abgelehnt. Code, Standort und Berechtigung prüfen."],
    offline: ["Offline gesperrt", "Keine Freigabe. Nach der Verbindung einen neuen Code anfordern."],
    unclear: ["Ergebnis unklar", "Im Manager den Zutritt prüfen. Es gibt keinen automatischen zweiten Versuch."],
    blocked: ["Prüfung offen", "Das Team muss zuerst den letzten Türkontakt im Manager prüfen."],
    busy: ["Leser belegt", "Der laufende Versuch wird noch bearbeitet."],
    stuck: ["Tür blieb geschlossen", "Der Ferndienst erhält eine Meldung. Im Manager den Zutritt klären."],
    no_contact: ["Türkontakt fehlt", "Der Ferndienst erhält eine Meldung. Den Durchgang vor Ort prüfen."],
    open_alarm: ["Offenalarm", "Die simulierte Öffnung war zu lang. Türschluss im Manager bestätigen."],
    invalid: ["Code prüfen", "Den vollständigen QR-Inhalt mit SMG- und 26 weiteren Zeichen eingeben."],
    checking: ["Prüfung läuft", "Der Manager prüft den Einlass für diesen Standort."]
  };
  function answer(id, number) {
    const [title, detail] = messages[id] || messages.unclear;
    view("answer").dataset.tone = id === "opened" ? "ok" : id === "checking" ? "" : "alert";
    view("decision").textContent = title;
    view("detail").textContent = detail;
    view("number").textContent = number ? "Zutritt #" + number : "";
  }
  async function send(path, data) {
    const response = await fetch(path, {method: "POST", cache: "no-store",
      headers: {"X-Start": key, "Content-Type": "application/json"}, body: JSON.stringify(data)});
    if (!response.ok) throw Error();
    return response.json();
  }
  function controls() {
    view("submit").disabled = busy || !online || pending;
    view("submit").textContent = busy ? "Prüfe …" : !online ? "Eingang gesperrt" : pending ? "Türkontakt prüfen" : "Einlass testen";
    view("token").disabled = view("door").disabled = view("submit").disabled;
    if (!online || pending) view("token").value = "";
  }
  async function refresh() {
    try {
      const state = await send("/state",{});
      online = state.online;
      pending = Boolean(state.pending);
      view("site").textContent = state.site;
      view("link").textContent = online ? "Verbunden" : "Offline";
      view("seen").textContent = state.seen ? new Date(state.seen).toLocaleTimeString("de-DE",{timeZone:"Europe/Berlin"}) : "–";
      view("count").textContent = state.pending;
      view("total").textContent = state.openings;
      if (!busy && pending && !view("number").textContent) answer("blocked");
    } catch {
      online = false;
      view("link").textContent = "Getrennt";
      view("detail").textContent = "Ansicht über den Standortdienst erneut öffnen.";
      view("decision").textContent = "Verbindung fehlt";
    }
    view("link").className = online ? "ok" : "";
    controls();
  }
  view("scan").onsubmit = async event => {
    event.preventDefault();
    if (busy || !online || pending) return;
    const token = view("token").value;
    view("token").value = "";
    if (!/^SMG-[A-Z2-7]{26}$/.test(token)) return answer("invalid");
    busy = true;
    controls();
    answer("checking");
    try {
      const result = await send("/scan",{token,door:view("door").value,at:Date.now()});
      answer(result.result,result.event);
    } catch { answer("unclear"); }
    await refresh();
    busy = false;
    controls();
    view("token").focus();
  };
  refresh();
  setInterval(() => { if (!busy) refresh(); }, 2500);
})();
