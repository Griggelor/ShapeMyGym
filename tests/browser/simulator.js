/* Nur der temporäre Server von tests/browser/run.py --simulator lädt dieses Skript. */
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
  await until(()=>has('visit'));
  test='26 Prüfungen der Spielwelt';
  check(await window.testWorld()===26,'Unvollständige Kartentests');done();
  test='Unbemerkter Zutritt und Rundgang mit Verwaltungsaufgabe';
  const base=(await post('state')).tasks.length;
  await click('life:shift');await click('life:catalog');await click('life:spawn:intruder');
  let hidden=(await state()).life;
  check(hidden.physical===1&&hidden.booked===0&&!hidden.cases[0].detected&&
        (await post('state')).tasks.length===base,'Verdeckter Zutritt falsch erfasst');
  await click('life:inspect');
  const issue=(await state()).life.cases[0],job=(await post('state')).tasks.find(t=>t.title===issue.title);
  check(issue.detected&&job&&job.status==='Offen','Aufgabe für die Verwaltung fehlt');done();
  test='Unberechtigtes Training beenden, Aufgabe abschließen und Bewertung beantworten';
  await click('life:resolve:'+issue.id+':desk');await click('life:board');
  const resolved=(await state()).life,item=resolved.reviews[0];
  check(resolved.physical===0&&(await post('state')).tasks.find(t=>t.id===job.id).status==='Erledigt','Gast oder Aufgabe offen');
  await click('life:reply:'+item.id+':'+item.choices[0].id);
  await until(()=>q('.lifeReply'));
  check((await state()).life.replies===1,'Keine gespeicherte Antwort');done();
  test='Soziale Effekte, Weiterempfehlung und Probetraining';
  await click('life:settings');
  q('#lifeSocial').checked=true;q('#lifeAutomatic').checked=false;
  q('#lifeSave').click();await until(async()=>!q('#site').disabled&&(await state()).life.social);
  await click('life:shift');await click('life:catalog');await click('life:spawn:buddy');
  const buddy=(await state()).life.cases[0],leads=(await post('state')).leads.length;
  await click('life:resolve:'+buddy.id+':refer');
  check((await state()).life.referrals===1&&(await post('state')).leads.length===leads+1,'Empfehlung fehlt');
  await click('entry');done();
  test='Besuch aus dem Spiel im Verwaltungsjournal';
  await click('visit');
  const ev=(await state()).events[0];
  check(ev.allowed&&ev.event_id===(await post('state')).access.events[0].id,'Ereignisnummer stimmt nicht');done();
  test='Spind, Cardio, Kursbuchung und Auschecken';
  await click('desk');await click('locker');await click('move:cardio');await click('book');
  const snap=await state();
  check(snap.inside[0].locker===1&&snap.inside[0].zone==='cardio'&&snap.courses[0].bookings.includes(1),'Raum, Kurs oder Spind');
  await click('exit');check(!(await state()).inside.length,'Gast noch anwesend');done();
  test='Ablehnung und Zahlung in der Spielwelt';
  await pick(2);await click('visit');check((await state()).events[0].decision==='denied','Einlass ohne Zahlung');
  await click('finance');await click('pay');await until(()=>q('#panel').innerText.includes('Bezahlt'));
  await click('visit');check((await state()).events[0].allowed,'Zutritt nach Zahlung');done();
  test='QR aus der Verwaltung am Spielleser';
  const qr=(await post('access.issue',{contract_id:4})).token;
  await click('scan');
  check(document.getElementById(q('#dialog').getAttribute('aria-labelledby'))===q('#dialog h2')&&
        q('#dialog h2').textContent.trim(),'Leserdialog ohne Titel');
  q('#qr').value=qr;await click('submitScan');
  check((await state()).people.find(p=>p.id===4).visits===9,'Kartenverbrauch');done();
  test='Epassi mit abweichendem Konto und falschem Netz';
  await pick(5);await change('#scenario','wrong_account');await click('visit');
  const denied=(await state()).events[0];
  check(denied.called&&denied.decision==='denied'&&!denied.pending,'Falsches Konto wurde nicht eindeutig abgelehnt');
  await change('#scenario','wrong_net');await click('visit');
  const failed=(await state()).events[0];
  check(failed.called&&failed.pending&&!failed.allowed,'Fehlender Prüffall');
  await click('resolve');await click('resolve:failed');await change('#scenario','normal');done();
  test='Notöffnung mit Netzausfall und Rückstellung';
  await click('door');await click('emergency');await click('power_off');await click('power_on');
  check((await state()).door.latched,'Notfreigabe ging verloren');await click('release');await click('reset');
  check((await state()).door.locked,'Rückstellung fehlt');done();
  test='Konfiguration speichern und im zweiten Studio gegenprüfen';
  await click('config');await change('#protocol','qr');await change('#configClock','05:59');
  q('#settings button[type=submit]').click();await until(()=>!q('#site').disabled);
  check((await state()).config.clock==='05:59'&&(await state()).config.protocol==='qr','Konfiguration fehlt');
  await click('game');
  const original=window.fetch,prior=document.title;
  let release,seen=false;
  const barrier=new Promise(resolve=>release=resolve);
  window.fetch=async(url,options)=>{
    const body=url==='/api/v1'?JSON.parse(options.body):{};
    if(body.op==='sim.state'&&body._site==='Sued'){
      seen=true;
      await barrier;
      return new Response(JSON.stringify({error:'Übungsfehler'}),{status:503})
    }
    return original(url,options)
  };
  try{
    const picker=q('#site');
    picker.value='Sued';
    const pending=picker.onchange({target:picker});
    check(seen&&picker.disabled&&picker.value==='Nord'&&q('#mirrorBtn').disabled,'Wechsel ohne bestätigten Standort');
    release();await pending;
    check(!picker.disabled&&picker.value==='Nord'&&document.title===prior&&!q('#mirrorBtn').disabled&&
          q('#notice').textContent.includes('Nord'),'Fehler beim Standortwechsel');
    q('#notice').hidden=true
  }finally{release();window.fetch=original}
  await change('#site','Sued');site='Sued';
  check((await state()).config.protocol==='kapri'&&q('#panel').innerText.includes('Anna Urban'),'Standorttrennung');done();
  test='Doppelscan und Protokoll';
  await click('special');await click('replay');await click('log');
  check(q('#rows').innerText.includes('bereits verwendet'),'Doppelscan fehlt im Protokoll');done();
  test='Isolierter Prüflauf und unveränderter Spielstand';
  const before=await state();await click('cases');await click('test:new-visit');
  await until(()=>q('#page').innerText.includes('Bestanden'));
  check(before.seq===(await state()).seq,'Prüflauf veränderte den Spielstand');done();
  test='Eigene Testfolge mit Kartenrückgabe';
  await click('custom');await change('#template','1');
  q('[data-step="apply"]').click();
  check(q('#page').innerText.includes('Türkontakt fehlt'),'Vorlage fehlt');
  q('[data-step="run"]').click();
  await until(()=>q('.editor-actions').innerText.includes('Bestanden'));
  check(q('.editor-actions').innerText.includes('2 von 2')&&before.seq===(await state()).seq,'Editor oder Isolation fehlerhaft');done();
  test='Spielregeln und laufende Schicht mit externer Partnerantwort';
  await click('simulation');await click('pilot:settings');
  const settings=(await state()).game;
  const file=new File([JSON.stringify({format:'studio.rules/1',rules:{...settings,visits:6,incidentRate:0}})],'test.json',{type:'application/json'});
  const data=new DataTransfer();data.items.add(file);
  q('#rulesFile').files=data.files;q('#rulesFile').dispatchEvent(new Event('change'));
  await until(()=>q('#visits')?.value==='6'&&q('#incidentRate').value==='0');
  document.querySelectorAll('#modeForm input[id^="mix-"]').forEach(el=>el.value=el.id==='mix-epassi'?100:0);
  q('#modeForm button[type=submit]').click();
  await until(async()=>!q('#site').disabled&&(await state()).game.visits===6);
  await click('pilot:speed15');await click('pilot:start');await click('pilot:begin');
  await until(async()=>(await state()).game.counts.visits>0);
  await click('pilot:pause');
  const played=(await state()).game;
  check(!played.running&&played.speed===15&&played.backend&&played.counts.kinds.epassi===played.counts.visits,'Zeitraffer oder Konfiguration');
  check(played.trace.some(t=>t.kind==='provider'&&t.data.op==='admission'&&t.data.status==='ok'),'Externe Partnerantwort fehlt');done();
  test='Zeitsprung mit Rückgabe, Verwaltungsentwurf und Diagnose';
  await click('pilot:jump1440');await click('pilot:advance1440');
  await until(async()=>(await state()).game.pilotStatus==='draft');
  const clock=(await state()).game,account=await post('state');
  check(account.today===clock.at.slice(0,10)&&account.clock===clock.at.slice(11,16),'Abweichende Geschäftsuhr');
  check(account.finance.messages.some(m=>m.invoice_id===clock.pilotInvoice&&m.status==='entwurf'),'Kein Mahnentwurf');
  await click('pilot:case');
  await until(()=>q('#traceRows').innerText.includes('Rücklastschrift'));
  check(q('#simCategory').value==='finance','Finanzfilter fehlt');done();
  test='Ausgleich in der Verwaltung und Rückmeldung im Spielstand';
  await post('finance.pay',{invoice_id:clock.pilotInvoice,method:'card',request_id:'browser-settlement-01'});
  check((await state()).game.pilotStatus==='settled','Beleg bleibt offen');
  await click('pilot:backend');await until(()=>q('#traceRows').innerText.includes('Backend'));
  const detail=q('#traceRows button');detail.click();await until(()=>q('.trace-raw'));
  check(q('.trace-raw').innerText.includes('support')&&!q('.trace-raw').innerText.includes(token),'Support-ID oder Schlüssel');
  done();
 }catch(e){error=test+' · '+e.message}
 const box=document.createElement('section');box.className='frame stack content';
 const heading=document.createElement('h1');heading.textContent=passed+'/'+ready.count+' Browserprüfungen erfolgreich';box.append(heading);
 completed.concat(error?[error]:[]).forEach(line=>{const el=document.createElement('p');el.textContent=line;box.append(el)});
 const dlg=q('#dialog');if(dlg.open)dlg.close();q('main').hidden=true;document.body.append(box);window.scrollTo(0,0);
 await post('browser.result',{passed,error});
})();
