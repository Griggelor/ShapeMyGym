/* Nur mit --privacy. Die Datei wird an der Downloadgrenze im Arbeitsspeicher geprüft. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||window.testPrivacy||!(await ui.call('browser.ready')).isolated)return;
 window.testPrivacy=true;
 const $=q=>document.querySelector(q),ready='#root[aria-busy=false] ';
 const saved=window.fetch,save=ui.download,files=[];
 const app=(name,d={})=>ui.call('member.'+name,{version:1,...d});
 let error='',n=0,deletions=0,exports=0;
 window.addEventListener('error',()=>error='Skriptfehler');
 window.addEventListener('unhandledrejection',()=>error='Abgebrochene Anfrage');
 function check(ok,label){
   if(!ok||error)throw Error(error||label);
   if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Breite '+label);
   n++
 }
 async function wait(q){
  for(let i=0;i<320;i++){
    const el=$(q);
    if(el&&!el.disabled)return el;
    if(error||$('#fit-issue p'))throw Error(error||'Servermeldung '+q);
    await new Promise(r=>setTimeout(r,25))
  }
  throw Error('Zeitlimit '+q)
 }
 async function click(q){(await wait(q)).click()}
 try{
   if(location.pathname==='/'){
     const field=await wait('#login select');
     field.value='mitglied';field.dispatchEvent(new Event('change',{bubbles:true}));
     await click('#login button[type=submit]');
     return click('#member-app')
   }
   await wait(ready+'[data-move=privacy]');
   const log=(step,revision,d={})=>app('logWorkout',{step,revision,request_id:'pd-311-'+step,...d});
   const {id}=await log('start',0);
   await log('add',1,{id,kind:'strength',name:'Rücken',reps:8,grams:12000});
   await log('finish',2,{id,confirmed:true});
   const month=(await app('workout')).history[0].finished.slice(0,7);
   ui.download=(filename,text,mime)=>files.push({filename,data:JSON.parse(text),mime});
   window.fetch=async(path,opt)=>{
     const op=opt?.body&&JSON.parse(opt.body).op;
     if(op==='member.exportData')exports++;
     const result=await saved(path,opt);
     if(op==='member.deletion'&&++deletions===1){await result.json();throw Error('Testunterbrechung')}
     return result
   };
   await click('[data-move=privacy]');
   const form=await wait('#pd-selection');
   check($('#pd-selection button').disabled&&!form.querySelector('input:checked')&&
     $('#pd-count').textContent.startsWith('0'),'Bewusste Auswahl');
   check($('[value=bookings]').disabled&&!$('[value=contracts]').disabled&&
     $('#pd-filter').hidden,'Leere Bereiche und Monatsfilter');
   await click('[value=profile]');
   await click('[value=training]');
   form.elements.month.value=month;
   await click('#pd-selection button');
   check(!$('#pd-filter').hidden&&$('#pd-count').textContent.startsWith('2')&&
     $('#modal li')&&$('#modal').textContent.includes(month),'Auswahl prüfen');
   await click('#modal .pd-confirm [data-close]');
   check(!exports&&!files.length&&!$('#modal').open,'Abbruch ohne Export');
   await click('#pd-selection button');
   await click('#pd-download');
   await wait(ready+'#pd-selection');
   const file=files[0];
   check(exports===1&&file.filename==='ShapeMyGym-Daten.json'&&file.mime==='application/json;charset=utf-8'&&
     file.data.month===month&&file.data.data.profile.name==='Mara Neumann'&&
     file.data.data.training[0].entries[0].name==='Rücken'&&!file.data.data.contracts,'Dateiinhalt');
   await click('[value=profile]');
   await click('[value=training]');
   await click('[value=contracts]');
   await click('#pd-selection button');
   await click('#pd-download');
   await wait(ready+'#pd-selection');
   check(exports===2&&files[1].data.data.contracts.length===2&&!files[1].data.month&&
     !files[1].data.data.profile&&!JSON.stringify(sessionStorage).includes('Mara Neumann'),'Zweite, getrennte Auswahl');
   await click('#pd-delete');
   check($('#pd-send').disabled&&!$('#modal input').checked&&!deletions,'Bestätigung erforderlich');
   await click('#modal input');
   await click('#modal .pd-confirm [data-close]');
   check(!(await app('privacy')).request&&!deletions,'Antrag abbrechen');
   await click('#pd-delete');
   await click('#modal input');
   await click('#pd-send');
   await wait('[data-receipt=unknown]');
   check(deletions===1&&!$('[data-retry]')&&$('#modal').textContent.includes('Löschantrag'),'Verbindungsabbruch');
   await click('[data-check]');
   await wait('[data-receipt=confirmed]');
   await click('[data-finish]');
   const thread=await wait(ready+'.pd-request [data-thread]');
   check(deletions===1&&!$('#pd-delete')&&!sessionStorage.getItem('club-pending-v1')&&
     $('.pd-request').textContent.includes('Eingegangen')&&
     document.querySelectorAll('#pd-reviews .pd-area').length===7&&$('#pd-reviews').textContent.includes('Noch offen'),'Beleg und Status');
   thread.click();
   check((await wait(ready+'.mail-detail h2')).textContent.includes('Löschantrag')&&
      $('.mail-log').textContent.includes('persönlichen Daten'),'Gebundener Verlauf');
   await click('[data-thread-back]');
   await click(ready+'[data-tab=home]');
   await click(ready+'[data-move=privacy]');
   await wait(ready+'.pd-request [data-thread]');
   check((await app('inbox')).items.length===1&&!$('#pd-delete')&&!$('#pd-selection input:checked')&&
     (await app('home')).passes.length===2,'Stand und Vertrag erhalten');
   await ui.call('browser.result',{passed:n})
 }catch(e){await ui.call('browser.result',{passed:n,error:String(e).slice(0,120)})}
 finally{window.fetch=saved;ui.download=save}
})();
