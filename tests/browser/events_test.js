/* Nur der temporäre Server von tests/browser/run.py --events lädt dieses Skript. */
(async()=>{
 'use strict';
 const key=sessionStorage.getItem('sim-key');
 let token='',site='Nord',test='Teststart',error='',passed=0;
 const completed=[];
 async function post(op,data={}){
  const res=await fetch('/api',{method:'POST',headers:{'X-Start':key,'X-Session':token,'Content-Type':'application/json'},body:JSON.stringify({op,_site:site,...data})});
  const obj=await res.json();if(!res.ok)throw Error(obj.error||'Serverfehler');return obj;
 }
 const ready=await post('browser.ready');
 if(!ready.isolated||!(await post('info')).simulator)return;
 const q=sel=>document.querySelector(sel);
 const sleep=ms=>new Promise(r=>setTimeout(r,ms));
 async function until(fn){
  const end=performance.now()+12000;
  while(performance.now()<end){
   if(await fn())return;
   if(q('#notice.error:not([hidden]):not([data-exercise])'))throw Error(q('#notice').textContent);
   await sleep(45)
  }
  throw Error('Zeitlimit bei '+test);
 }
 function check(v,msg){if(!v)throw Error(msg)}
 const has=cmd=>q('[data-cmd="'+cmd+'"]');
 const click=async cmd=>{
  await until(()=>has(cmd)&&!q('#site').disabled);
  has(cmd).click();await sleep(25);
  await until(()=>!q('#site').disabled)
 };
 const change=async(sel,v)=>{
  const el=q(sel);check(el,'Feld fehlt '+sel);el.value=v;
  el.dispatchEvent(new Event('change',{bubbles:true}));await sleep(30);await until(()=>!q('#site').disabled);
 };
 const pick=async n=>{await click('choose');await click('pick:'+n)};
 const state=()=>post('sim.state');
 const done=()=>{completed.push(test);passed++};
 try{
  token=(await post('login',{login:'admin'})).session;
  await until(()=>has('events'));
  const conf=async()=>(await state()).events36,view=()=>post('ops.view');
  const save=async()=>{await click('ev:apply');await click('ev:save');await until(()=>q('#evChanged')?.textContent==='Aktive Einstellungen')};
  test='Ereignismenü mit auswählbarem Katalog';
  await click('events');await until(()=>q('#evTrigger'));
  check(q('#evTrigger').options.length>30&&has('manager:kalender'),'Menü unvollständig');done();
  test='Gezielter Test ohne zufällige Ankünfte';
  await click('ev:preset:test');await click('ev:none');
  await change('[data-ev="seed"]','42');await save();
  const c=(await conf()).settings;
  check(!c.automatic&&c.seed===42&&c.mode==='test'&&!c.scenes.length&&!c.visits,'Falsches Profil');done();
  test='Geplantes Anliegen zurücknehmen';
  await change('#evTrigger','mail:cancel');await click('ev:delay:5');await click('ev:launch');
  const job=(await conf()).queue[0];check(job.due===5,'Falsche Zeit');
  await click('ev:cancel:'+job.seq);check(!(await conf()).queue.length,'Auftrag verblieben');done();
  test='Kündigung zur Prüfung im Manager';
  await click('ev:delay:0');await click('ev:launch');
  check((await view()).mailTotal===1&&(await conf()).receipts[0].status==='received','Kein Eingang');done();
  test='Einzelfall unabhängig vom Automatikfilter';
  await change('#evTrigger','scene:machine');await click('ev:delay:5');await click('ev:launch');
  await post('sim.play',{cmd:'advance',minutes:5,request_id:'browser-advance-events-1'});await click('ev:refresh');
  check((await conf()).receipts.some(r=>r.kind==='machine'&&r.status==='opened'),'Szene fehlt');done();
  test='Post und Zustände aktivieren';
  await click('ev:preset:inbox');await change('[data-ev="perDay"]','2');await save();
  check((await view()).devices.length===9&&(await conf()).settings.perDay===2,'Geräte fehlen');done();
  test='Karte und Einkauf mit bestätigtem Preis';
  await click('game');await click('gym:list:stations');await click('gym:build');await click('gym:buy:run3');
  const confirm=q('[data-cmd^="gym:confirm:buy:run3:"]');
  check(confirm,'Kaufbestätigung fehlt');await click(confirm.dataset.cmd);
  await until(async()=>(await view()).devices.length===10);
  check((await state()).training.stations.length===10,'Zusatzgerät fehlt');done();
  const run=async()=>(await view()).devices.find(x=>x.code==='run3');
  test='Gerät auf der Karte sperren';
  await click('gym:station:run3');await click('gym:do:break');
  await until(async()=>(await run()).status==='broken');done();
  test='Reparatur und betriebliche Sperre getrennt';
  await click('gym:do:repair');await until(async()=>(await run()).reported==='ok');
  check((await run()).status==='broken','Selbstfreigabe');done();
  test='Dokumentierte Freigabe und Rückkanal';
  await post('ops.release',{code:'run3',note:'Funktionsprobe erfolgreich',revision:(await run()).revision,request_id:'browser-ops-release-1'});
  await click('events');await click('ev:refresh');await click('game');await click('gym:list:stations');await click('gym:station:run3');
  await until(()=>has('gym:do:break'));check((await run()).status==='ok','Nicht freigegeben');done();
  test='Profil importieren, Entwurf verwerfen';
  await click('events');
  const file=new DataTransfer(),settings=(await conf()).settings;
  settings.visits=31;
  file.items.add(new File([JSON.stringify({format:'studio.events/1',settings})],'Profil.json',{type:'application/json'}));
  const el=q('#evFile');el.files=file.files;el.dispatchEvent(new Event('change'));
  await until(()=>q('[data-ev="visits"]')?.value==='31');
  check((await conf()).settings.visits===0,'Import ohne Zustimmung gespeichert');
  await click('ev:preset:rush');await click('ev:reset');await click('ev:area:scenes');
  check(q('[data-ev="visits"]').value==='0','Alter Entwurf');done();
  test='Standortwechsel ohne Profil- oder Gerätetransfer';
  await change('#site','Sued');site='Sued';
  check(!(await view()).mailTotal&&!(await view()).devices.length&&!(await conf()).settings.telemetry,'Daten vermischt');
  check(document.body.scrollWidth<=innerWidth+1,'Überbreite');done();
 }catch(e){error=test+' · '+e.message}
 const box=document.createElement('section');box.className='frame stack content';
 const heading=document.createElement('h1');heading.textContent=passed+'/'+ready.count+' Browserprüfungen erfolgreich';box.append(heading);
 completed.concat(error?[error]:[]).forEach(line=>{const el=document.createElement('p');el.textContent=line;box.append(el)});
 const dlg=q('#dialog');if(dlg.open)dlg.close();q('main').hidden=true;document.body.append(box);window.scrollTo(0,0);
 await post('browser.result',{passed,error});
})();
