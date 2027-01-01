/* Ausschließlich im flüchtigen Testserver. Keine nativen APIs vorausgesetzt. */
(()=>{
'use strict';
const by=s=>document.querySelector(s),wait=()=>new Promise(r=>setTimeout(r,25));
const stage=Number(sessionStorage.getItem('stage311')||0);
let passed=[0,8,18][stage],files=[],called=[],seq=0,problem='',block=false;
// Nur der Prüfrahmen hat einen Rückkanal und merkt sich den nächsten Teiltest.
const report=window.fetch.bind(window),testStore=sessionStorage;
if(!stage){
 const deny=key=>{called.push(key);throw Error('Offline-Zugriff auf '+key)};
 for(const key of ['sessionStorage','localStorage']){
   Object.defineProperty(window,key,{get:()=>deny(key),configurable:true})
 }
 window.fetch=()=>deny('fetch')
}
function test(condition,message){if(!condition)throw Error(message);passed++}
async function until(fn,label){
 for(let i=0;i<200;i++){if(fn())return;await wait()}
 throw Error(label)
}
async function click(selector){
 await until(()=>by(selector)&&!by(selector).disabled&&by('#root[aria-busy=false]'),selector);
 by(selector).click();await wait()
}
function answer(raw){
 const {id,op,body}=JSON.parse(raw);
 if(id<=seq||typeof body!=='object'||Array.isArray(body))problem='Nachrichtenformat';
 seq=id;called.push(op);
 let payload,status=200;
 if(op==='boot')payload={mode:'live',connected:false};
 else if(op==='signin'||op==='link'){
   if(op==='signin'&&(body.login!=='maratest'||body.password!=='synthetisch'||!body.label))problem='Formular';
   payload={connected:true,ttl:3600}
 }
 else if(op==='home'&&!block)payload=clubSample.home;
 else if(op==='message'){
   const pic=body.photo;
   if(body.topic!=='device'||body.version!==1||!body.request_id||!pic||
      pic.width!==240||pic.height!==320||pic.rgb.length!==307200||!pic.rgb.includes('_')||
      !/^[a-zA-Z0-9_-]+$/.test(pic.rgb)||raw.includes('original-314')||
      Object.keys(pic).sort().join(',')!=='height,rgb,width'||new TextEncoder().encode(raw).length>344064)
      problem='Mobiler Bildtransport';
   payload={version:1,id:311}
 }
 else if(op==='ticket')payload={qr:['01','10'],ttl:60};
 else if(op==='privacy')payload={version:1,site:'Nord',at:clubSample.home.at,counts:{profile:1,contracts:1,training:12,bookings:1},request:null};
 else if(op==='exportData')payload={version:1,part:body.part,more:false,counts:{profile:1},snapshot:'a'.repeat(64),site:'Nord',at:clubSample.home.at,data:{profile:{name:'Mara Test',email:'',birth:''}}};
 else if(op==='file'){files.push(body);payload={ok:true}}
 else if(op==='receipt')payload={device:'Interner Antwortfehler'};
 else {status=401;payload={error:'Sitzung beendet.'}}
 setTimeout(()=>window.shapemygymNativeResult(id,status,payload),8)
}
let systemPicker='';
if(stage===1){
 window.AndroidBridge={send:answer};
 window.GymCamera={takePhoto(){systemPicker='camera'},choosePhoto(){systemPicker='album'}}
}
if(stage===2)window.webkit={messageHandlers:{shapemygym:{postMessage:answer}}};
async function nativePhoto(){
 // Kein Zugriff auf reale Fotos oder Kameras.
 if(stage===2){
   const input=by('[data-camera]');
   if(input.getAttribute('capture')!=='environment')throw Error('Aufnahmerichtung');
   input.click=()=>{systemPicker='capture'};
   await click('[data-pic=camera]');
   if(systemPicker!=='capture')throw Error('Aufnahmeoption');
   return
 }
 const canvas=document.createElement('canvas');
 canvas.width=160;canvas.height=120;
 const jpeg=canvas.toDataURL('image/jpeg');
 await click('[data-pic=camera]');
 if(systemPicker!=='camera'||!by('#ch-form button.primary').disabled)throw Error('Android-Kamera');
 shapemygymNativeLifecycle('pause');shapemygymNativeLifecycle('resume');
 gymPhotoTaken(jpeg);
 await until(()=>by('.ch-picture:not([hidden]) img'),'Kameraausflug');
 if(!by('.ch-photo').textContent.includes('160 × 120'))throw Error('Vorschaumaß');
 await click('[data-pic=remove]');
 await click('[data-pic=choose]');
 if(systemPicker!=='album')throw Error('Android-Bildauswahl');
 gymPhotoTaken(null);
 if(!by('.ch-picture').hidden||by('#ch-form button.primary').disabled)throw Error('Abbruch');
 await click('[data-pic=camera]');
 await click('[data-assist=room]');
 gymPhotoTaken(jpeg);
 await click('[data-assist=equipment]');
 if(!by('.ch-picture').hidden||by('#ch-form button.primary').disabled)throw Error('Veraltete Bildantwort')
}
async function sendPilotPhoto(){
 // Ein sehr helles, hochkant aufgenommenes Testmotiv erzeugt viele "/" in normalem Base64.
 // URL-sichere RGB-Daten bleiben auch beim Serialisieren im mobilen Nachrichtenlimit.
 const steps=called.length;
 await click('[data-tab=help]');await click('[data-assist=equipment]');
 const form=by('#ch-form');
 form.elements.place.value='Ergometer 3';
 form.elements.issue.selectedIndex=2;
 const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
 canvas.width=480;canvas.height=640;
 ctx.fillStyle='white';ctx.fillRect(0,0,480,640);
 ctx.fillStyle='#175652';ctx.fillRect(24,12,120,80);
 if(stage===1){
   systemPicker='';
   await click('[data-pic=choose]');
   if(systemPicker!=='album')throw Error('Bildauswahl fehlt');
   gymPhotoTaken(canvas.toDataURL('image/jpeg'))
 }else{
   const file=new File([await new Promise(ok=>canvas.toBlob(ok,'image/png'))],'original-314.png',{type:'image/png'});
   const dt=new DataTransfer(),album=by('[data-album]');
   dt.items.add(file);album.files=dt.files;album.dispatchEvent(new Event('change'))
 }
 await until(()=>by('.ch-picture:not([hidden]) img'),'Albumvorschau fehlt');
 await click('#ch-form button.primary');
 const photo=by('.ch-review img'),consent=by('.ch-consent input');
 if(!photo||!consent||consent.checked||called.length!==steps)throw Error('Einreichen vor Bildfreigabe');
 consent.checked=true;await click('#club-form button.primary');
 await until(()=>by('#root[aria-busy=false] [data-screen=mail]'),'Keine Bestätigung');
 if(problem||called.slice(steps).join(',')!=='message,home')throw Error(problem||'Mobile API-Reihenfolge');
 await click('[data-tab=home]')
}
async function helpCheck(offline){
 const steps=called.length;
 await click('[data-tab=help]');
 if(!by('[data-screen=help]')||!by('.ch-note')||by('#club-ticket')||by('[data-move=issue]'))throw Error('Studiohilfe / Ausweisgrenze');
 const entry=by('#ch-form');
 if(entry.checkValidity()||document.documentElement.scrollWidth>innerWidth+1)throw Error('Pflichtfeld oder Überbreite');
 entry.elements.issue.selectedIndex=2;
 await click('#ch-form button.primary');
 const testModal=(topic,part)=>{
   const form=by('#club-form'),content=by('#modal');
   if(!content.open||content.querySelector('x-tag'))throw Error('Vorschau fehlt oder Klartext wird als HTML angezeigt');
   if(offline){
    if(!!content.querySelector('.ch-review img')!==(topic==='device'))throw Error('Offline-Bild bei falschem Entwurf');
    if(form||!content.textContent.includes(part)||!content.textContent.includes('sendet nichts'))throw Error('Offline-Vorschau');
   }else if(!form||form.elements.topic.value!==topic||!form.elements.body.value.includes(part)||
            !form.elements.body.value.includes('Stand der App')||form.elements.body.value.includes('V-'))
     throw Error('Nachrichtentwurf');
   if(!shapemygymNativeBack()||content.open)throw Error('Entwurf schließen')
 };
 testModal('other','Der Leser reagiert nicht.');
 await click('[data-assist=equipment]');
 const machine=by('#ch-form');
 machine.elements.issue.selectedIndex=1;
 machine.elements.place.value='   ';
 await click('#ch-form button.primary');
 if(machine.checkValidity()||by('#modal').open)throw Error('Leere Bezeichnung');
 machine.elements.place.value='Laufband 1';
 machine.elements.place.dispatchEvent(new Event('input'));
 machine.elements.details.value='Beim Start <x-tag>';
 if(offline){
   await click('[data-pic=demo]');
   if(!by('.ch-picture:not([hidden]) img'))throw Error('Beispielbild');
 }else{
   if(by('[data-pic=demo]'))throw Error('Beispielbild im Pilot');
   await nativePhoto()
 }
 await click('[data-assist=room]');
 const room=by('#ch-form');
 if(room.elements.place.value||room.elements.details.value||!room.querySelector('.ch-picture').hidden)throw Error('Getrennte Entwürfe');
 room.elements.place.value='Umkleide';
 room.elements.issue.selectedIndex=3;
 await click('#ch-form button.primary');
 testModal('complaint','Ein Schließfach klemmt.');
 await click('[data-assist=equipment]');
 if(by('#ch-form')!==machine||machine.elements.place.value!=='Laufband 1')throw Error('Geräteentwurf');
 await click('#ch-form button.primary');
 testModal('device','Beim Start <x-tag>');
 if(called.length!==steps||!shapemygymNativeBack()||!by('[data-screen=home]'))throw Error('Versand ohne Bestätigung oder falsche Rückkehr');
 await click('[data-move=help]');await click('[data-assist=equipment]');
 if(by('#ch-form').elements.place.value||!by('.ch-picture').hidden||!shapemygymNativeBack())throw Error('Entwurf nach Verlassen')
}

async function demo(){
 await until(()=>by('[data-tab=home]'),'Demo-Start');
 test(window.clubDemo&&by('h1').textContent.includes('Mara'),'Beispieldaten');
 await helpCheck(true);
 // Virtuelle monotone Uhr, ohne Schlafzeiten oder Gerätezugriff.
 let now=0;
 Object.defineProperty(performance,'now',{value:()=>now,configurable:true});
 const timer=k=>click('[data-ti='+k+']');
 await click('[data-move=interval]');
 await until(()=>by('[data-option=rounds]'),'Timer');
 await click('[data-ti=sport][data-index="1"]');
 for(const [key,value] of Object.entries({rounds:2,work:10,rest:5})){
   const select=by('[data-option='+key+']');
   select.value=String(value);select.dispatchEvent(new Event('change',{bubbles:true}))
 }
 if(by('.ti-banner h2').textContent!=='00:25')throw Error('Geplante Zeit');
 await timer('start');now+=3600;
 await until(()=>by('#ti-clock').textContent==='00:07','Aktivzeit');
 const clock=by('#ti-clock').getBoundingClientRect(),dial=by('.ti-dial').getBoundingClientRect();
 if(clock.top<dial.top||clock.bottom>dial.bottom||document.documentElement.scrollWidth>innerWidth+1)
   throw Error('Anzeige der Uhr');
 shapemygymNativeLifecycle('pause');now+=60000;shapemygymNativeLifecycle('resume');
 await click('[data-tab=home]');await click('[data-move=interval]');
 await until(()=>by('#ti-clock'),'Wiedereinstieg');
 if(by('#ti-clock').textContent!=='00:07'||!by('.ti-dial').textContent.includes('Angehalten'))
   throw Error('Hintergrundzeit');
 await timer('toggle');now+=6600;await timer('accept');
 now+=5100;await timer('next');now+=2400;
 await timer('stop');await timer('accept');
 if(by('.ti-banner h2').textContent!=='00:12'||!by('.ti-banner').textContent.includes('Laufband')||
    by('[data-ti=review]')||called.length)throw Error('Lokale Aktivzeit');
 await timer('reset');await click('#ti-reset');
 await timer('start');await timer('skip');await timer('skip');
 if(by('.ti-banner h2').textContent!=='00:00')throw Error('Ausgelassene Runde');
 delete performance.now;
 await click('[data-tab=courses]');test(by('[data-course]'),'Kurs');
 await click('[data-tab=mail]');test(by('[data-thread]'),'Postfach');
 await click('[data-tab=plan]');await click('[data-wk=stats]');
 await until(()=>by('#wk-exercise'),'Übungsvergleich');
 test(by('#wk-exercise').options.length===2,'Übungen');
 await click('[data-tab=pass]');test(!by('[data-move=issue]'),'Demo-Ausweis');
 test(shapemygymNativeBack()&&!!by('[data-move=privacy]'),'Zurück');
 await click('[data-move=privacy]');test(!by('#pd-delete')&&document.body.innerText.includes('Offline-Vorschau'),'Daten');
 const r=await clubNative.request('message',{});
 test(r.status===403&&!called.length,'Demo darf nichts schreiben')
}
async function bridge(){
 await until(()=>by('#direct-app'),'Start der App');
 test(!window.clubDemo&&!!by('#link-app'),'Beide Anmeldewege');
 const form=by('#direct-app');
 form.elements.login.value='maratest';form.elements.password.value='synthetisch';
 await click('#direct-app button');
 await until(()=>by('[data-tab=home]'),'Startseite');
 test(!form.elements.password.value&&!problem&&called.join(',')==='boot,signin,home','Kennwort und Reihenfolge');
 test(!sessionStorage.getItem('device')&&ui.token()==='connected','Keine Browserkennung');
 await click('[data-tab=pass]');await click('[data-move=issue]');
 await until(()=>by('#club-ticket svg[role=img]'),'Ausweis fehlt');
 window.shapemygymNativeLifecycle('pause');test(!by('#club-ticket svg[role=img]'),'Ausweis im Hintergrund');
 window.shapemygymNativeLifecycle('resume');test(shapemygymNativeBack()&&!shapemygymNativeBack(),'Zurück zur Startseite');
 await click('[data-tab=pass]');await click('[data-move=issue]');
 await until(()=>by('#club-ticket svg[role=img]'),'Ausweis vor Studiohilfe');
 await helpCheck(false);
 await sendPilotPhoto();
 await click('[data-move=privacy]');await click('#pd-selection [value=profile]');
 await click('#pd-selection button');await click('#pd-download');
 await until(()=>files.length===1,'Datenexport');
 test(files[0].kind==='json'&&JSON.parse(files[0].text).data.profile.name==='Mara Test','Auswahl übergeben');
 await ui.download('Test.ics','BEGIN:VCALENDAR','text/calendar');
 test(files[1].kind==='ics','Kalender übergeben');
 let rejected=false;try{await clubNative.request('receipt',{})}catch{rejected=true}
 test(rejected,'Ungültige Geräteantwort');
 rejected=false;try{await clubNative.request('ops.view',{})}catch{rejected=true}
 test(rejected&&!called.includes('ops.view'),'Kein Managerzugriff');
 block=true;await click('[data-move=refresh]');await until(()=>by('#direct-app'),'Neuanmeldung');
 test(!ui.token()&&!problem&&!by('#pd-selection')&&document.documentElement.scrollWidth<=innerWidth,'Abgelaufene Sitzung')
}
async function result(error){
 return report('/api',{method:'POST',headers:{'X-Start':location.hash.slice(1),'Content-Type':'application/json'},
 body:JSON.stringify({op:'browser.result',passed,error})})
}
window.addEventListener('DOMContentLoaded',async()=>{
 try{
   if(stage)await bridge();else await demo();
   if(stage===2)return await result('');
   testStore.setItem('stage311',String(stage+1));location.reload()
 }catch(err){await result('Abschnitt '+stage+' · '+err.message)}
})
})();
