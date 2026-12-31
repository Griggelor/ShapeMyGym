/* Nur mit der isolierten Testdatenbank von run.py --altfaelle ausführen. */
(async()=>{
  "use strict";
  if (location.protocol!=="http:"||location.hostname!=="127.0.0.1"||
      window.fitTestRunning || !window.ui || window.ui.token()) return;
  window.fitTestRunning=true;
  const {call,close,auth}=window.ui;
  const test=await call("browser.ready");
  if(!test.isolated||(await call("info")).mode!=="demo")return;
  const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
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
  const click=async selector=>(await wait(selector)).click();
  async function submit(sel,fields={}){
    const f=await wait(sel);
    for(const [k,v] of Object.entries(fields))f.elements[k].value=v;
    f.querySelector('[type=submit]').click();
  }
  async function step(label,fn){
    active=label;
    await fn();
    expect(!unexpected,unexpected);
    expect(document.documentElement.scrollWidth<=innerWidth+1,"Seite zu breit");
    results.push(label);
  }
  try{
    let id,prior;
    const owner='#alt-owner',finish='#alt-close',entry='[data-act=altfaelle]';
    const check=txt=>expect($('.alt322').textContent.includes(txt),txt+' fehlt');
    await step('Vertragsverwaltung öffnen',async()=>{
      await change('#login select','admin');
      await click('#login button[type=submit]');
      await click('nav [data-go=contracts]');await click(entry);
      await wait('[data-alt]');check('Offen · 16');
    });
    await step('Erste Seite ohne Namen',async()=>{
      expect(all('[data-alt]').length===15&&!$('.alt322').textContent.includes('Übungsmitglied'),'Falsche Liste');
      id=$('[data-alt]').dataset.alt;
    });
    await step('Zweite Seite',async()=>{
      await click('[data-next="1"]');await wait('[data-next="-1"]');
      expect(all('[data-alt]').length===1,'Letzte Seite');
    });
    await step('Zurück zum ersten Fall',async()=>{
      await click('[data-next="-1"]');await click('[data-alt="'+id+'"]');await wait(owner);
      check('Übungsmitglied 0');check('Erstbeleg');check('Abschlussdokument');
    });
    await step('Abschluss erst nach Zuteilung',async()=>{
      expect(!$(finish)&&all('#alt-owner option').length===2,'Abschluss zu früh');
    });
    await step('Fall übernehmen',async()=>{
      await submit(owner);await wait(finish);check('Zugewiesen');
    });
    await step('Wiedervorlage verschieben',async()=>{
      prior=$(finish);
      await submit(owner,{due:$('#alt-owner [name=due]').max});
      await wait(finish,prior);check('Wiedervorgelegt');
    });
    await step('Bestätigung erforderlich',async()=>{
      expect($(finish).elements.check.validity.valueMissing,'Bestätigung fehlt');
      await click('#alt-close [name=check]');
    });
    await step('Prüfung abschließen',async()=>{
      prior=$(owner);await submit(finish);await wait(owner,prior);
      expect(!$(finish),'Doppelter Abschluss');check('Erneut öffnen');
    });
    await step('Nur geprüfte Fälle',async()=>{
      await click('[data-back]');await click('[data-filter=done]');
      await wait('[data-filter=done][aria-pressed=true]');
      expect(all('[data-alt]').length===1,'Falsche Treffer');check('Offen · 15');
    });
    await step('Wieder öffnen und weitergeben',async()=>{
      await click('[data-alt]');prior=await wait(owner);await submit(owner,{owner:'leitung2'});
      await wait(owner,prior);check('Stand 4');check('Erneut geöffnet');
      expect(!$(finish),'Fremder Abschluss');
    });
    await step('Erledigtenliste nach Wiederöffnung leer',async()=>{
      await click('[data-back]');await wait('[data-filter=done]');
      check('Geprüft · 0');check('Keine Fälle');
    });
    await step('Standort wechseln',async()=>{
      close();prior=$(entry);await change('#location','Sued');await wait(entry,prior);
      await click(entry);await wait('[data-alt]');check('Offen · 1');
    });
    await step('Eigene Leitung in Sued',async()=>{
      await click('[data-alt]');await wait(owner);check('Übungsmitglied 16');
      expect(all('#alt-owner option').length===1,'Standortfremde Zuweisung');
    });
    await step('Neues Fenster nach Schließen unberührt',async()=>{
      await click('[data-back]');close();window.ui.dialog('Anderer Vorgang','<p id="unberuehrt">Bleibt</p>');
      await call('vertrag.legacyList');expect($('#unberuehrt')&&!$('.alt322'),'Verspätete Antwort');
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
