/* Ausschließlich für den lokalen Wegwerftest --device. */
(async()=>{
'use strict';
const $=q=>document.querySelector(q);
const mobile=!!document.body.dataset.mobile;
let n=mobile?Number(sessionStorage.getItem('probe-step')||3):0;
let error='';
window.addEventListener('error',()=>error='Skriptfehler');
window.addEventListener('unhandledrejection',()=>error='Abgebrochene Anfrage');
function check(ok,label){
 if(!ok||error)throw Error(error||label);
 if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Breite '+label);
 if(mobile)sessionStorage.setItem('probe-step',String(++n));else n++
}
async function wait(q){
 for(let i=0;i<300;i++){
  const el=$(q);
  if(el&&!el.disabled)return el;
  if(error||$('#fit-issue p'))throw Error(error||'Servermeldung '+q);
  await new Promise(r=>setTimeout(r,25))
 }
 throw Error('Zeitlimit '+q)
}
async function click(q){(await wait(q)).click()}
async function report(error){
 const body={passed:n,error};
 if(!mobile)return ui.call('browser.result',body);
 await fetch('/v1/home',{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({browserResult:body})})
}
try{
 if(!mobile){
   if(!(await ui.call('browser.ready')).isolated)return;
   const field=await wait('#login select');
   field.value='mitglied';field.dispatchEvent(new Event('change',{bubbles:true}));
   await click('#login button[type=submit]');
   await click('[data-act=devices]');
   check(await wait('#pair-form'),'Portal');
   await click('#pair-form button[type=submit]');
   const link=await wait('.pair-card a');
   check(link.origin!==location.origin&&!link.hash&&!link.search,'Eigener Ursprung');
   check($('.pair-card strong').textContent.trim().length===11,'Codeanzeige');
   return location.replace(link.href)
 }
 if(!ui.token()&&n===3){
   const f=await wait('#link-app');
   check(!sessionStorage.getItem('launch')&&!sessionStorage.getItem('token'),'Ohne Anmeldung der Verwaltung');
   f.elements.code.value='__PAIR_CODE__';
   check(f.checkValidity(),'Codeformat');
   return click('#link-app button')
 }
 if(n===11){
   check(await wait('#link-app')&&!ui.token(),'Abmeldung');
   return report('')
 }
 const ready='#root[aria-busy=false] ';
 check(await wait(ready+'.club-hero')&&!$('a[href="/"]')&&ui.token(),'Start');
 await click('[data-tab=courses]');
 check(await wait('[data-screen=courses]'),'Kurse');
 await click('[data-tab=plan]');
 check(await wait('[data-wk]'),'Training');
 await click('[data-tab=mail]');
 check(await wait('[data-move=compose]'),'Postfach');
 // Die per Code verbundene mobile Browser-App muss das Bild über /v1 wieder lesen können.
 await click(ready+'[data-tab=help]');
 await click(ready+'[data-assist=equipment]');
 const hint=await wait('#ch-form');
 hint.elements.place.value='Rad 4';hint.elements.issue.selectedIndex=1;
 const art=document.createElement('canvas'),album=hint.querySelector('[data-album]');
 art.width=640;art.height=480;
 const ctx=art.getContext('2d');
 ctx.fillStyle='white';ctx.fillRect(0,0,640,480);
 ctx.fillStyle='#094c3b';ctx.fillRect(10,25,160,40);
 const dt=new DataTransfer();
 dt.items.add(new File([await new Promise(ok=>art.toBlob(ok,'image/jpeg'))],'probe.jpg',{type:'image/jpeg'}));
 album.files=dt.files;album.dispatchEvent(new Event('change'));
 await wait('.ch-picture:not([hidden]) img');
 await click('#ch-form button.primary');
 const agree=await wait('.ch-consent input');
 if(agree.checked||!agree.required)throw Error('Bildfreigabe');
 agree.checked=true;
 await click('#club-form button.primary');
 await click(ready+'[data-thread]');
 await click(ready+'.mail-photo');
 const image=await wait(ready+'.mail-picture img');
 await image.decode();
 if(image.naturalWidth!==320||image.naturalHeight!==240||!image.src.startsWith('data:image/png;base64,'))
   throw Error('Mobile Bildantwort');
 await click(ready+'[data-tab=pass]');
 check(await wait('#club-ticket'),'Ausweis');
 await click('[data-move=refresh]');
 check(await wait(ready+'[data-screen=pass]'),'Aktualisierung');
 return click('[data-move=logout]')
}catch(e){await report(String(e).slice(0,100))}
})();
