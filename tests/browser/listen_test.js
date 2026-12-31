/* Ausschließlich isolierte Wegwerfdaten mit --listen. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||!window.ui||window.fitTestRunning)return;
 window.fitTestRunning=true;
 const {call,auth}=ui;
 if(!(await call('browser.ready')).isolated||(await call('info')).mode!=='demo')return;
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],store=sessionStorage;
 let count=Number(store.getItem('listen-step')||0),error='',unexpected='';
 const ready='#root[aria-busy=false] ';
 window.addEventListener('error',e=>unexpected=e.message);
 window.addEventListener('unhandledrejection',e=>unexpected=String(e.reason));
 function expect(ok,what){if(!ok)throw Error(what)}
 function check(ok,what){
   expect(ok,what);expect(!unexpected,unexpected);
   expect(document.documentElement.scrollWidth<=innerWidth+1,'Überbreite bei '+what);
   store.setItem('listen-step',String(++count))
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
 async function enter(login){
  const u=await wait('#login select');
  u.value=login;u.dispatchEvent(new Event('change',{bubbles:true}));
  await click('#login button[type=submit]')
 }
 const op='#op-root[aria-busy=false] ',bills='[data-fin=invoice]';
 try{
  if(location.pathname==='/'){
   if(count===12){await enter('mitglied');await click('#member-app');return}
   await enter('admin');await click('nav [data-go=finance]');
   let first=await wait(bills);
   check(all(bills).length===25&&$('#view').textContent.includes('1–25 von 65'),'Erste Seite');
   await click('[data-fin=page][data-key="25"]');first=await wait(bills,first);
   check($('#view').textContent.includes('26–50 von 65'),'Zweite Seite');
   // Zwischen zwei Seiten ändert sich ein Beleg, die Anzahl bleibt unverändert.
   const open=await call('finanz.page',{version:1,kind:'bills',filter:'offen'});
   const bill=open.finance.invoices[0];
   await call('finance.dispute',{invoice_id:bill.id,version:bill.version});
   await click('[data-fin=page][data-key="50"]');first=await wait(bills,first);
   expect($('#view [data-fin-changed][role=alert]')&&$('#view').textContent.includes('1–25 von 65'),
     'Änderung anzeigen und mit aktualisierten Belegen neu beginnen');
   await click('[data-fin=page][data-key="25"]');first=await wait(bills,first);
   expect(!$('#view [data-fin-changed]')&&$('#view').textContent.includes('26–50 von 65'),
     'Auf dem neuen Stand weiterblättern');
   first.click();await wait('#modal .modal-inner .stack');
   check($('#modal h2').innerText.endsWith(first.dataset.key),'Einzelbeleg');
   ui.close();
   const f=$('#fin-filter');f.value='offen';f.dispatchEvent(new Event('change'));
   await wait('#fin-filter',f);
   check($('#view').textContent.includes('1–25 von 3'),'Filter ab Seite eins');
   await click('[data-fin=tab][data-key=Zahlungen]');
   await wait('[data-fin=manual-refund]');
   check($('#view').textContent.includes('1–25 von 64'),'Zahlungen');
   await click('[data-fin=tab][data-key=Mahnwesen]');
   await wait('[data-fin=message]');
   check(all('[data-fin=message]').length===25,'Mahnwesen');
   await click('[data-fin=message]');await click('#modal [data-fin=invoice]');
   await wait('#modal .modal-inner .stack');
   check($('#modal h2').innerText.startsWith('RE-'),'Sprung zum Beleg');
   ui.close();
   await click('nav [data-go=operations]');await click(op+'[data-tab=mail]');
   await wait(op+'[data-ops=message]');
   check(all('.op-entry').length===50,'Eingang');
   await click(op+'[data-ops=mailFilter][data-id=assigned]');
   await wait(op+'[data-ops=mailFilter][data-id=assigned][aria-pressed=true]');
   check(all('.op-entry').length===1&&$('.op-entry').innerText.includes('Alte Nachricht'),'Treffer jenseits der Seite');
   await click('nav [data-go=members]');await click('#matches [data-member="1"]');
   await wait('#member-bills [data-fin=memberPage][data-key="25"]');
   check(all('#member-bills [data-fin=invoice]').length===25,'Mitgliedsakte mit langer Belegliste');
   ui.close();
   // Gezielt die verspätete Antwort eines alten Lesers nachbilden.
   const original=window.fetch;
   let release,intercepted=false;
   const barrier=new Promise(r=>release=r);
   window.fetch=async (url,options)=>{
     if(url==='/api/v1'&&JSON.parse(options.body).op==='state'){
      intercepted=true;
      window.fetch=original;
      await barrier;
      return new Response(JSON.stringify({error:'Voriger Standort'}),{status:401})
     }
     return original(url,options)
   };
   const stale=window.fitRefresh();
   const locationPicker=$('#location');
   locationPicker.value='Sued';locationPicker.dispatchEvent(new Event('change'));
   await wait('#location',locationPicker);
   release();await stale;
   check(intercepted&&ui.site()==='Sued'&&ui.token()&&!$('#fit-issue'),'Verspätete Antwort beim Wechsel');
   await click('nav [data-go=finance]');
   await click('[data-fin=tab][data-key=Belege]');
   await wait('[data-fin=invoice]');
   check(all('[data-fin=invoice]').length===5&&!$('[data-fin=page]'),'Standortwechsel setzt Seitenauswahl zurück');
   await call('logout');auth('','Nord');location.replace('/');return
  }
  await wait(ready+'[data-tab=mail]');
  check($('.mail-dot')&&$('#club-content').innerText.includes('1 ungelesen'),'Ältere Antwort signalisiert');
  await click(ready+'[data-tab=mail]');await click('[data-move=unreadMail]');
  await wait('[data-move=allMail]');
  check(all('[data-thread]').length===1,'Nur ungelesen');
  await click('[data-thread]');await wait(ready+'[data-thread-back]');
  check(!$('.mail-dot')&&$('.mail-log').innerText.includes('Ältere Antwort'),'Lesebestätigung')
 }catch(e){error='Schritt '+(count+1)+' · '+e.message}
 await call('browser.result',{passed:count,error});
})();
