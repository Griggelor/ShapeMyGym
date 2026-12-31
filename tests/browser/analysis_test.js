/* Nur mit der isolierten Testdatenbank von run.py --analysis ausführen. */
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
  async function check(name,run){active=name;await run();checkWidth();results.push(name)}
  const press=async name=>(await wait('[data-analysis="'+name+'"]')).click();
  async function move(btn){
    const old=$("#ma-root");
    await click(btn);
    await wait(ready+' #ma-root',old);
  }
  async function archived(rev){
    const box=await wait('#ma-report[data-ready=true][data-revision="'+rev+'"]');
    expect($("#modal").scrollWidth<=$("#modal").clientWidth+1,"Monatsbericht zu breit");
    const bounds=$("#modal").getBoundingClientRect();
    expect(bounds.top>=-1&&bounds.bottom<=innerHeight+1,"Monatsbericht außerhalb der Ansicht");
    return box
  }
  async function capture(rev,note){
    const f=await wait("#ma-file-report");
    f.elements.note.value=note;
    const submit=f.querySelector("[type=submit]");
    expect(!f.checkValidity(),"Lücke ohne Bestätigung");
    f.elements.ack.checked=true;
    submit.click();return archived(rev);
  }
  async function save(){
    const old=$("#ma-root");
    (await wait("#ma-hours [type=submit]")).click();
    await wait(ready+' #ma-root',old)
  }
  try{
    await enter("admin");
    await check("Monatsanalyse ohne Messwerte",async()=>{
      await tab("analysis");
      expect(all(".ma-dot.gap[data-point]").length===168,"Messlücken fehlen");
      expect($("#ma-root").textContent.includes("Zahlungsjournal"),"Zahlungen fehlen");
      await press("report");await archived(0);
      expect($("#ma-report").textContent.includes("November 2026"),"Falscher Abschlussmonat");
      await capture(1,"Erster Stand <b>mit Testtext</b>");
      expect(!$("#ma-file-report"),"Doppelte Ablage zugelassen");
      expect(!$(".ma-report-meta b b"),"Vermerk als HTML ausgegeben");
      expect($('[data-analysis="archive-json"]')&&$('[data-analysis="print"]'),"Berichtsausgabe fehlt");
      close();
    });
    await check("Daten eingespielt und Zeitraster aktualisiert",async()=>{
      await call("ops.signal",{request_id:"steuerung-38-defekt",code:"bike",name:"Ergometer",status:"broken"});
      const bike=(await call("ops.view")).devices.find(x=>x.code==="bike");
      await call("ops.repair",{request_id:"steuerung-38-auftrag",step:"assign",code:"bike",task_id:bike.task_id,
        deviceRevision:bike.revision,assetRevision:0,due:"2026-12-27",contractor:"Technikteam",note:"Sensor prüfen"});
      await call("ops.occupancy",{request_id:"steuerung-37-zaehler",samples:[
        {start:"2026-12-01T04:30Z",minutes:60,people:5,capacity:10},
        {start:"2026-12-01T05:30Z",minutes:15,people:12,capacity:10}]});
      await move("thisMonth");
      expect($(".ma-main strong").textContent==="64 %","Falsche Gewichtung");
      expect($("#ma-root").textContent.includes("Reparaturaufträge"),"Reparaturen fehlen");
    });
    await check("Wochentag und Stunde auswählbar",async()=>{
      $('[data-point="1-6"]').click();
      expect($("#ma-info").textContent.includes("45 von 240 min"),"Messdauer");
      expect($("#ma-info").textContent.includes("73,3 %"),"Kapazitätsquote");
    });
    await check("Öffnungsplan ändern",async()=>{
      await press("hours");
      (await wait('[data-preset="daily"]')).click();
      await save();
      expect($(".ma-main strong").textContent==="73,3 %","Zeitplan ohne Wirkung");
    });
    await check("Geschlossenen Feiertag eintragen",async()=>{
      await press("hours");
      (await wait("[data-add-day]")).click();
      await change("#ma-special [type=date]","2026-12-01");
      await save();
      expect($(".ma-main strong").textContent==="–","Schließtag als Öffnungszeit gewertet");
    });
    await check("Ausnahme entfernen und wieder messen",async()=>{
      await press("hours");
      (await wait("#ma-special button")).click();await save();
      expect($(".ma-main strong").textContent==="73,3 %","Ausnahme noch aktiv");
    });
    await check("Tageswerte bis zum Stichtag",async()=>{
      await press("days");
      await wait("#modal[open] .ma-block");
      expect(all("#modal .ma-data").length===28,"Falscher Zeitraum");close();
    });
    await check("Vormonat bleibt unverändert",async()=>{
      await move("previous");
      expect($("#ma-root").dataset.month==="2026-11","Falscher Monat");
      expect($("#ma-root").textContent.includes("24/7"),"Plan rückwirkend übertragen");
      await call("ops.occupancy",{request_id:"monat-38-zaehler",samples:[
        {start:"2026-11-02T10:00Z",minutes:60,people:3,capacity:10}]});
      await press("report");await archived(1);
      expect($(".ma-revised")&&$("#ma-report").textContent.includes("30 %"),"Abweichung fehlt");
      const original=window.print,create=URL.createObjectURL,clickDownload=HTMLAnchorElement.prototype.click;
      let printed="",blob=null;
      try{
        window.print=()=>{printed=$("#ma-paper").textContent};
        URL.createObjectURL=item=>{blob=item;return create.call(URL,item)};
        HTMLAnchorElement.prototype.click=()=>{};
        await press("print");await press("archive-json");
      }finally{window.print=original;URL.createObjectURL=create;HTMLAnchorElement.prototype.click=clickDownload}
      expect(printed.includes("Version 1")&&!printed.includes("30 %")&&!$("#ma-paper"),"Falscher Druckstand");
      const file=JSON.parse(await blob.text());
      expect(file.revision===1&&file.data.meter.rate===null&&!file.current,"Livewerte im Export");
      await capture(2,"Zähler nachgereicht");
      await press("older");await archived(1);
      expect(!$("#ma-file-report")&&$(".ma-revised"),"Historische Auswahl");
      await press("newer");await archived(2);
      expect(!$(".ma-revised"),"Vergleich der letzten Ablage");
      close();
    });
    await check("Vorschau erbt Öffnungszeiten",async()=>{
      await move("nextMonth");
      expect($("#ma-root").dataset.month==="2027-01","Jahresgrenze");
      expect(!$('[data-analysis="report"]'),"Bericht für künftigen Monat");
      await press("hours");
      expect((await wait("#ma-hours [name=w0]")).value==="06:00-22:00","Wochenplan fehlt");close();
    });
    await check("Standortwechsel isoliert",async()=>{
      const root=$(ready);
      await change("#location","Sued");await wait(ready,root);
      await tab("analysis");expect($("#ma-root").textContent.includes("24/7"),"Fremder Plan");
      expect($(".ma-main strong").textContent==="–","Fremde Messung");
      await press("report");await archived(0);close();
    });
    await check("Service ohne Summen oder Bearbeitung",async()=>{
      await enter("service");await tab("analysis");await press("hours");
      expect(!$("#ma-hours button[type=submit]"),"Schreibzugriff");close();
      expect(!$('[data-analysis="report"]'),"Bericht für fremde Rolle");
      expect(!$("#ma-root").textContent.includes("Zahlungsjournal"),"Finanzen sichtbar");
      expect(!$("#ma-root").textContent.includes("Reparaturaufträge"),"Interne Vorgänge sichtbar");
    });
    await check("Technik hat Messdaten ohne Finanzdaten",async()=>{
      await enter("technik");await tab("analysis");
      expect($(".ma-main strong").textContent==="73,3 %","Messdaten fehlen");
      expect(!$('[data-analysis="report"]'),"Bericht für fremde Rolle");
      expect(!$("#ma-root").textContent.includes("Zahlungsjournal"),"Geschützte Daten sichtbar");
      expect($("#ma-root").textContent.includes("Reparaturaufträge"),"Technik ohne Reparaturen");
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
