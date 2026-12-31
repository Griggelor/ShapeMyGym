/* Nur temporärer Testserver. Die Unterbrechungen geschehen vor bzw. nach dem echten fetch. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||window.testRecovery||!(await ui.call('browser.ready')).isolated)return;
 window.testRecovery=true;
 const $=q=>document.querySelector(q);
 let error='',n=Number(sessionStorage.getItem('rc-step')||0);
 window.addEventListener('error',()=>error='Skriptfehler');
 window.addEventListener('unhandledrejection',()=>error='Abgebrochene Anfrage');
 function check(ok,label){
  if(!ok||error)throw Error(error||label);
  if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Breite '+label);
  sessionStorage.setItem('rc-step',String(++n))
 }
 async function wait(q){
  for(let i=0;i<350;i++){
    const el=$(q);
    if(el&&!el.disabled)return el;
    if(error||$('#fit-issue p'))throw Error(error||'Servermeldung '+q);
    await new Promise(r=>setTimeout(r,25))
  }
  throw Error('Zeitlimit '+q)
 }
 async function click(q){(await wait(q)).click()}
 const saved=window.fetch,attempts=[];
 let mode='';
 async function send(tag){
   await click('#root[aria-busy=false] [data-move=compose]');
   const f=await wait('#club-form');
   f.elements.subject.value='Kurs '+tag;
   f.elements.body.value='Persönliche Testeingabe '+tag;
   mode=tag;
   await click('#club-form button.primary');
   await wait('[data-receipt=unknown]')
 }
 try{
  if(location.pathname==='/'){
    const field=await wait('#login select');
    field.value='mitglied';field.dispatchEvent(new Event('change',{bubbles:true}));
    await click('#login button[type=submit]');
    await click('[data-act=devices]');
    await click('#pair-form button.primary');
    check(await wait('.pair-card'),'Einmalcode');
    await click('[data-account]');
    check(await wait('.pair-row')&&$('#pairing').textContent.includes('Diese Anmeldung'),'Kontoliste');
    await click('[data-lost]');
    await click('[data-confirm-block]');
    check(await wait('.pair-result')&&!$('.pair-row'),'Verlust');
    ui.close();return click('#member-app')
  }
  if(n===11){
    await click('[data-receipt=unknown] [data-check]');
    await click('[data-receipt=confirmed] [data-finish]');
    await wait('#root[aria-busy=false] .club-mail');
    check((await ui.call('member.inbox',{version:1})).items.length===3&&!sessionStorage.getItem('club-pending-v1'),'Nach Neuladen');
    return ui.call('browser.result',{passed:n})
  }
  window.fetch=async(path,options)=>{
   if(options?.body){
     const d=JSON.parse(options.body);
     if(d.op==='member.message'){
       const now=mode;mode='';attempts.push(d);
       if(now==='vorher')throw new Error('Nicht gesendet');
       const r=await saved(path,options);
       if(now==='danach'){await r.json();throw new Error('Antwort unterbrochen')}
       if(now==='unvollständig'){await r.json();return new Response('{}',{status:200})}
       return r
     }
   }
   return saved(path,options)
  };
  await click('#root[aria-busy=false] [data-tab=mail]');
  await send('danach');
  check(attempts.length===1&&!$('[data-retry]'),'Abbruch nach Speicherung');
  check(!JSON.stringify(sessionStorage).includes('Persönliche Testeingabe'),'Kein Nachrichtentext gespeichert');
  await click('[data-close]');
  await click('#rc-note');
  await click('[data-check]');
  check(await wait('[data-receipt=confirmed]')&&attempts.length===1,'Quittung');
  await click('[data-finish]');
  await wait('#root[aria-busy=false] .club-mail');
  check(document.querySelectorAll('.club-mail').length===1,'Einmal gespeichert');
  await send('vorher');
  await click('[data-check]');
  check(await wait('[data-receipt=missing]')&&attempts.length===2,'Abbruch vor dem Senden');
  await click('[data-retry]');
  check(await wait('[data-receipt=confirmed]')&&attempts.length===3,'Manuelle Wiederholung');
  check(JSON.stringify(attempts[1])===JSON.stringify(attempts[2]),'Gleiche Kennung und Nutzdaten');
  await click('[data-finish]');
  await send('unvollständig');
  check(attempts.length===4,'Unvollständige Erfolgsantwort');
  location.reload()
 }catch(e){window.fetch=saved;await ui.call('browser.result',{passed:n,error:String(e).slice(0,120)})}
})();
