/* Nur der temporäre Laborserver von run.py --night lädt diese Prüfung. */
(async()=>{
 'use strict';
 const game=location.pathname==='/spiel';
 const secret=sessionStorage.getItem(game?'sim-key':'launch');
 const q=sel=>document.querySelector(sel);
 const sleep=ms=>new Promise(r=>setTimeout(r,ms));
 const check=(v,msg)=>{if(!v)throw Error(msg)};
 async function post(op,data={}){
  const res=await fetch('/api',{method:'POST',headers:{'X-Start':secret,'Content-Type':'application/json'},
   body:JSON.stringify({op,...data})});
  if(!res.ok)throw Error('Prüfdienst nicht erreichbar');
  return res.json()
 }
 const ready=await post('browser.ready');
 if(!ready.isolated||ready.count!==9||!(await post('info')).simulator)return;
 const steps=['Personalloses Studio mit Video-Testdienst','Fehlalarm ohne zusätzlichen Besuch',
  'Zwei berechtigte Scans mit je einer weiteren Person','Direktlink und Fehlalarm einstellen',
  'Mehrdeutige Zuordnung und Auskunftsverweigerung','Freigabe der Nachberechnung an die einlassende Person',
  'Auskunft durch das zugeordnete Mitglied','Tageskarte für den Gast und Standorttrennung',
  'Zeitsprung und zugehöriger Mahnentwurf'];
 let passed=0,error='';
 async function until(fn){
  const end=performance.now()+14000;
  while(performance.now()<end){
   if(fn())return;
   const issue=q('#fit-issue p')||q('#notice.error:not([hidden]):not([data-exercise])');
   if(issue)throw Error(issue.textContent);
   await sleep(45)
  }
  throw Error('Zeitlimit erreicht')
 }
 const command=cmd=>'[data-cmd="'+cmd+'"]';
 async function press(sel){
  await until(()=>q(sel)&&!q(sel).disabled&&!q('#site:disabled'));
  q(sel).click();await sleep(35);
  await until(()=>!q('#site:disabled'))
 }
 const cmd=id=>press(command('life:'+id));
 const act=id=>press('[data-case-action="'+id+'"]');
 const status=id=>until(()=>q('[data-case-status="'+id+'"]'));
 const choose=id=>press('[data-case-id="'+id+'"]');
 const change=(sel,value)=>{
  const el=q(sel);el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}))
 };
 try{
  if(game){
   await cmd('shift');await cmd('settings');
   q('#lifeUnstaffed').click();change('#lifeVideo','video');change('#lifeSignal','normal');
   q('#lifeAutomatic').checked=false;q('#lifeFollowRate').value=0;
   await press('#lifeSave');await until(()=>q('#lifeReport'));passed++;
   await cmd('remote');await cmd('false_alarm');
   await until(()=>q('#lifeReport')?.textContent.includes('Fehlalarm'));
   check(q('#lifeOpen').textContent.trim()==='0','Fehlalarm als zusätzliche Person gezählt');passed++;
   for(const cid of [1,4]){
    await cmd('remote');change('#lifeContract',String(cid));await cmd('passage')
   }
   await until(()=>q('#lifeOpen')?.textContent.trim()==='2');
   check(q('#lifeReport').textContent.match(/(?:ZF-0003|#3)\b/),'Video-Hinweis fehlt');passed++;
   // Für den Test beide Seiten im selben Fenster durchlaufen. Nur die Prüfzahl übergeben.
   let url;
   window.open=target=>{url=target};
   await press(command('manager:faelle'));
   check(url?.startsWith('/#')&&url.endsWith('~Nord~faelle'),'Direktlink fehlt');
   await cmd('reports');await press(command('manager:fall-1'));
   check(url?.startsWith('/#')&&url.endsWith('~Nord~faelle~1'),'Meldungslink fehlt');
   window.name='test-ferndienst-'+passed;
   location.assign(url);
   return
  }
  check(window.name==='test-ferndienst-3','Spielwelt zuerst prüfen');
  window.name='';passed=3;
  await status('open');
  check(q('#view').dataset.page==='incidents'&&q('#location').value==='Nord','Falscher Einstieg');
  check(q('[data-case-id="1"][aria-current="true"]'),'Meldung hat die falsche Akte geöffnet');
  check(!q('[name=event_id]')&&!q('[data-case-action="bill"]'),'Fehlalarm lässt eine Zuordnung zu');
  await act('close');await act('confirm-close');await status('closed');passed++;
  await choose(3);
  const hits=[...document.querySelectorAll('[name=event_id]')];
  check(hits.length===2&&!hits.some(x=>x.checked),'Keine freie Auswahl bei Mehrdeutigkeit');
  const lina=hits.find(x=>x.closest('label').textContent.includes('M-0004'));
  check(lina,'Passende Öffnung fehlt');lina.click();await act('ask');await status('asked');
  check(!q('[name=confirm]'),'Abrechnung vor der Auskunft');
  await press('[name=answer][value=refused]');await act('reply');await status('refused');passed++;
  check(q('[name=confirm]').required&&!q('[name=confirm]').checked,'Freigabe fehlt');
  await press('[name=confirm]');await act('bill');await status('billed');
  const cases=async()=> (await ui.call('state')).incidents.cases;
  const host=(await cases()).find(c=>c.id===3);
  check(host.target==='host'&&host.host_id===4&&host.amount===host.open_amount&&host.invoice_id,'Falscher Testbeleg');passed++;
  await choose(2);check(document.querySelectorAll('[name=event_id]').length===1,'Doppelzuordnung möglich');
  await press('[name=event_id]');await act('ask');await status('asked');
  const manager=ui.token(),member=await ui.call('login',{login:'mitglied'});
  ui.auth(member.session,'Nord');await ui.refresh();
  const inbox=await cases();
  check(inbox.length===1&&inbox[0].id===2&&!inbox[0].candidates&&!q('[data-case-action="close"]'),'Fremde Daten im Postfach');
  await press('[name=answer][value=named]');q('[name=name]').value='Mika Test';
  await act('reply');await until(()=>q('.case-empty'));
  await ui.call('logout');ui.auth(manager,'Nord');await ui.refresh();
  await choose(2);await status('named');passed++;
  await press('[name=confirm]');await act('bill');await status('billed');
  const guest=(await cases()).find(c=>c.id===2);
  check(guest.target==='guest'&&guest.invoice_id!==host.invoice_id,'Gastbeleg fehlt');
  await act('invoice');await until(()=>q('#fin-pay'));
  check(q('#modal').textContent.includes('Mika Test'),'Falscher Rechnungsempfänger');
  ui.close();change('#location','Sued');await until(()=>q('.case-empty'));
  check((await cases()).length===0,'Fälle am falschen Standort');
  change('#location','Nord');await status('billed');passed++;
  await ui.call('sim.play',{cmd:'advance',minutes:1440,request_id:'browser-night-day-01'});
  await ui.refresh();await choose(2);await act('dunning');await until(()=>q('[data-fin="message"]'));
  const bill='RE-'+String(guest.invoice_id).padStart(5,'0');
  check(q('table').textContent.includes(bill)&&q('table').textContent.includes('entwurf')&&
    [...document.querySelectorAll('tbody tr')].every(tr=>tr.textContent.includes(bill)),'Mahnentwurf nicht auf den Gastbeleg begrenzt');passed++;
 }catch(e){error=steps[passed]+' · '+e.message}
 const box=document.createElement('section');box.className='card stack';
 const h=document.createElement('h1');h.textContent=passed+'/'+ready.count+' Browserprüfungen erfolgreich';box.append(h);
 steps.slice(0,passed).concat(error?[error]:[]).forEach(label=>{const p=document.createElement('p');p.textContent=label;box.append(p)});
 document.querySelectorAll('dialog[open]').forEach(item=>item.close());
 q('main').hidden=true;document.body.append(box);window.scrollTo(0,0);
 await post('browser.result',{passed,error});
})();
