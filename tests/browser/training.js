/* Nur der temporäre Server von tests/browser/run.py --training lädt dieses Skript. */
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
 const state=()=>post('sim.state');
 const done=()=>{completed.push(test);passed++};
 try{
  token=(await post('login',{login:'admin'})).session;
  test='Spielwelt ohne horizontalen Überlauf';
  await until(()=>q('.gymStart')&&has('gym:wave'));
  check(document.body.scrollWidth<=innerWidth+2,'Seite zu breit');
  check(q('#panel').getBoundingClientRect().top>=q('#tabs').getBoundingClientRect().bottom-2,'Überlappende Reiter');done();
  test='Welle über die Schaltfläche';
  await click('gym:wave');await click('gym:wave:10');
  await until(()=>q('.gymRow'));
  const r=await state();
  await click('gym:list:wait');
  const waiting=r.training.guests.filter(x=>x.phase==='wait');
  check(q('.waitView')&&document.querySelectorAll('.waitGuest').length===waiting.length,'Schlange stimmt nicht');
  check(document.querySelectorAll('.waitSlot').length===r.training.stations.length&&waiting.length>0,'Geräte oder Wartende fehlen');
  check(+q('.waitGuest').dataset.minutes===Math.max(...waiting.map(g=>g.phaseMinutes)),'Sortierung');
  check(document.body.scrollWidth<=innerWidth+2,'Wartebereich zu breit');
  await click('gym:mark');
  check(+q('.waitDelta').dataset.before===waiting.length,'Momentaufnahme');
  await click('gym:list:guests');
  check(!r.game.running&&r.training.elapsed===20&&r.game.counts.visits>=10,'Zeit oder Zutritte');
  check(r.training.guests.length===r.inside.length&&r.inside.length>1,'Fehlende Gäste');done();
  test='Plan und Motivation';
  const guest=r.training.guests.find(x=>x.auto&&!x.finishing);
  await click('gym:guest:'+guest.member_id);
  check(q('.gymHero').innerText.includes(guest.name)&&q('.planLine').children.length===guest.plan.length,'Falscher Trainingsplan');done();
  await click('gym:route:'+guest.member_id);check(q('.journeyStep'),'Verlauf fehlt');
  await click('closeDialog');
  test='Persönliche Hilfe';
  const invoices=JSON.stringify((await post('state')).finance.invoices);
  await click('gym:do:encourage');await until(()=>!has('gym:do:encourage'));
  const plus=await state();
  check(plus.training.guests.find(x=>x.member_id===guest.member_id).helped&&plus.season.costCent>0,'Unterstützung fehlt');done();
  test='Geräteliste und Detailansicht';
  await click('gym:list:guests');await click('gym:list:stations');
  check(document.querySelectorAll('.machineCell').length===9,'Gerätezahl');
  await click('gym:station:bike');
  check(q('.stationTitle').innerText.includes('Ergometer'),'Gerät fehlt');done();
  test='Defekt und Instandsetzung';
  await click('gym:do:break');await until(()=>q('.stationTitle.broken'));
  check((await state()).training.stations.find(x=>x.id==='bike').status==='broken','Defekt fehlt');
  await click('gym:do:repair');await until(()=>has('gym:do:soil'));done();
  test='Reinigung und Kosten';
  await click('gym:do:soil');await until(()=>q('.stationTitle.dirty'));
  await click('gym:do:clean');await until(()=>has('gym:do:break'));
  check((await state()).season.costCent>plus.season.costCent,'Aufwand fehlt');done();
  test='Verwaltung bleibt getrennt';
  check(JSON.stringify((await post('state')).finance.invoices)===invoices,'Fremdbuchung');done();
  test='Zeitschritt';
  await click('gym:step:5');await until(async()=>(await state()).training.elapsed===25);
  if(!has('gym:list:wait'))await click('gym:list:stations');
  await click('gym:list:wait');
  check(q('.waitDelta').innerText.includes('+5 min'),'Zeitvergleich');
  await click('gym:list:guests');done();
  test='Bilanz und Tagesauswahl';
  await click('season');await click('gym:day:1');
  check(q('.gymPlot .chosen')&&q('.gymNet')&&has('gym:export'),'Tagesansicht fehlt');done();
  test='Zurück zur Spielwelt und Zoom';
  check(document.querySelectorAll('.gymBottleneck button').length===9,'Gerätebilanz');
  await click('gym:station:bike');await until(()=>q('.stationTitle')&&!q('#game').hidden);
  await click('zoomIn');await click('fit');
  check(!q('#game').hidden&&q('#world').clientWidth>240,'Karte fehlt');done();
  test='Zweiter Standort ohne fremde Gäste oder Kosten';
  await change('#site','Sued');site='Sued';
  const other=await state();
  await click('gym:list:guests');
  await click('gym:list:wait');
  check(!q('.waitDelta')&&!q('.waitGuest'),'Standorte vermischt');
  check(other.training.guests.length===0&&other.season.costCent===0,'Falscher Standort');done();
 }catch(e){error=test+' · '+e.message}
 const box=document.createElement('section');box.className='frame stack content';
 const heading=document.createElement('h1');heading.textContent=passed+'/'+ready.count+' Browserprüfungen erfolgreich';box.append(heading);
 completed.concat(error?[error]:[]).forEach(line=>{const el=document.createElement('p');el.textContent=line;box.append(el)});
 const dlg=q('#dialog');if(dlg.open)dlg.close();q('main').hidden=true;document.body.append(box);window.scrollTo(0,0);
 await post('browser.result',{passed,error});
})();
