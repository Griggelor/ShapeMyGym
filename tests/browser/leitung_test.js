/* Nur mit der isolierten Testdatenbank von run.py --leitung ausführen. */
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
    await step("Leitung sieht beide Standorte",async()=>{
      await change("#login select","admin");
      expect($(".brand-caption")?.textContent==="Studioverwaltung","Anmeldung mit Standortzusatz");
      await click("#login button[type=submit]");
      await click("nav [data-go=leitung]");
      await wait("[data-create]");
      expect(all(".l-site").length===2,"Standorte fehlen");
      const labels=["Studio Nord","Studio Süd"];
      for(const [index,id] of ["Nord","Sued"].entries()){
        const name=labels[index];
        expect($("#location option[value="+id+"]")?.textContent===name,"Standortauswahl "+id);
        expect($("#l-loc option[value="+id+"]")?.textContent===name,"Standortfilter "+id);
        const tile=$(".l-site [data-loc="+id+"]")?.closest(".l-site");
        expect(tile?.querySelector("h2")?.textContent===name,"Überschrift "+id);
      }
    });
    let target,prev;
    await step("Auswahl auf örtliches Team begrenzen",async()=>{
      await click("[data-create]");
      await change("#l-form [name=location]","Sued");
      const users=all("#l-form [name=owner] option").map(x=>x.value);
      expect(users.includes("team2")&&!users.includes("service"),"Fremde Teams");
    });
    await step("Aufgabe sicher anzeigen",async()=>{
      prev=$("[data-create]");
      await submit("#l-form",{title:"Rückruf <Test> & Kurs",owner:"team2"});
      await wait("[data-create]",prev);
      target=all(".l-task").find(x=>x.innerText.includes("Rückruf <Test>")).querySelector("[data-handle]").dataset.handle;
      expect(target&&!$(".l-task test"),"Titel falsch");
    });
    await step("Erledigen",async()=>{
      prev=$("[data-create]");
      await click('[data-handle="'+target+'"]');
      await submit("#l-form",{status:"Erledigt"});
      await wait("[data-create]",prev);
      expect(!$('[data-handle="'+target+'"]'),"Noch offen");
    });
    await step("Wieder öffnen",async()=>{
      await change("#l-filter","closed");
      await click('[data-handle="'+target+'"]');
      prev=$("[data-create]");
      await submit("#l-form",{status:"Offen"});
      await wait("[data-create]",prev);
      expect(!$('[data-handle="'+target+'"]'),"Noch erledigt");
    });
    await step("Gemeinsame Aufgabenliste",async()=>{
      await click("[data-area=tasks][data-loc=Sued]");
      await wait('[data-task="'+target+'"]');
      expect(ui.site()==="Sued","Falsches Studio");
    });
    await step("Mitgliederliste Nord",async()=>{
      await click("nav [data-go=leitung]");
      await click("[data-area=members][data-loc=Nord]");
      await click('#matches [data-member="1"]');
      await click('#modal [data-act="member"]');
      expect(ui.site()==="Nord","Falsche Mitgliederliste");
    });
    await step("Korrekturvorschau",async()=>{
      await submit("#v319",{name:"Mia Kontrollfall"});
      await wait("#v319 [name=confirm]");
      expect(!(await call("state")).members.some(m=>m.name==="Mia Kontrollfall"),"Vorschau hat geschrieben");
    });
    await step("Änderung explizit bestätigen",async()=>{
      prev=$("#matches");
      await click("#v319 [name=confirm]");
      await submit("#v319");
      await wait("#matches",prev);
      expect($("#matches").innerText.includes("Mia Kontrollfall"),"Korrektur fehlt");
    });
    await step("Offene Rechnung prüfen",async()=>{
      await click("nav [data-go=finance]");
      await click('[data-fin=invoice][data-key="5"]');
      await wait("[data-f319=manual]");
    });
    await step("Manueller Teileingang",async()=>{
      await click("[data-f319=manual]");
      await click("#f319-action [name=confirmed]");
      prev=$("[data-fin=invoice]");
      await submit("#f319-action",{eur:"3,51",reference:"KASSE-000001"});
      await wait("[data-fin=invoice]",prev);
      expect((await call("state")).finance.invoices.find(i=>i.id===5).open===639,"Restsaldo falsch");
    });
    await step("Monatsvergleich öffnen",async()=>{
      await click('[data-fin=tab][data-key="Monatsprüfung"]');
      await wait("#f319-compare");
    });
    await step("Katalog mit vier Feldern",async()=>{
      await click('nav [data-go=settings]');
      await click('#facility-catalog summary');
      await wait('.catalog-fields b');
      expect(all('.catalog-fields b').length===4,"Standortwerte fehlen");
      const usage=await wait('.catalog-space');
      expect(usage.dataset.usage===window.ui.site()&&usage.textContent.includes('Hinweisfotos')&&
       all('.catalog-space b').length===6,'Standortbelegung fehlt');
      expect($('#facility-editor [name=days]').max==='30'&&$('#facility-editor [name=window]').min==='1',
       'Servergrenzen fehlen');
    });
    let old;
    await step("Profil ändern und frühere Fassung prüfen",async()=>{
      const f=$('#facility-editor');
      old=f.elements.days.value;
      await submit('#facility-editor',{days:"17"});
      await wait('#facility-editor',f);
      await click('#facility-catalog summary');
      await click('[data-restore="0"]');
      expect($('#facility-editor').elements.days.value===old&&$('#facility-diff').textContent.includes('17'),"Entwurf fehlt");
      expect((await call("studio.profileRead")).profile.days===17,"Unbestätigte Änderung");
    });
    await step("Rückkehr als neue Version",async()=>{
      const f=$('#facility-editor'),v=(await call("studio.profileRead")).revision;
      await submit('#facility-editor');
      await wait('#facility-editor',f);
      const current=await call("studio.profileRead");
      expect(current.revision===v+1&&String(current.profile.days)===old,"Version fehlt");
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
