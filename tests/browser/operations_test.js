/* Nur mit der isolierten Testdatenbank von run.py --operations ausführen. */
(async()=>{
  "use strict";
  if (location.protocol!=="http:"||location.hostname!=="127.0.0.1"||
      window.fitTestRunning || !window.ui || window.ui.token()) return;
  window.fitTestRunning=true;
  const {call,close,auth}=window.ui;
  const test=await call("browser.ready");
  if(!test.isolated||(await call("info")).mode!=="demo")return;
  const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
  const ready='#op-root[aria-busy="false"]';
  const results=[];
  let active="Anmeldung",error="",unexpected="";
  window.addEventListener("error",ev=>{unexpected=ev.message});
  window.addEventListener("unhandledrejection",ev=>{unexpected=String(ev.reason)});
  function expect(condition,reason){if(!condition)throw Error(reason)}
  async function wait(s,previous=null){
    const end=performance.now()+7000;
    do{
      const problem=unexpected||$("#fit-issue p")?.textContent;
      expect(!problem,problem);
      const el=$(s);
      if(el&&!el.disabled&&el!==previous)return el;
      await new Promise(resolve=>setTimeout(resolve,25));
    }while(performance.now()<end);
    throw Error("Feld fehlt: "+s);
  }
  async function change(s,value){
    const e=await wait(s);
    e.value=value;e.dispatchEvent(new Event('change',{bubbles:true}));
    expect(e.value===String(value),"Ungültige Auswahl bei "+s);
  }
  async function enter(user){
    if(window.ui.token()){
      close();await call("logout");auth("","Nord");await window.fitLogin();
    }
    await change("#login select",user);
    (await wait("#login button[type=submit]")).click();
    (await wait("nav [data-go=operations]")).click();
    await wait(ready);
  }
  function checkWidth(){
    expect(document.documentElement.scrollWidth<=innerWidth+1,"Seite zu breit");
  }
  async function click(name,extra=""){
    const b=await wait(ready+' [data-ops="'+name+'"]'+extra);
    b.click();
  }
  async function tab(name){
    await click("tab",'[data-tab="'+name+'"]');
    await wait(ready+'[data-tab="'+name+'"]');
    checkWidth();
  }
  async function save(values){
    const root=$(ready);
    const form=await wait("#op-edit");
    for(const [key,val] of Object.entries(values)){
      const field=form.elements[key];
      expect(field,"Feld fehlt: "+key);
      if(typeof val==="boolean")field.checked=val;
      else field.value=val;
      field.dispatchEvent(new Event("change",{bubbles:true}));
    }
    expect(form.checkValidity(),"Ungültige Eingabe bei "+form.querySelector(":invalid")?.name);
    form.querySelector("button[type=submit]").click();
    await wait(ready,root);
    checkWidth();
  }
  async function check(name,run){active=name;await run();results.push(name)}
  try{
    await enter("admin");
    const {today,members}=await call("state");
    const person=members.find(x=>x.email);
    const message={sender:person.email,subject:"Laufband defekt",body:"Bitte prüfen <img src='defekt'>."};
    let task;
    await check("Monatskalender und nächste sieben Tage",async()=>{
      checkWidth();
      expect(all(".op-day").length>=28,"Kein Monatsraster");
      await click("range","[data-id=week]");await wait(ready);
      expect($(".op-timeline h2").textContent.includes("7 Tage"),"Wochenansicht fehlt");
    });
    await check("Monatswechsel und Tagesauswahl",async()=>{
      await click("nextMonth");await wait(ready);
      expect(!$(".op-day.today"),"Falscher Monat");
      await click("thisMonth");await wait(ready);
      await click("day",'[data-id="'+today+'"]');
      expect($(".op-day.today.picked"),"Heutiger Tag nicht markiert");
    });
    await check("Eingang als Klartext",async()=>{
      await tab("mail");await click("newMail");await save(message);
      expect($(".op-mail").textContent===message.body&&!$(".op-mail img"),"Nachricht enthält aktive Elemente");
    });
    await check("Identische EML-Datei nur einmal",async()=>{
      await click("importMail");
      const file=new DataTransfer();
      const source="From: "+message.sender+"\r\nSubject: "+message.subject+"\r\n\r\n"+message.body;
      file.items.add(new File([source],"eingang.eml",{type:"message/rfc822"}));
      (await wait("#op-edit [name=source]")).files=file.files;
      await save({});
      expect((await call("ops.view")).mailTotal===1,"Doppelter Eingang");
    });
    await check("Explizite Mitgliedszuordnung mit Aufgabe",async()=>{
      await call('ops.signal',{code:'ZW',name:'Zugturm West',status:'broken',request_id:'ops-device-310'});
      await click("triage");
      const f=await wait("#op-edit");
      expect(!f.elements.member_id.value,"Mitglied vorausgewählt");
      await change("#op-edit [name=member_id]",person.id);
      expect(f.elements.confirm.required&&!f.elements.confirm.validity.valid,"Prüfung der Identität fehlt");
      await save({confirm:true,note:"Technik informieren",category:"device"});
      const mail=(await call("ops.view")).mail[0];
      task=mail.task_id;
      expect(mail.member_id===person.id&&mail.state==="assigned"&&
        (await call("state")).tasks.some(t=>t.id===task&&t.status==="Offen"),"Aufgabe fehlt");
      await click("draft");
      (await wait("#op-edit [data-insert]")).click();
      expect($("#reply-body").value.includes("Nachricht"),"Textbaustein fehlt");
      await save({});
      await click("draft");
      await save({body:"Interner Test <img src='defekt'>."});
      expect($(".reply-text").textContent.includes("<img")&&!$(".reply-text img"),"Aktiver Antworttext");
      await click("reviewDraft");
      expect(!(await wait("#op-edit [name=reviewed]")).validity.valid,"Prüfung ohne Bestätigung");
      await save({reviewed:true});
      expect((await call("ops.view")).mail[0].draft.reviewed,"Interne Prüfung fehlt");
      await click("versions");
      await wait("#reply-history .reply-version");
      expect(all(".reply-version").length===3&&!$("#reply-history img"),"Verlauf fehlerhaft");
      close();
      await click("tasks");
      await wait('.op-selected[data-task="'+task+'"]');
      (await wait("nav [data-go=operations]")).click();
      await wait(ready+'[data-tab=mail]');
    });
    await check("Nachricht und Aufgabe abschließen",async()=>{
      await click("serviceLink");await save({code:"ZW",note:"Im Studio geprüft",confirm:true});
      expect($(".svc-card")&&$("[data-ops=reviewDraft]"),"Werkstattstand setzt Prüfung nicht zurück");
      await click("repair","[data-step=assign]");await save({contractor:"Team West",note:"Prüfen"});
      expect($(".svc-card").textContent.includes("In Reparatur")&&$(".svc-card").textContent.includes("Team West"),"Auftrag fehlt");
      await click("repair","[data-step=report]");await save({proof:"ZW-86",note:"Repariert"});
      expect($(".svc-card").textContent.includes("Abnahme offen"),"Abnahme fehlt");
      await click("repair","[data-step=accept]");await save({inspected:true,note:"Geprüft"});
      expect($(".svc-card").textContent.includes("Abgenommen"),"Freigabe fehlt");
      await click("reviewDraft");await save({reviewed:true});
      await click("closeMail");await save({note:"Rücksprache erfolgt"});
      expect((await call("state")).tasks.some(t=>t.id===task&&t.status!=="Offen")&&
        $(".op-read").textContent.includes("Rücksprache erfolgt"),"Abschluss fehlt");
      expect(!$("[data-ops=draft]")&&$("[data-ops=versions]"),"Abgeschlossener Entwurf nicht schreibgeschützt");
    });
    await check("Defekt sperrt Gerät",async()=>{
      await tab("devices");await click("newDevice");
      await save({code:"RUN1",name:"Laufband Nord",status:"broken",note:"Nothalt prüfen"});
      expect($(".op-machine").textContent.includes("Defekt")&&$("[data-ops=release]"),"Sperre fehlt");
      await click("asset");
      await save({serial:"NR-3700",responsible:"Betrieb",contractor:"Nord Service",note:"Gerät am Eingang"});
      expect($(".asset-panel").textContent.includes("NR-3700"),"Geräteakte fehlt");
      await click("repair","[data-step=assign]");
      expect((await wait("#op-edit [name=contractor]")).value==="Nord Service","Dienstleister fehlt");
      await save({note:"Gehäuse prüfen und Schalter austauschen"});
      expect($(".rep-box")&&!$("[data-ops=release]"),"Abnahme kann umgangen werden");
      await tab("calendar");
      await click("appointment","[data-kind=repair]");
      await wait(ready+'[data-tab=devices]');
      await click("repair","[data-step=report]");
      await save({proof:"NS-12",note:"Schalter <img src='defekt'> ersetzt"});
      expect(!$(".rep-box img")&&$(".rep-box").textContent.includes("<img"),"Aktiver Inhalt im Auftrag");
      await click("repair","[data-step=rework]");
      await save({note:"Kontakt erneut prüfen"});
      expect($(".rep-box.redo")&&!$("[data-step=accept]"),"Nacharbeit ohne weitere Rückmeldung");
    });
    await check("Positive Meldung erfordert Freigabe",async()=>{
      await click("signal");await save({status:"ok"});
      expect($(".op-machine").textContent.includes("Nacharbeit offen"),"Sperre automatisch aufgehoben");
      await click("repair","[data-step=report]");
      await save({proof:"NS-13",note:"Kontakt korrigiert"});
      await click("repair","[data-step=accept]");
      expect(!(await wait("#op-edit [name=inspected]")).validity.valid,"Abnahme ohne Bestätigung");
      await save({inspected:true,note:"Nothalt geprüft"});
      expect((await call("ops.view")).kpi.blocked===0&&!$("[data-ops=release]"),"Freigabe fehlt");
      await click("dossier");
      await wait("#asset-entries .asset-entry");
      expect($("#asset-entries").textContent.includes("NS-12")&&$("#asset-entries").textContent.includes("NS-13")&&
        !$("#asset-entries img"),"Reparaturhistorie fehlt");
      close();
      await click("signal");await save({status:"dirty"});
      await click("release");await save({inspected:true,note:"Gerät gereinigt"});
    });
    await check("Wiederkehrende Prüfung, Folgetermin und Stornierung",async()=>{
      await click("plan");
      await save({title:"Funktionsprüfung",kind:"inspection",months:1,due:today,leadDays:7});
      await tab("calendar");
      await click("attention");
      await click("appointment","[data-kind=inspection]");
      (await wait("#op-assign")).click();
      await save({responsible:"Technikteam",leadDays:10});
      await tab("devices");
      await click("planDetail");
      await change("#op-edit [name=result]","failed");
      expect(!$("#asset-warning").hidden,"Hinweis auf Sperre fehlt");
      await save({confirm:true,note:"Kontrolle abgeschlossen",result:"passed",performedBy:"Werkstatt",cost:"129,05"});
      const d=await call("ops.view");
      expect(d.history.length===1&&d.plans[0].due>today&&d.plans[0].code==="RUN1","Folgetermin fehlt");
      expect(d.history[0].costCent===12905&&d.history[0].serial==="NR-3700"&&
        d.plans[0].responsible==="Technikteam"&&d.plans[0].leadDays===10,"Prüfbericht fehlerhaft");
      await click("dossier");
      expect((await wait("#asset-entries .asset-report")).textContent.includes("129,05"),"Kosten im Verlauf fehlen");
      expect(!$("#asset-entries img"),"Aktiver Inhalt im Verlauf");
      close();
      await tab("calendar");await click("nextMonth");await wait(ready);
      await click("appointment","[data-kind=inspection]");
      (await wait("#op-stop")).click();
      await save({note:"Gerät wird ersetzt"});
      const after=await call("ops.view");
      expect(!after.plans.length&&after.stopped.length===1&&after.kpi.completed===1,"Stornierung fehlerhaft");
      await click("appointment","[data-kind=stopped]");
      expect($("#modal").textContent.includes("Gerät wird ersetzt"),"Grund der Stornierung fehlt");
      close();
    });
    await check("Kennzahlen und stündliche Zutritte",async()=>{
      await tab("metrics");await click("hour",'[data-id="8"]');
      expect(all(".op-bar").length===24&&$("#op-hour").textContent.includes("08 Uhr"),"Stunden fehlen");
      expect($(".op-occupancy h2")?.textContent==="Studioauslastung","Abschnitt zur Auslastung fehlt");
      if($(".op-load")){
        await click("loadHour",'[data-id="8"]');
        expect(all(".op-load").length===24&&$("#op-load-time").textContent.includes("08–09 Uhr"),"Messprofil fehlt");
      }else expect($(".op-occupancy .op-blank"),"Hinweis bei fehlenden Messungen fehlt");
    });
    await check("Standortwechsel trennt Betriebsdaten",async()=>{
      await tab("devices");
      const root=$(ready);
      await change("#location","Sued");await wait(ready,root);
      await tab("devices");
      expect(!$(".op-machine")&&!(await call("ops.view")).mailTotal,"Fremde Betriebsdaten sichtbar");
    });
    await check("Berechtigungen von Service und Technik",async()=>{
      await enter("service");
      expect($('[data-ops=tab][data-tab=mail]'),"Posteingang fehlt");
      await tab("devices");
      expect(!$("[data-ops=plan]")&&!$("[data-ops=asset]")&&!$("[data-ops=dossier]")&&$("[data-ops=signal]"),"Falsche Berechtigungen");
      await enter("technik");
      expect(!$('[data-ops=tab][data-tab=mail]'),"Technik mit Posteingang");
      await tab("devices");
      expect($("[data-ops=plan]")&&$("[data-ops=signal]"),"Technik ohne Geräteverwaltung");
    });
  }catch(e){error=active+" – "+e.message}
  close();
  const result=document.createElement("section");
  result.className="card stack";
  for(const entry of [results.length+"/"+test.count+" Browserprüfungen erfolgreich",
    ...results.map(n=>"OK · "+n),...(error?["Fehler · "+error]:[])]){
    const p=document.createElement("p");p.textContent=entry;result.append(p);
  }
  $("#root").innerHTML="";$("#root").append(result);
  await call("browser.result",{passed:results.length,error});
})();
