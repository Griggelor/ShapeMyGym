/* Ausschließlich im temporären Server von run.py ausführbar. */
(async () => {
  "use strict";
  if (location.protocol !== "http:" || location.hostname !== "127.0.0.1" ||
      window.fitTestRunning || !window.ui || window.ui.token()) return;
  window.fitTestRunning = true;
  const {call, auth, close} = window.ui;
  const test = await call("browser.ready");
  if (!test.isolated || (await call("info")).mode !== "demo") return;

  const $ = selector => document.querySelector(selector);
  const completed = [];
  let active = "Start", error = "", unexpected = "";
  window.addEventListener("error", e => { unexpected = e.message; });
  window.addEventListener("unhandledrejection", e => { unexpected = String(e.reason); });

  function expect(condition, message) {
    if (!condition) throw new Error(message);
  }
  async function waitFor(selector, content = "", previous = null) {
    const until = performance.now() + 6000;
    do {
      expect(!unexpected, unexpected);
      const toast = $("#toast.error:not([hidden])");
      if (toast) throw new Error(toast.innerText);
      const el = $(selector);
      if (el && el !== previous && !el.disabled && (!content || el.innerText.includes(content))) return el;
      await new Promise(resolve => setTimeout(resolve, 25));
    } while (performance.now() < until);
    throw new Error("Nicht gefunden: " + selector + " " + content);
  }
  const click = async selector => (await waitFor(selector)).click();
  async function signOut() {
    if (window.ui.token()) {
      close();
      await call("logout");
      auth("", "Nord");
      await window.fitLogin();
    }
  }
  async function enter(user) {
    // Der Test bleibt bei Rollenwechseln im selben Tab. Die Anmeldung benutzt das echte Formular.
    await signOut();
    const select = await waitFor("#login select");
    select.value = user;
    expect(select.value === user, "Testprofil fehlt: " + user);
    await click("#login button[type=submit]");
    await waitFor(".canvas");
    expect($(".bar-name strong").textContent === user, "Falsches Konto");
  }
  async function issue(proof) {
    if (proof) {
      (await waitFor("#acc-proof")).value = proof;
      await click("#acc-link");
      await click("#acc-checkin");
      await waitFor("#acc-network", "Gültig bis");
    }
    await click("#acc-issue");
    await waitFor("#acc-code svg path");
    const token = $("#acc-token").value;
    expect(/^SMG-[A-Z2-7]{26}$/.test(token), "QR-Inhalt hat nicht das erwartete Format");
    return token;
  }
  async function openReader(token) {
    await click("nav [data-go=access]");
    (await waitFor("#acc-clock")).value = "12:00";
    $("#acc-manual input").value = token;
  }

  try {
    active = "Kurs buchen und absagen, Serviceanfrage zuordnen";
    await enter("gast");
    await click("nav [data-go=courses]");
    await waitFor("#view", "0 von 8");
    await click("[data-act=book]");
    await waitFor("#view", "1 von 8");
    await click("[data-act=unbook]");
    await waitFor("#view", "0 von 8");
    await click("nav [data-go=portal]");
    await click("[data-act=task]");
    (await waitFor("#edit input[name=title]")).value = "Rückfrage zum Kursplatz";
    const oldPortal = $("#view");
    await click("#edit button[type=submit]");
    // Die neue Ansicht muss geladen sein, bevor die Mitgliedersitzung endet.
    await waitFor("#view", "", oldPortal);
    await enter("service");
    // Die Startseite enthält bereits eine Vorschau. Erst nach dem echten
    // Seitenwechsel die Aufgabe prüfen und anschließend das Konto wechseln.
    const oldHome = $("#view");
    await click("nav [data-go=tasks]");
    await waitFor("#view", "Aufgabenliste", oldHome);
    await waitFor("#view", "Rückfrage zum Kursplatz");
    expect(Array.from(document.querySelectorAll(".listItem")).some(e =>
      e.innerText.includes("Rückfrage zum Kursplatz") && e.innerText.includes("Robin Berger")),
    "Serviceanfrage fehlt beim richtigen Mitglied");
    completed.push(active);

    active = "Epassi am virtuellen Leser, Doppelscan abweisen";
    await enter("gast");
    const epassi = await issue("TEST-EP");
    await enter("service");
    await openReader(epassi);
    await click("#acc-manual button.primary");
    await waitFor("#modal[open]", "Erstbesuch bestätigt");
    await waitFor("#modal", "Türkontakt · geöffnet");
    await click("#acc-replay");
    await waitFor("#modal[open]", "Code bereits verwendet");
    await waitFor("#modal", "Türkontakt · kein Impuls");
    completed.push(active);

    active = "Wellpass über Kapri-Testmeldung, fehlenden Türkontakt klären";
    await enter("wellpass");
    const wellpass = await issue("123456789");
    await enter("service");
    await openReader(wellpass);
    $("#acc-scenario").value = "no_contact";
    await click("#acc-kapri");
    await click("#acc-kapri-send");
    await waitFor("#modal[open]", "Türkontakt fehlt");
    await click("#modal [data-close]");
    await click("[data-acc-case]");
    await click("#acc-failed");
    await waitFor("#toast", "Vorgang geklärt");
    expect(!$("[data-acc-case]"), "Einlassfall weiterhin offen");
    await click("nav [data-go=partners]");
    await waitFor("#view", "1 Freigabe · 0 Öffnungen");
    expect(!$("#acc-import") && !$("#view").innerText.includes("€"), "Finanzfunktionen für Service sichtbar");
    completed.push(active);

    active = "Selbstregistrierung, Jahresvertrag, 64,80 € Testzahlung und QR-Einlass";
    await signOut();
    await click("#enrol");
    const password = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    const fields = {site:"Nord", login:"registertest", password, again:password,
      name:"Franka Test", email:"franka@example.invalid", birth:"1990-12-01"};
    for (const [key, value] of Object.entries(fields)) {
      (await waitFor("#edit [name=" + key + "]")).value = value;
    }
    await click("#edit [name=consent]");
    await click("#edit [type=submit]");
    await click('[data-act=pick][data-id="1"]');
    await waitFor("#calc", "64,80");
    await click("#edit [name=confirm]");
    await click("#edit [type=submit]");
    await waitFor("#modal[open]", "Vertrag angelegt");
    await click("#modal [data-go=portal]");
    await waitFor("#acc-network", "Erstzahlung offen");
    await click("[data-fin=invoice]");
    const amount = await waitFor("#fin-pay [name=eur]");
    expect(amount.value === "64,80", "Erstbeitrag mit Startgebühr muss 64,80 € betragen");
    $("#fin-pay [name=method]").value = "card";
    await click("#fin-pay [value=pay]");
    await waitFor("#view", "Bezahlt");
    expect(!$("#acc-network").innerText.includes("Erstzahlung offen"), "Zahlungsstatus im Zutritt veraltet");
    await issue();
    await click("#acc-active");
    await waitFor("#modal[open]", "Vertrag aktiv");
    await waitFor("#modal", "Türkontakt · geöffnet");
    completed.push(active);

    active = "CSV-Fehler, Feldhinweis und datensparsamer Supportbericht";
    await enter("admin");
    await click("nav [data-go=settings]");
    await click("[data-act=import]");
    const file = await waitFor("#csvfile");
    const testMarker = "PRIVAT_TESTWERT";
    const files = new DataTransfer();
    files.items.add(new File(["Name;E-Mail;Geburtstag;Vertreter\nTest;"+testMarker+";;\n"],"test.csv",{type:"text/csv"}));
    file.files = files.files;
    await click("#edit [type=submit]");
    const errorBox = await waitFor("#fit-issue","Zeile 2");
    expect(file.getAttribute("aria-invalid")==="true","CSV-Feld nicht markiert");
    expect(!errorBox.textContent.includes(testMarker),"Eingabewert in der Meldung");
    const ref = errorBox.textContent.match(/SMG-[A-F0-9]{12}/)?.[0];
    expect(ref,"Support-ID fehlt");
    close();
    await click("[data-act=diagnostics]");
    const search = await waitFor("#diag-form [name=ref]");
    search.value = ref;
    await click("#diag-form [type=submit]");
    await waitFor("#diag-log","ROLLBACK");
    expect($("#diag-log").innerText.includes("MEMBER_EMAIL"),"Ursache fehlt");
    let blob;
    const intercept = e => {const a=e.target.closest("a[download]");if(a){e.preventDefault();blob=a.href.startsWith("blob:")&&a.download.endsWith(".json")}};
    document.addEventListener("click",intercept,true);
    try {
      await click("#diag-export");
      await waitFor("#toast","Download");
      expect(blob,"Download fehlt");
    }finally{document.removeEventListener("click",intercept,true)}
    const report = await call("diagnostics",{ref,export:true});
    expect(!JSON.stringify(report).includes(testMarker)&&report.events.length>=3&&report.events.every(e=>e.ref===ref),"Fremde Daten im Bericht");
    completed.push(active);
  } catch (e) {
    error = active + " – " + e.message;
  }
  close();
  const result = document.createElement("section");
  result.className = "card stack";
  const title = document.createElement("h1");
  title.textContent = completed.length + "/" + test.count + " Browserprüfungen erfolgreich";
  result.append(title);
  for (const line of [...completed.map(t => "OK · " + t), ...(error ? ["Fehler · " + error] : [])]) {
    const p = document.createElement("p");
    p.textContent = line;
    result.append(p);
  }
  $("#root").innerHTML = "";
  $("#root").append(result);
  await call("browser.result", {passed:completed.length, error});
})();
