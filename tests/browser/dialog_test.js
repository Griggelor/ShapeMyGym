/* Nur mit --dialog und einer temporären, isolierten Datenbank. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||!window.ui||window.fitTestRunning)return;
 window.fitTestRunning=true;
 const {call,auth}=ui;
 if(!(await call('browser.ready')).isolated||(await call('info')).mode!=='demo')return;
 const $=s=>document.querySelector(s),store=sessionStorage;
 let count=Number(store.getItem('dialog-step')||0),active='Start',unexpected='';
 const ready='#root[aria-busy=false] ';
 window.addEventListener('error',e=>unexpected=e.message);
 window.addEventListener('unhandledrejection',e=>unexpected=String(e.reason));
 function expect(ok,what){if(!ok)throw Error(what)}
 function check(what){
   expect(!unexpected,unexpected);
   expect(document.documentElement.scrollWidth<=innerWidth+1,'Überbreite bei '+what);
   store.setItem('dialog-step',String(++count));active=what
 }
 async function wait(q,old=null){
  for(let i=0;i<320;i++){
   const err=unexpected||$('#fit-issue p')?.textContent;
   expect(!err,err);
   const v=$(q);
   if(v&&!v.disabled&&v!==old)return v;
   await new Promise(r=>setTimeout(r,25))
  }
  throw Error('Zeitlimit bei '+q)
 }
 async function click(q){(await wait(q)).click()}
 async function tab(k){await click(ready+'[data-tab='+k+']');await wait('[data-screen='+k+']')}
 async function enter(login){
  const u=await wait('#login select');
  u.value=login;u.dispatchEvent(new Event('change',{bubbles:true}));
  await click('#login button[type=submit]')
 }
 async function change(role){
   await call('logout');auth('','Nord');store.setItem('next-login',role);location.replace('/')
 }
 const op='#op-root[aria-busy=false]';
 async function edit(name,fields){
   const old=await wait(op);
   await click(op+' [data-ops='+name+']');
   const f=await wait('#op-edit');
   for(const [key,val] of Object.entries(fields)){
    const c=f.elements[key];
    if(typeof val==='boolean')c.checked=val;
    else c.value=val;
    c.dispatchEvent(new Event('change',{bubbles:true}))
   }
   expect(f.checkValidity(),'Formular '+name+' ungültig');
   f.querySelector('[type=submit]').click();
   await wait(op,old)
 }
 const app=(name,d={})=>call('member.'+name,{version:1,...d});
 const mail=async()=>{const r=await app('inbox');return r.items[0]};
 const staff=async()=>{const r=await call('ops.view');return r.mail[0]};
 async function release(body){
   await edit('draft',{body});
   expect(!$('[data-ops=postReply]'),'Entwurf ohne Prüfung freigebbar');
   await edit('reviewDraft',{reviewed:true});
   await edit('postReply',{confirm:true});
   expect(!$('[data-ops=postReply]')&&!$('[data-ops=draft]'),'Wiederholte Freigabe möglich')
 }
 try{
  if(location.pathname==='/'){
   const user=store.getItem('next-login')||'mitglied';
   await enter(user);
   if(user==='mitglied'){
     await click('#member-app');return
   }
   await click('nav [data-go=operations]');
   await click(op+' [data-tab=mail]');
   await wait(op+'[data-tab=mail] .op-mail');
   if(count===1){
     await call('ops.signal',{code:'RUN1',name:'Laufband 1',status:'ok',request_id:'dialoggeraet-310'});
     await edit('triage',{confirm:true,note:'Nur interner Testvermerk'});
     expect((await staff()).appMember===1,'Falsches Konto');
     await edit('serviceLink',{code:'RUN1',status:'broken',note:'Nur interner Bezug <Test>',confirm:true});
     expect((await staff()).service.phase==='blocked'&&$('.svc-card')&&!$('.svc-card test'),'Störung nicht verknüpft');
     expect(!$('.svc-card [data-ops=repair]'),'Service mit Werkstattrecht');
     check('Zuordnung bestätigt');
     await release('Wann fiel es dir auf?');
     expect(!(await staff()).published.opened&&$('.op-read').textContent.includes('Noch keine Öffnung'),'Zu früh quittiert');
     check('Erste Rückfrage freigegeben')
   }else{
     expect(count===6,'Falscher Stand bei Rückmeldung');
     const e=await wait('[data-correspondence]');
     const message=await staff();
     expect(e.textContent.includes('<Test>')&&!e.querySelector('test')&&e.textContent.includes('Geöffnet am'),'Falscher Verlauf');
     expect(!message.draft&&message.draftBase===2&&!$('[data-ops=postReply]'),'Fassung erneut verfügbar');
     const hold=message.service.hold;
     await edit('unlinkService',{note:'Nur interner Test',confirm:true});
     expect((await staff()).service.phase==='detached','Verbindung nicht gelöst');
     await edit('serviceLink',{code:'RUN1',note:'Geprüft',confirm:true});
     expect((await staff()).service.hold===hold,'Neue Sperre angelegt');
     check('Klartext und Öffnungsstatus');
     await release('Danke für den Hinweis. Wir prüfen das.');
     expect((await staff()).published.revision===4,'Falsche Entwurfsfassung');
     check('Neue Prüfung und Freigabe');
     await edit('closeMail',{note:'Nur interner Abschluss'});
     expect((await staff()).state==='closed','Gespräch offen');
     check('Abgeschlossen')
   }
   return change('mitglied')
  }
  await wait(ready+'[data-screen=home]');
  await tab('mail');
  if(count===0){
    await click('[data-move=compose]');
    const f=await wait('#club-form');
    f.elements.subject.value='Laufband 1';f.elements.body.value='Es ruckelt beim Start.';
    f.querySelector('button').click();
    await wait(ready+'[data-thread]');
    expect((await mail()).state==='new','Anfrage fehlt');
    check('App-Anfrage');
    return change('service')
  }
  const msg=(await wait(ready+'.mail-unread')).textContent;
  expect((await mail()).unread&&!msg.includes('Nur interner'),'Vorschau fehlerhaft');
  if(count===3){
    await click('[data-move=refresh]');
    await wait(ready+'.mail-unread');
    expect((await mail()).unread,'Aktualisierung markiert als geöffnet');
    check('Vorschau bleibt ungelesen');
    await click('[data-thread]');
    await wait(ready+'#club-reply button');
    expect(!(await mail()).unread&&!$('.mail-dot')&&$('.mail-log').children.length===2,'Öffnung fehlt');
    check('Bewusst geöffnet');
    $('#club-reply textarea').value='Heute um 8 Uhr. <Test>';
    await click('#club-reply button');
    await wait(ready+'.mail-log li:nth-child(3)');
    expect((await mail()).waiting&&!$('#club-reply')&&!$('.mail-log test'),'Nachricht falsch dargestellt');
    check('Folgemeldung eingegangen');
    return change('service')
  }
  expect(count===9&&msg.includes('Erledigt'),'Falscher Stand nach Abschluss');
  check('Geschlossene ungelesene Nachricht');
  await click('[data-thread]');
  const log=await wait(ready+'.mail-log');
  expect(log.children.length===4&&log.textContent.includes('Heute um 8 Uhr')&&log.textContent.includes('Danke für'),'Verlauf unvollständig');
  expect(!$('#club-reply')&&!log.textContent.includes('Nur interner'),'Übernahme interner Texte');
  check('Geschlossener Verlauf geschützt');
  await click('[data-thread-back]');
  await wait(ready+'[data-thread]');
  expect(!$('.mail-unread')&&!(await mail()).unread,'Quittung fehlt');
  check('Öffnung im Konto bestätigt');
  store.removeItem('dialog-step');store.removeItem('next-login');
  await call('browser.result',{passed:count,error:''})
 }catch(e){await call('browser.result',{passed:count,error:active+' · '+e.message})}
})();
