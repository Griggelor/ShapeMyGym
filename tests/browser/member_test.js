/* Nur mit --member und einer temporären, isolierten Datenbank. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||!window.ui||window.fitTestRunning)return;
 window.fitTestRunning=true;
 const {call,close,auth}=ui;
 if(!(await call('browser.ready')).isolated||(await call('info')).mode!=='demo')return;
 const $=s=>document.querySelector(s),store=sessionStorage;
 let count=Number(store.getItem('member-step')||0),active='Start',unexpected='';
 const ready='#root[aria-busy=false] ';
 window.addEventListener('error',e=>unexpected=e.message);
 window.addEventListener('unhandledrejection',e=>unexpected=String(e.reason));
 function expect(ok,what){if(!ok)throw Error(what)}
 function check(what){
   expect(!unexpected,unexpected);
   expect(document.documentElement.scrollWidth<=innerWidth+1,'Überbreite bei '+what);
   store.setItem('member-step',String(++count));active=what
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
 async function testCamera(form){
   // Keine echte Hardware. Auch eine verspätete Freigabe nach Abbruch muss sofort beendet werden.
   const descriptor=Object.getOwnPropertyDescriptor(navigator,'mediaDevices');
   let grant,stopped=0,request;
   const media={getUserMedia:args=>{request=args;return Promise.reject(Error('Keine Freigabe'))}};
   Object.defineProperty(navigator,'mediaDevices',{configurable:true,value:media});
   try{
     const capture='#ch-form [data-pic=camera]';
     await click(capture);await wait(capture);
     expect(request.audio===false&&request.video.facingMode.ideal==='environment','Anforderung Kamera');
     expect(form.querySelector('[role=status]').textContent.includes('nicht verfügbar'),'Kamera abgewiesen');
     media.getUserMedia=()=>new Promise(ok=>grant=ok);
     await click(capture);
     await click('#ch-form [data-pic=cancel]');
     grant({getTracks:()=>[{stop(){stopped++}}]});
     await wait(capture);
     expect(stopped===1&&form.querySelector('.ch-live').hidden&&!form.querySelector('video').srcObject,'Kamera nach Abbruch aktiv')
   }finally{
     if(descriptor)Object.defineProperty(navigator,'mediaDevices',descriptor);
     else delete navigator.mediaDevices
   }
 }
 async function testPhoto(form){
   const image=document.createElement('canvas'),album=form.querySelector('[data-album]');
   image.width=640;image.height=480;
   const c=image.getContext('2d');
   c.fillStyle='#fff';c.fillRect(0,0,640,480);c.fillStyle='#077659';c.fillRect(40,40,400,200);
   const png=await new Promise(ok=>image.toBlob(ok,'image/png'));
   async function attach(blob){
     const dt=new DataTransfer();
     dt.items.add(new File([blob],'testbild.png',{type:'image/png'}));
     album.files=dt.files;album.dispatchEvent(new Event('change'));
     await wait('#ch-form button.primary')
   }
   await attach('<svg></svg>');
   expect(form.querySelector('.ch-picture').hidden&&form.querySelector('[role=status]').textContent.includes('nicht lesbar'),'Ungültiges Foto');
   await attach(png);
   const preview=await wait('#ch-form .ch-picture:not([hidden]) img');
   await preview.decode();
   expect(preview.naturalWidth===320&&preview.naturalHeight===240&&!album.value,'Verkleinerte Vorschau');
   await click('#ch-form [data-pic=remove]');
   expect(form.querySelector('.ch-picture').hidden&&!preview.hasAttribute('src'),'Entfernen');
   await attach(png)
 }
 try{
  if(location.pathname==='/'){
   const user=store.getItem('next-login')||'mitglied';
   await enter(user);
   if(user==='mitglied'){
    await wait('#member-app');if(count===0)check('Einstieg über Portal');
    await click('#member-app');return
   }
   expect(count===8,'Unerwarteter Stand im Service');
   await click('nav [data-go=operations]');
   await click(op+' [data-tab=mail]');
   await wait(op+'[data-tab=mail] .op-mail');
   expect($('.op-mail').textContent.includes('<Test>')&&!$('.op-mail test'),'Text nicht sicher dargestellt');
   expect($('.op-has-pic')&&!$('.op-picture img'),'Manager lädt ungefragt Bilddaten');
   await click(op+' [data-ops=photo]');
   const photo=await wait('.op-picture img');
   await photo.decode();
   expect(photo.naturalWidth===320&&photo.naturalHeight===240,'Bild im Manager');
   await click(op+' [data-ops=photo]');
   expect(!$('.op-picture img'),'Bild im Manager bleibt sichtbar');
   await edit('triage',{confirm:true,note:'Interne Notiz'});
   expect((await call('ops.view')).mail[0].member_id===1,'Zusammenhang fehlt');
   check('Feste Zuordnung');
   await edit('draft',{body:'Der Probelauf ist abgeschlossen.'});
   expect(!$('[data-ops=postReply]'),'Ungeprüfte Freigabe');
   await edit('reviewDraft',{reviewed:true});
   const pending=await wait('[data-ops=postReply]');
   pending.click();
   expect(!(await wait('#op-edit [name=confirm]')).validity.valid,'Bestätigung fehlt');
   close();
   check('Entwurf und Prüfung');
   await edit('postReply',{confirm:true});
   expect(!$('[data-ops=postReply]')&&!$('[data-ops=draft]'),'Doppelte Antwort möglich');
   await edit('closeMail',{note:'Nur für das Team'});
   await edit('removePhoto',{confirm:true});
   expect(!$('.op-has-pic')&&!$('[data-ops=photo]')&&!$('[data-ops=removePhoto]'),'Gelöschtes Bild im Manager');
   check('Freigabe und Abschluss');
   return change('mitglied')
  }
  await wait(ready+'[data-screen=home]');
  if(count===1){
   expect($('.club-hero')&&$('.club-days').children.length===7,'Mitgliedskarte oder Wochentage fehlen');
   check('App-Start');
   await tab('pass');await click(ready+'[data-move=issue]');
   await wait(ready+'#club-ticket svg[role=img]');
   expect(!$('#club-ticket').textContent.includes('SMG-'),'Rohcode sichtbar');
   check('Einmalcode');
   await tab('courses');
   expect(!$('#club-ticket'),'Ausweis außerhalb der Karte sichtbar');
   await click('[data-course]');
   await wait('#club-confirm');
   expect(document.getElementById($('#modal').getAttribute('aria-labelledby'))===$('#modal h2')&&
          $('#modal h2').textContent.trim(),'Buchungsdialog ohne Titel');
   await click('#club-confirm');
   await wait(ready+'.club-tag.mine');
   check('Buchung');
   await click('[data-move=mine]');
   expect($('[data-course]'),'Buchung nicht in Auswahl');
   check('Eigene Termine');
   await click('[data-course]');await click('#club-confirm');
   await wait(ready+'[data-screen=courses] .club-box p');
   expect(!$('[data-course]'),'Absage fehlt');
   check('Absage');
   await tab('plan');await wait('.club-days');check('Plan');
   await tab('help');
   expect($('[data-tab=help]').textContent.includes('Hinweis'),'Kein Hinweis-Reiter');
   await click(ready+'[data-assist=equipment]');
   const form=await wait('#ch-form');
   await testCamera(form);
   await testPhoto(form);
   form.elements.place.value='Laufband 1';
   form.elements.issue.selectedIndex=1;
   form.elements.details.value='Bitte prüfen <Test>';
   await click('#ch-form button.primary');
   const f=await wait('#club-form');
   expect(f.elements.subject.value.includes('Laufband 1')&&f.elements.topic.value==='device'&&
          f.elements.body.value.includes('Das Gerät ruckelt.')&&f.elements.body.value.includes('<Test>'),'Vorlage');
   const consent=f.querySelector('.ch-consent input');
   expect(consent&&consent.required&&!consent.checked&&!f.checkValidity()&&f.querySelector('.ch-review img'),'Fotobestätigung fehlt');
   consent.checked=true;
   f.elements.body.value+=' Nach dem Start.';
   f.querySelector('button.primary').click();f.querySelector('button.primary').click();
   await wait(ready+'.club-mail');
   const report=await call('member.inbox',{version:1});
   expect(report.items.filter(i=>i.subject.includes('Laufband 1')&&i.body.endsWith('Nach dem Start.')).length===1,'Doppelte Meldung');
   expect(report.items[0].photo===true&&!report.image&&!report.items[0].image&&!$('.mail-picture img'),'Foto in der Liste');
   await click(ready+'[data-thread]');
   await click(ready+'.mail-photo');
   const picture=await wait(ready+'.mail-picture img');
   await picture.decode();
   expect(picture.naturalWidth===320&&picture.naturalHeight===240,'Bild in der Mitgliedsansicht');
   await click(ready+'.mail-photo');
   expect(!$('.mail-picture img'),'Bild im Postfach bleibt sichtbar');
   await click(ready+'[data-move=help]');
   await click(ready+'[data-assist=equipment]');
   const again=await wait('#ch-form');
   again.elements.place.value='laufband 1';again.elements.issue.selectedIndex=3;
   await click('#ch-form button.primary');
   await wait('.ch-similar:not([hidden])');
   await click('.ch-similar button');
   await wait(ready+'.club-mail');
   expect((await call('member.inbox',{version:1})).items.length===report.items.length,'Doppelte Meldung nach Hinweis');
   check('Studioanfrage');
   return change('service')
  }
  expect(count===11,'Falsche Reihenfolge');
  await tab('mail');
  const msg=(await wait('.club-mail')).textContent;
  expect(msg.includes('Probelauf')&&msg.includes('Erledigt')&&!msg.includes('Interne Notiz')&&!msg.includes('Nur für das Team'),'Falscher Antwortinhalt');
  expect(!$('.mail-image-label'),'Gelöschtes Foto im Postfach');
  check('Antwort im Mitgliedskonto');
  store.removeItem('member-step');store.removeItem('next-login');
  await call('browser.result',{passed:count,error:''})
 }catch(e){await call('browser.result',{passed:count,error:active+' · '+e.message})}
})();
