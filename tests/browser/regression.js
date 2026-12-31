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

  async function until(predicate, what) {
    const end=performance.now()+8000;
    while(!predicate()&&performance.now()<end)await new Promise(r=>setTimeout(r,20));
    expect(!unexpected&&predicate(),unexpected||what);
  }

  async function lastPlace() {
    // Das Mitglied belegt den Platz zwischen Laden und Klick des zweiten Kontos.
    await enter("service");
    const starts=(await call("state")).courses[0].starts;
    await call("studio.course",{starts,title:"Letzter Platz",coach:"Team",kind:"Kurs",capacity:1});
    const course=(await call("state")).courses.find(c=>c.title==="Letzter Platz");
    await enter("gast");
    await click("nav [data-go=courses]");
    const selector='[data-act=book][data-id="'+course.id+'"]';
    const old=await waitFor(selector,"Platz buchen"),session=ui.token();
    const other=await call("login",{login:"mitglied"});
    auth(other.session,"Nord");
    try {
      await call("member.booking",{version:1,id:course.id,revision:0,intent:"book",request_id:"letzter-platz-347"});
      await call("logout");
    } finally {auth(session,"Nord")}
    old.click();
    const join=await waitFor(selector,"Auf die Warteliste",old);
    await waitFor("#fit-issue","aktualisieren");
    expect(join.closest("section").innerText.includes("0 auf der Warteliste"),"Ungewollter Warteplatz");
    join.click();
    await waitFor("#view","Warteplatz 1");
    await enter("service");
    await click("nav [data-go=courses]");
    const cancel='[data-act=unbook][data-id="'+course.id+'-1"]';
    await click(cancel);
    await until(()=>!$(cancel),"Keine Abmeldung am Empfang");
    const current=(await call("state")).courses.find(c=>c.id===course.id);
    expect(current.revision===3&&current.booked===1&&current.bookings[0].member_id!==1,"Nachrücken prüfen");
  }

  async function delayedReader() {
    await enter("admin");
    await click("nav [data-go=access]");
    for(const next of ["Sued","Nord","home","logout"]){
      if(next==="logout")await click("nav [data-go=access]");
      const manual=await waitFor("#acc-manual"),submit=manual.querySelector("button.primary");
      manual.elements.code.value="SMG-"+"A".repeat(26);
      let release,paused=false,scans=0;
      const barrier=new Promise(r=>release=r),original=window.fetch;
      window.fetch=async(url,options)=>{
        const op=url==="/api/v1"?JSON.parse(options.body).op:"";
        if(op==="access.scan")scans++;
        const reply=await original(url,options);
        if(op==="state"&&scans&&!paused){paused=true;await barrier}
        return reply
      };
      try{
        submit.click();
        await until(()=>paused,"Nachladen nach einer Lesung fehlt");
        if(next==="logout")await signOut();
        else if(next==="home")await ui.go("home");
        else{
          const location=$("#location");
          location.value=next;location.dispatchEvent(new Event("change"));
          await waitFor("#acc-manual","",manual);
          expect($("#location").value===next,"Standort nicht gewechselt");
        }
        const chosen=$("#acc-contract")?.value;
        release();
        await until(()=>!submit.disabled,"Leser kehrt nicht zurück");
        expect(!$("#modal[open]")&&scans===1&&$("#acc-contract")?.value===chosen,
               "Überholte Leserantwort bei "+next);
      }finally{release();window.fetch=original}
    }
  }

  async function cameraAbort() {
    await enter("service");
    await click("nav [data-go=access]");
    await waitFor("#acc-camera");
    const original=window.fetch,restore=[],proto=HTMLVideoElement.prototype;
    function replace(object,name,value) {
      const before=Object.getOwnPropertyDescriptor(object,name);
      Object.defineProperty(object,name,{value,configurable:true,writable:true});
      restore.push(()=>{if(before)Object.defineProperty(object,name,before);else delete object[name]})
    }
    let scans=0,stops=0,delay;
    try{
      window.fetch=(url,options)=>{
        if(url==="/api/v1"&&JSON.parse(options.body).op==="access.scan")scans++;
        return original(url,options)
      };
      replace(proto,"play",async()=>{});
      replace(proto,"srcObject",null);
      replace(navigator,"mediaDevices",{getUserMedia:async()=>{
        await delay("start");return {getTracks:()=>[{stop:()=>stops++}]}
      }});
      replace(window,"BarcodeDetector",class {
        async detect(){await delay("detect");return [{rawValue:"SMG-"+"A".repeat(26)}]}
      });
      for(const stage of ["start","detect"]){
        let resume;
        delay=phase=>phase===stage?new Promise(r=>resume=r):Promise.resolve();
        const start=$("#acc-camera");
        start.click();
        await until(()=>!!resume,"Kamera nicht aufgerufen");
        close();
        ui.dialog("Folgeeingabe",'<input id="folgefeld" value="bleibt">');
        resume();
        await until(()=>!start.disabled,"Kamera kehrt nicht zurück");
        expect($("#modal[open] #folgefeld")?.value==="bleibt"&&scans===0,"Abgebrochene Aufnahme verarbeitet");
        close();
      }
      expect(stops===2,"Aufnahme nach Abbruch aktiv");
      delay=()=>Promise.resolve();
      await click("#acc-camera");
      await waitFor("#modal[open]","Einlassprüfung");
      expect(scans===1&&stops===3,"Neue Aufnahme nicht genau einmal beendet");
    }finally{
      window.fetch=original;
      while(restore.length)restore.pop()()
    }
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
    await click("nav [data-go=members]");
    const find=await waitFor("#find");
    for (const search of ["M-0001","m-0001","  M-0001  ","0001","M-0011"]){
      find.value=search;find.dispatchEvent(new Event("input"));
      const ids=[...document.querySelectorAll("#matches [data-member]")].map(b=>b.dataset.member);
      expect(ids.join(",")===(search==="M-0011"?"":"1"),"Mitgliedsnummer eindeutig suchen");
    }
    await lastPlace();
    completed.push(active);

    active = "Epassi am virtuellen Leser, Doppelscan abweisen";
    await enter("gast");
    const epassi = await issue("TEST-EP");
    await enter("service");
    await openReader(epassi);
    $("#acc-reader").value="Zweitleser";
    await click("#acc-manual button.primary");
    await waitFor("#modal[open]", "Erstbesuch bestätigt");
    expect(document.getElementById($("#modal").getAttribute("aria-labelledby"))===$("#modal h2"),
           "Einlassdialog ohne Titel");
    await waitFor("#modal","Standort Nord · Leser Zweitleser");
    await waitFor("#modal", "Türkontakt · geöffnet");
    await click("#acc-replay");
    await waitFor("#modal[open]", "Code bereits verwendet");
    await waitFor("#modal", "Türkontakt · kein Impuls");
    await waitFor("#modal","Standort Nord · Leser Zweitleser");
    await waitFor("#modal","Tarifzeit im Test 12:00 Uhr");
    await delayedReader();
    await cameraAbort();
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
