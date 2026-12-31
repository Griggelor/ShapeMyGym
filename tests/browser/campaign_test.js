/* Nur der temporäre Server von tests/browser/run.py --campaign lädt dieses Skript. */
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
 async function until(fn,timeout=12000){
  const end=performance.now()+timeout;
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
  await until(()=>!q('#site').disabled,cmd.includes(':replay:')?50000:12000)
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
  const campaign=async()=>(await state()).campaign;
  const decide=async (action,code,confirm)=>{
    const rev=(await campaign()).revision;
    await click('mission:'+action+(action==='start'?':'+code:''));
    await click('mission:'+confirm+':'+code+':'+rev);
    await until(async()=>(await campaign()).revision===rev+1)
  };
  test='Liga öffnen und frei wählbare Ziele ansehen';
  await until(()=>has('campaign'));
  await post('sim.play',{cmd:'settings',settings:{visits:0,pilot:false,incidentRate:0,seed:42},request_id:'mission-browser-settings'});
  await post('sim.life',{cmd:'settings',settings:{automatic:false},request_id:'mission-browser-quiet'});
  await click('campaign');await until(()=>q('.questTile'));
  check(document.querySelectorAll('.questTile').length===5,'Katalog');
  check(document.body.scrollWidth<=innerWidth+1,'Überbreite');done();
  test='Ziele und Start einer langen Mission prüfen';
  await click('mission:select:legend');
  check(q('#questDetail').textContent.includes('28 Tage'),'Zeitfenster');
  await click('mission:start:legend');await click('closeDialog');
  check(!(await campaign()).active,'Start ohne Bestätigung');done();
  test='Feierabendwelle ohne Änderung der Besuchsplanung starten';
  await click('mission:select:rush');
  const before=await state();
  await decide('start','rush','accept');
  const active=await state();
  check(active.campaign.active.left===180&&active.game.at===before.game.at&&active.game.visits===0,'Unbeabsichtigte Änderung');done();
  test='Hinweis und Welle in der Studiokarte';
  await click('game');
  check(!q('#questRibbon').hidden&&q('#questRibbon').textContent.includes('Feierabendwelle'),'Missionsleiste');
  await click('gym:wave');await click('gym:wave:10');
  await until(async()=>(await campaign()).active.left===160);done();
  test='Zeitraffer und bestätigter Fortschritt';
  await click('campaign');
  for(let i=0;i<2;i++){await click('pilot:jump60');await click('pilot:advance60')}
  const result=(await campaign()).active;
  check(result.left===40&&result.stars>=1,'Erfolg fehlt');
  check(q('#questDetail').textContent.includes('40 min'),'Anzeige veraltet');done();
  test='Zwischenstand sichern';
  await decide('finish','rush','submit');
  const saved=await campaign();
  check(!saved.active&&saved.stars===result.stars&&saved.history.length===1,'Erfolg nicht übertragen');done();
  test='Einzelergebnis und Dauer ansehen';
  await click('mission:review:1');
  check(document.querySelectorAll('#dialog .questGoal').length===3&&q('#dialog').textContent.includes('2 h 20 min'),'Fehlende Details');
  await click('closeDialog');done();
  test='Neuer Versuch ab aktuellem Stand';
  await decide('start','rush','accept');
  check((await campaign()).active.goals.every(x=>x.value===0),'Alte Werte angerechnet');done();
  test='Ausbaumenü aus Mission erreichen';
  await click('gym:build');await until(()=>has('gym:buy:run3'));
  await click('campaign');
  check((await campaign()).active.code==='rush','Mission verloren');done();
  test='Abbruch ohne Verlust des Bestwerts';
  await decide('abandon','rush','stop');
  check((await campaign()).stars===result.stars,'Rekord verloren');done();
  test='Übungsmodus verknüpft und eindeutig markiert';
  await click('events');await click('ev:preset:test');await click('ev:apply');await click('ev:save');
  await click('campaign');await click('mission:select:care');await decide('start','care','accept');
  check((await campaign()).active.practice&&q('#questDetail').textContent.includes('Übung'),'Übung fehlt');
  await click('mission:series');await until(()=>q('#seriesRoot'));
  await click('mission:series:select:gate');
  check(q('#seriesDetail').textContent.includes('Der zweite Gast'),'Serienwahl fehlt');
  check(document.body.scrollWidth<=innerWidth+1,'Überbreite bei Schichtserien');
  await click('mission:series:start:gate');await change('#seriesSeed','423');
  await click('mission:series:begin:gate:0');
  check((await state()).series.active.seed===423,'Serienstart fehlt');
  await click('mission:series:next:gate:1');
  const current=(await state()).series;
  check(current.active.elapsed===1&&current.active.metrics.visits===1,'Schrittweite der Serie');
  await click('game');check(q('#questRibbon').textContent.includes('Der zweite Gast'),'Schichtleiste');
  await click('campaign');
  await click('mission:series:cancel');await click('mission:series:stop:gate:'+current.revision);
  await click('mission:series:show:1');
  check(q('#dialog').textContent.includes('Abgebrochen'),'Ergebnis fehlt');
  await click('closeDialog');
  const beforeStudio=await state(),studio='mission:series:replay:';
  await click(studio+'open:gate');
  check(q('#rpShift').value==='remote','Ferndienst fehlt');
  await click(studio+'start:gate');
  check(q('#rpWorld')&&q('#rpTime').textContent==='09:06 Uhr','Schichtstudio fehlt');
  await click(studio+'jump:35');
  check(q('#rpFocus').textContent.includes('Nebeneingang'),'Kartenzeit und Eingriff');
  check(q('#dialog').scrollWidth<=q('#dialog').clientWidth+1,'Überbreite im Schichtstudio');
  await change('#rpSelect0','wait');
  check(q('#rpMin0').disabled,'Zeit trotz fehlender Entscheidung');
  await click(studio+'change');
  check(q('.rpScores').textContent.includes('Verpasst1'),'Änderung ohne Wirkung');
  const save=window.download;
  let exported;
  try{
   window.download=(name,obj)=>{exported=obj};
   await click(studio+'save');
  }finally{window.download=save}
  check(exported?.format==='studio.replay.1'&&exported.expected.reports===2,'Gespeicherte Schichtprobe');
  await click('closeDialog');
  await click(studio+'open:gate');
  const file=new File([JSON.stringify(exported)],'Schichtprobe.json',{type:'application/json'});
  const data=new DataTransfer();data.items.add(file);q('#rpFile').files=data.files;
  await click(studio+'load');
  check(q('.rpHead').textContent.includes('Identisch')&&q('#rpSelect0').value==='wait','Wiedergabe weicht ab');
  check(q('#dialog').scrollWidth<=q('#dialog').clientWidth+1,'Überbreite im Vergleich');
  await click(studio+'play');await click(studio+'play');
  await click('closeDialog');
  const afterStudio=await state();
  check(JSON.stringify(beforeStudio.series)===JSON.stringify(afterStudio.series)&&beforeStudio.game.at===afterStudio.game.at,'Spielstand der Probe');
  test='Schicht übernehmen, Varianten und Verlauf';
  const restored=afterStudio.series;
  await click('mission:series:start:gate');await change('#seriesSeed','429');
  await click('mission:series:begin:gate:'+restored.revision);
  for(let i=0;i<2;i++)await click('mission:series:next:gate:'+(await state()).series.revision);
  const scene=(await state()).life.cases.find(x=>x.kind==='tailgate');
  check(scene?.choices.length===2,'Kein Schichtvorfall zur Auswahl');
  await post('sim.life',{cmd:'resolve',choice:scene.choices[1].id,id:scene.id,request_id:'spiel-310-entscheidung'});
  await click('mission:series:finish');await click('mission:series:end:gate:'+(await state()).series.revision);
  const origin=await state();
  await click('mission:series:show:2');
  check(q('#dialog .rpSource').textContent.includes('1 entschieden'),'Entscheidung fehlt');
  await click(studio+'transfer:2');
  check(q('#rpSelect0').value==='quick'&&q('#rpMin0').value==='6'&&q('#rpSelect1').value==='wait','Zuordnung der Eingriffe');
  check(q('.rpHead').textContent.includes('429')&&q('.rpTrialCards').textContent.includes('Schicht #2'),'Startwert und Quelle');
  await change('#rpSelect1','care');
  check(!q('#rpUnsaved').hidden,'Entwurfshinweis fehlt');
  await click(studio+'change');
  check(document.querySelectorAll('.rpTrialCards button').length===2,'Laufvergleich fehlt');
  check(q('.rpCompare').textContent.includes('1 von 4 geändert'),'Änderungsvergleich');
  await click(studio+'metric:solved');await click(studio+'jump:35');
  check(q('.rpChart').getAttribute('aria-label').includes('Geklärte Fälle'),'Verlauf');
  await click(studio+'choose:0');
  check(q('#rpSelect1').value==='wait'&&q('#rpTime').textContent==='09:35 Uhr','Ursprüngliche Variante');
  await click(studio+'choose:1');check(q('#rpSelect1').value==='care','Bearbeitete Variante');
  check(q('#dialog').scrollWidth<=q('#dialog').clientWidth+1,'Überbreite im Verlauf');
  await change('#rpCategory','Zutritt');await change('#rpNumber','27');
  let bundle;
  try{
    window.download=(name,obj)=>{bundle=obj};
    await click(studio+'bundle')
  }finally{window.download=save}
  check(bundle.format==='studio.collection.1'&&bundle.name==='Zutritt 27'&&bundle.runs.length===2&&bundle.selected===1,'Vergleichsreihe fehlt');
  check(bundle.runs.every(r=>Object.keys(r).sort().join(',')==='choices,expected,format,start'),'Fremddaten in Sammlung');
  await click('closeDialog');await click(studio+'open:gate');
  const raw=JSON.stringify(bundle,null,2);
  const loadSet=text=>{
    const files=new DataTransfer();
    files.items.add(new File([text],'Vergleich.json',{type:'application/json'}));
    q('#rpFile').files=files.files
  };
  async function reject(text,reason){
    loadSet(text);
    q('#notice').hidden=true;
    has(studio+'load').click();
    for(let i=0;i<1000&&(!q('#notice.error:not([hidden])')||q('#site').disabled);i++)await sleep(45);
    check(q('#notice.error:not([hidden])')?.textContent.includes(reason)&&!q('#rpWorld'),'Sammlung nicht vollständig abgewiesen · '+reason);
    q('#notice').hidden=true
  }
  await reject(raw.replace('collection.1','collection.2'),'Ungültige Sammlung');
  await reject(raw.replace('Zutritt 27','Freitext'),'Ungültige Sammlung');
  await reject(raw.replace('"name":','"name":"Zutritt 27","name":'),'Ungültige Sammlung');
  const altered=JSON.parse(raw);
  altered.runs[1].start.seed++;
  await reject(JSON.stringify(altered),'Ungültige Sammlung');
  altered.runs[1].start.seed--;
  altered.runs[1].expected.reports++;
  await reject(JSON.stringify(altered),'Lauf 2 weicht ab');
  loadSet(raw);await click(studio+'load');
  check(q('#rpCategory')?.value==='Zutritt'&&q('#rpNumber')?.value==='27'&&q('.rpBundle')?.textContent.includes('21 Prüfwerte'),'Erneute Berechnung fehlt');
  check(q('#rpSelect1').value==='care'&&q('.rpCompare').textContent.includes('1 von 4 geändert'),'Ausgewählte Variante fehlt');
  await click(studio+'choose:0');check(q('#rpSelect1').value==='wait','Bezugsvariante der Sammlung');
  check(q('#dialog').scrollWidth<=q('#dialog').clientWidth+1,'Überbreite in Sammlung');
  check(q('#rpGoal').value==='mood'&&document.querySelectorAll('.rpRanks button').length===2,'Zielvergleich');
  await change('#rpGoal','completed');
  check(document.querySelectorAll('.rpWinner').length===2&&q('.rpPodium').textContent.includes('gleichauf'),'Gleichstand verschwiegen');
  await change('#rpGoal','service');
  check(q('.rpWinner').textContent.includes('Variante 1')&&q('.rpWinner').textContent.includes('2 / 2 / 0 min'),'Reaktionszeit');
  await click(studio+'choose:1');
  check(q('#rpGoal').value==='service','Ziel beim Wechsel zurückgesetzt');
  await change('#rpSelect2','quick');await change('#rpMin2','36');
  await click(studio+'change');
  check(document.querySelectorAll('.rpCompare button[data-cmd*=":solo:"]').length===2,'Einzelversuche fehlen');
  await change('#rpSelect0','care');await click(studio+'solo:2');
  check(!q('#rpUnsaved').hidden&&document.querySelectorAll('.rpRanks button').length===3,'Änderung beim Einzelversuch verloren');
  await click(studio+'reset');await click(studio+'solo:2');
  check(q('#rpSelect0').value==='quick'&&q('#rpSelect1').value==='wait'&&q('#rpSelect2').value==='quick'&&
        q('#rpMin2').value==='36'&&q('#rpSelect3').value==='wait','Einzelversuch änderte weitere Eingriffe');
  check(document.querySelectorAll('.rpRanks button').length===4&&q('.rpCompare').textContent.includes('1 von 4 geändert'),'Einzelversuch nicht vergleichbar');
  await change('#rpGoal','reputation');
  check(q('.rpPodium').textContent.includes('Rufgewinn'),'Ziel Ruf');
  const impact=q('.rpImpact').dataset.cmd;
  await click(impact);
  check(q('#rpSteps [aria-pressed=true]').textContent===impact.split(':').pop(),'Erster Wirkungszeitpunkt');
  check(q('#dialog').scrollWidth<=q('#dialog').clientWidth+1,'Überbreite bei vier Läufen');
  await click('closeDialog');
  const end=await state();
  check(JSON.stringify(end.series)===JSON.stringify(origin.series)&&origin.game.at===end.game.at,'Änderung im Spielstand');
  await click('mission:league');done();
  test='Zweiter Standort bleibt unberührt';
  await change('#site','Sued');site='Sued';
  const empty=await campaign();
  check(!empty.active&&!empty.history.length&&!empty.stars,'Standortgrenze');
  await click('mission:series');await click('mission:series:select:gate');await click(studio+'open:gate');
  await reject(raw,'anderen Standort');
  await click('closeDialog');done();
 }catch(e){error=test+' · '+e.message}
 const box=document.createElement('section');box.className='frame stack content';
 const heading=document.createElement('h1');heading.textContent=passed+'/'+ready.count+' Browserprüfungen erfolgreich';box.append(heading);
 completed.concat(error?[error]:[]).forEach(line=>{const el=document.createElement('p');el.textContent=line;box.append(el)});
 const dlg=q('#dialog');if(dlg.open)dlg.close();q('main').hidden=true;document.body.append(box);window.scrollTo(0,0);
 await post('browser.result',{passed,error});
})();
