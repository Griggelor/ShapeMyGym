(()=>{
'use strict';
window.modules={};
const $=id=>document.getElementById(id);
const mobile=document.body.dataset.mobile==="1";
const native=window.clubNative,storage=native?.store||sessionStorage;
const [fragment,fromSim,simView,caseID]=location.hash.slice(1).split('~');
const launch=mobile?"":fragment||storage.getItem('launch')||'';
if(!mobile&&location.hash){storage.clear();if(fromSim)storage.setItem('fromSim',fromSim);if(['mahnwesen','faelle','betrieb','posteingang','geraete','kalender','kennzahlen','analyse'].includes(simView))storage.setItem('simView',simView);if(simView==='faelle'&&/^[1-9][0-9]{0,14}$/.test(caseID))storage.setItem('simCase',caseID);storage.setItem('launch',launch);history.replaceState(null,'','/')}
let key=storage.getItem(mobile?'device':'token')||'',site=storage.getItem('site')||'Nord',timer;
const esc=v=>String(v??'').replace(/[<>"'&]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const money=v=>(Number(v||0)/100).toLocaleString('de-DE',{style:'currency',currency:'EUR'});
const day=v=>v?String(v).slice(0,10).split('-').reverse().join('.'):'—';
const badge=(label,k='neutral')=>`<span class="badge ${k}">${esc(label)}</span>`;
const form=f=>Object.fromEntries(new FormData(f));
const close=()=>{if($('modal').open)$('modal').close();$('root').after($('toast'));$('modal').innerHTML=''};
function dialog(title,html){
 const m=$('modal');if(m.open)m.close();$('root').after($('toast'));
 m.innerHTML=`<div class="row between modal-top"><h2 id="modal-title">${esc(title)}</h2><button class="ghost" type="button" data-close aria-label="Schließen">×</button></div><div class="modal-inner">${html}</div>`;
 m.setAttribute('aria-labelledby','modal-title');
 m.showModal();m.scrollTop=0;return m
}
function toast(v,e=false){
 const el=$('toast');if(!el)return;
 if($('modal').open)$('modal').append(el);else $('root').after(el);
 el.textContent=v;el.hidden=false;el.className='toast'+(e?' error':'');
 clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,e?6500:3500)
}
$('modal').addEventListener('cancel',()=>{$('root').after($('toast'))});
function download(filename,text,mime='text/csv;charset=utf-8'){
 if(native)return native.share(filename.endsWith('.ics')?'ics':'json',text);
 const link=document.createElement('a'),url=URL.createObjectURL(new Blob([text],{type:mime}));
 link.href=url;link.download=filename;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),4000)
}
function auth(t,loc){if(t!==key)storage.removeItem('club-pending-v1');key=t;site=loc;if(!mobile)storage.setItem('site',site);storage.setItem(mobile?'device':'token',t)}
const support=result=>result.logged===false?'Diagnose konnte nicht gespeichert werden. Schreibrechte und Speicherplatz prüfen.':
 (/^SMG-[A-F0-9]{12}$/.test(result.ref)?'Support-ID '+result.ref:'');
function clearIssue(){
 const note=$('fit-issue');if(!note)return;
 if(note.control) {
  note.control.removeAttribute('aria-invalid');
  if(note.previous)note.control.setAttribute('aria-describedby',note.previous);
  else note.control.removeAttribute('aria-describedby');
 }
 note.remove();
}
function issue(result,op='',control=null){
 clearIssue();
 const modal=$('modal').open;
 const area=modal?document.querySelector('#modal .modal-inner'):$('login')||$('view')||$('root');
 if(!area)return;
 const field=result.field==='amount'&&op.startsWith('finance.')?'eur':result.field;
 if(!control&&field){
   if(op==='studio.import')control=$('csvfile');
   else if(op==='access.import'||op==='access.preview')control=$('acc-content');
   else if(op==='access.kapri')control=$('acc-kapri-input');
   else if(op==='access.scan')control=$('acc-manual')?.elements.code;
   else control=Array.from(area.querySelectorAll('input,textarea,select')).find(e=>e.name===field&&e.getClientRects().length);
 }
 const note=document.createElement('div');
 note.className='fit-issue';note.id='fit-issue';note.setAttribute('role','alert');note.tabIndex=-1;
 const title=result.title||(control?'Bitte die Eingabe prüfen':result.code==='SESSION'?'Erneut anmelden':'Vorgang prüfen');
 note.innerHTML='<span class="issue-icon" aria-hidden="true">!</span><div><strong>'+esc(title)+'</strong><p id="issue-help">'+esc(result.error)+'</p><small></small></div><button type="button" class="ghost" aria-label="Hinweis schließen">×</button>';
 note.querySelector('small').textContent=support(result);
 note.querySelector('button').onclick=()=>{clearIssue();if(control)control.focus()};
 if(control&&area.contains(control)){
    note.control=control;note.previous=control.getAttribute('aria-describedby');
    control.setAttribute('aria-invalid','true');control.setAttribute('aria-describedby',((note.previous||'')+' issue-help').trim());
    const holder=control.closest('label')||control;
    holder.after(note);
    if(control.type!=='file')control.focus({preventScroll:true});
 }else{area.prepend(note);note.focus({preventScroll:true})}
 note.scrollIntoView({block:'nearest'});
 return note
}
document.addEventListener('input',e=>{if($('fit-issue')?.control===e.target)clearIssue()});
document.addEventListener('submit',()=>clearIssue(),true);
let offline=false;
const post=(op,data={},signal)=>{
 if(mobile){
   if(op==='client.report')return Promise.resolve({ok:false});
   const route={'access.issue':'ticket','devices.activate':'link','devices.signin':'signin',logout:'logout'}[op]||
     (op.startsWith('member.')?op.slice(7):'');
   if(!route)throw Error('Aufruf nicht verfügbar');
   if(native)return native.request(route,data,signal);
   const headers={'Content-Type':'application/json'};
   if(key)headers['X-Device']=key;
   return fetch('/v1/'+route,{method:'POST',signal,headers,body:JSON.stringify(data),credentials:'omit',redirect:'error'})
 }
 const status=op==='link.status';
 const headers={'X-Start':launch,'Content-Type':'application/json'};
 if(!status)headers['X-Session']=key;
 return fetch('/api/v1',{method:'POST',signal,headers,redirect:'error',body:JSON.stringify(status?{op}:{...data,op,_site:site})})
};
function browserIssue(code,message,control=null,script,line){
 const note=issue({error:message},'',control);
 if(!launch||!note)return;
 // Never send the error object, URL, stack, form values or device identifiers.
 post('client.report',{code,field:control?.name||undefined,script,line}).then(r=>r.ok?r.json():null).then(r=>{
   if(r&&note.isConnected)note.querySelector('small').textContent=support(r);
 }).catch(()=>{});
}
function caught(error){
 if(!error?.handled)browserIssue('UI_PROMISE','Die Anzeige konnte nicht aktualisiert werden. Bitte vor einem neuen Versuch den letzten Stand prüfen und die Seite neu laden.')
}
window.addEventListener('error',e=>{
 const script=['recovery.js','member.js','devices.js','workout.js','mail39.js','main.js','shell.js','finance.js','ai.js','access.js','incidents.js','operations.js'].find(s=>e.filename===location.origin+'/static/'+s);
 browserIssue('UI_SCRIPT','Die Ansicht konnte nicht vollständig geladen werden. Seite neu laden und bei erneutem Fehler den Selbsttest ausführen.',null,script,script?e.lineno:undefined)
});
window.addEventListener('unhandledrejection',e=>{e.preventDefault();caught(e.reason)});
let validating=false;
document.addEventListener('invalid',e=>{
 const c=e.target;if(!c.validity)return;e.preventDefault();
 if(validating)return;validating=true;queueMicrotask(()=>validating=false);
 const v=c.validity;
 let code='FORM_FORMAT',msg='Bitte das angegebene Format verwenden.';
 if(v.badInput)msg=c.type==='number'?'Bitte eine Zahl eingeben.':'Bitte das Datum und die Uhrzeit vollständig angeben.';
 else if(v.valueMissing){code='FORM_REQUIRED';msg=c.type==='checkbox'?'Bitte die Bestätigung aktivieren.':c.type==='file'?'Bitte eine Datei auswählen.':'Dieses Feld ist erforderlich. Bitte die Angabe ergänzen.'}
 else if(c.type==='email')msg='Bitte eine vollständige E-Mail-Adresse eingeben, zum Beispiel name@example.invalid.';
 else if(v.tooShort||v.tooLong){code='FORM_LENGTH';msg=v.tooShort?'Bitte mindestens '+c.minLength+' Zeichen eingeben.':'Bitte höchstens '+c.maxLength+' Zeichen verwenden.'}
 else if(v.rangeUnderflow||v.rangeOverflow){code='FORM_RANGE';msg=v.rangeUnderflow?'Der kleinste mögliche Wert ist '+c.min+'.':'Der größte mögliche Wert ist '+c.max+'.'}
 else if(v.stepMismatch)msg=c.step==='0.01'?'Bitte höchstens zwei Nachkommastellen eingeben, zum Beispiel 34,90.':'Bitte eine ganze Zahl eingeben.';
 browserIssue(code,msg,c)
},true);
async function readCSV(input,limit){
 const f=input.files[0];if(!f)return null;
 if(!f.size||f.size>limit){browserIssue('FILE_SIZE','Bitte eine nicht leere CSV-Datei mit maximal '+limit/1000+' kB auswählen.',input);return null}
 let bytes;
 try{bytes=await f.arrayBuffer()}catch{browserIssue('FILE_READ','Datei nicht lesbar. Bitte eine lokale Kopie auswählen und die Zugriffsrechte prüfen.',input);return null}
 try{
   const text=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
   if(text.includes('\0'))throw Error();
   return text
 }catch{browserIssue('FILE_ENCODING','Die Datei ist kein lesbarer UTF-8-Text. Beim Speichern „CSV UTF-8“ und Semikolon als Trennzeichen auswählen.',input);return null}
}
function handled(message){
 const err=new Error(message);err.handled=true;return err
}
async function call(op,data={},valid=()=>true){
 const started=key,loc=site;
 const current=()=>started===key&&loc===site&&valid();
 let response,result;
 const member=op.startsWith('member.');
 const controller=member?new AbortController():null;
 const timeout=member?setTimeout(()=>controller.abort(),20000):null;
 try{
   response=await post(op,data,controller?.signal);
   result=await response.json();
   if(!result||typeof result!=='object'||Array.isArray(result))throw Error();
   if(response.ok&&member&&data.request_id&&op!=='member.receipt'&&
      (result.version!==1||!Number.isSafeInteger(result.id)))throw Error();
 }catch{
   if(!current())throw handled("Ansicht gewechselt");
   if(member&&data.request_id){
     const err=handled('Rückmeldung fehlt');err.uncertain=true;throw err
   }
   const message=(response?'Die Antwort des Studios ist unvollständig.':'Der lokale Dienst ist nicht erreichbar. Bitte das Startfenster prüfen.')+' Vor einer Wiederholung den letzten Stand prüfen. Zahlungen nicht doppelt auslösen.';
   if(response)browserIssue('UI_REPLY',message);
   else {offline=true;issue({title:'Verbindung unterbrochen',error:message})}
   throw handled(message)
 }finally{clearTimeout(timeout)}
 if(!current())throw handled("Ansicht gewechselt");
 if(offline&&response.ok){
    offline=false;
    post('client.report',{code:'UI_OFFLINE'}).catch(()=>{offline=true});
 }
 if(!response.ok){
    if(response.status===401&&op!=='link.status'&&op!=='info'){
      auth('','Nord');close();$('root').textContent='';
      await window.fitLogin();
    }
    const err=handled(result.error);
    err.status=response.status;
    err.uncertain=response.status>=500||response.status===408;
    issue(result,op);throw err
 }
 clearIssue();
 return result
}
function explanation(e){
 const hints={
  BEGIN:'Der Dienst hat die Anfrage angenommen.',
  ROLLBACK:'Die laufende Datenbankänderung wurde zurückgenommen.',
  ROLLBACK_FAILED:'Der Rückweg ist fehlgeschlagen. Datenbestand prüfen und keine weitere Buchung auslösen.',
  COMMIT:'Diese Datenbanktransaktion ist abgeschlossen.',
  HANDLED:'Die Antwort wurde erstellt. Der fachliche Hinweis bleibt bestehen.',
  OK:'Der Schritt ist abgeschlossen.',
  REPLY_LOST:'Verbindung beim Antworten abgebrochen. Vor einem neuen Versuch den gespeicherten Stand prüfen.',
  BUDGET_RESERVED:'Ein Modellaufruf wurde im lokalen Budget vorgemerkt.',
  MEMBER_EMAIL:'Bitte die E-Mail-Adresse und bei CSV die Spaltenfolge prüfen.',
  MEMBER_BIRTH:'Geburtstag auf Kalenderdatum und Format JJJJ-MM-TT prüfen.',
  PAYMENT_UNKNOWN:'Zahlungsstatus zuerst abgleichen. Keinen weiteren Einzug starten.',
  MODEL_REFUSED:'Prüfen, ob der lokale Modellserver am eingestellten Port läuft.',
  MODEL_TIMEOUT:'Die Wartezeit für das lokale Modell wurde überschritten.',
  CONTACT_MISSING:'Die Freigabe wurde erteilt. Der Türkontakt hat die Öffnung nicht bestätigt.',
  QR_USED:'Der Einmalcode wurde bereits benutzt.',
  SLOW:'Der lokale Vorgang hat länger als 1,5 Sekunden gedauert.',
  DB_BUSY:'Eine andere Verbindung belegt den Datenbestand.',
  START_BUSY:'Der Datenbestand ist bereits geöffnet oder wird wiederhergestellt.',
  UI_OFFLINE:'Die Verbindung zum lokalen Dienst war unterbrochen und ist jetzt wieder erreichbar.'
 };
 if(hints[e.code])return hints[e.code];
 if(e.code.startsWith('REPORT_'))return 'Die betroffene Zeile mit der CSV-Vorlage für Firmenfitness vergleichen.';
 if(e.code.startsWith('KAPRI_'))return 'Die Gerätefelder mit der Kapri-Testnachricht für den aktiven Standort vergleichen.';
 if(e.code.startsWith('JSON_'))return 'Kodierung, Feldnamen und JSON-Syntax prüfen.';
 if(e.code.startsWith('MODEL_'))return 'Die Konfiguration und Werkzeugwahl des lokalen Modells prüfen.';
 if(e.code.startsWith('MOLLIE_'))return 'Auftrag im Testprofil prüfen. Keinen automatischen Neuversuch starten.';
 if(e.code.startsWith('MCP_'))return 'Werkzeugfreigabe und Nachricht des lokalen MCP-Clients prüfen.';
 if(e.level==='ERROR')return 'Den letzten Stand prüfen und den Ablauf anhand der Support-ID auswerten.';
 return ''
}
async function diagnostics(){
 dialog('Technische Diagnose',`<div class="stack">
  <p class="muted">Nur technische Ereignisse beider Studios. Eingaben, Konten und Belege bleiben außerhalb des Berichts.</p>
  <form class="stack" id="diag-form">
   <div class="diag-search"><label>Support-ID (optional)<input autocomplete="off" name="ref" maxlength="16" placeholder="SMG-0123456789AB"></label><button class="primary" type="submit">Suchen</button></div>
   <div class="row between"><label class="check"><input name="issues" type="checkbox" checked> Nur Hinweise und Fehler</label><button type="button" id="diag-export">JSON speichern</button></div>
  </form>
  <small class="muted" id="diag-summary" role="status">Diagnose wird geladen …</small>
  <div id="diag-log"></div>
  <p class="small muted">Bei Eingabe einer Support-ID wird der komplette Ablauf dieses Vorgangs gezeigt. Die Datei wird nur lokal gespeichert. Sie enthält technische Zeitangaben und ist für den Support bestimmt.</p>
 </div>`);
 const f=$('diag-form'),list=$('diag-log'),summary=$('diag-summary'),save=$('diag-export');
 async function load(saveFile=false){
   const ref=f.elements.ref.value.trim().toUpperCase();
   f.elements.ref.value=ref;
   if(ref)f.elements.issues.checked=false;
   for(const c of f.elements)c.disabled=true;save.disabled=true;
   try{
    const r=await call('diagnostics',{ref,issues:!ref&&f.elements.issues.checked,export:saveFile});
    if(!f.isConnected)return;
    if(!r.available){list.textContent='';summary.textContent='Diagnosespeicher nicht verfügbar. Freien Platz und Schreibrechte im Datenordner prüfen.';return}
    if(saveFile&&r.events.length){
      download('ShapeMyGym-Diagnose'+(ref?'-'+ref:'')+'.json',JSON.stringify(r,null,2),'application/json;charset=utf-8');
      toast(r.events.length+' Ereignisse für den Download vorbereitet.'+(r.truncated?' Weitere Treffer sind im Export nicht enthalten.':''));return
    }
    summary.textContent='Version '+r.version+' · bis zu 60 Einträge sichtbar, 500 im Export · Aufbewahrung bis zu '+r.keep_days+' Tage / '+r.max_rows.toLocaleString('de-DE')+' Einträge'+(r.truncated?' · Weitere Treffer vorhanden':'')+(r.skipped?' · Unlesbare Einträge übersprungen · '+r.skipped:'');
    if(ref)r.events.reverse();
    list.innerHTML=r.events.map(e=>`<details class="diag-event" ${ref&&e.level!=="INFO"?"open":""}><summary>
      ${badge(({WARN:'Hinweis',INFO:'Info',ERROR:'Fehler'})[e.level],e.level==='ERROR'?'bad':e.level==='WARN'?'warn':'neutral')}
      <span><b>${esc(e.code)}</b> · ${esc(e.op)}<small>${esc(new Date(e.utc).toLocaleString('de-DE'))} · ${esc(e.ref)}</small></span></summary>
      ${explanation(e)?`<div class="diag-help">${esc(explanation(e))}</div>`:''}
      <p>${esc(e.component)} / ${esc(e.step)} · ${e.ms} ms${e.script?' · '+esc(e.script):''}${e.status?' · HTTP '+e.status:''}${e.field?' · Feld '+esc(e.field):''}${e.line?' · Zeile '+e.line:''}</p>
      ${e.exception?`<p>${esc(e.exception)} ${esc((e.frames||[]).join(' → '))}</p>`:''}
      ${ref?'':`<button class="sm" type="button" data-trace="${esc(e.ref)}">Ablauf anzeigen</button>`}</details>`).join('')||'<p class="notice">Keine passenden Ereignisse gefunden. Bei Bedarf die Filter ändern.</p>';
   }catch(e){caught(e)}
   finally{for(const c of f.elements)c.disabled=false;save.disabled=!list.querySelector('details');f.elements.issues.disabled=!!f.elements.ref.value.trim()}
 }
 list.onclick=e=>{if(e.target.dataset.trace){f.elements.ref.value=e.target.dataset.trace;load()}};
 f.onsubmit=e=>{e.preventDefault();load()};
 f.elements.issues.onchange=()=>load();
 f.elements.ref.oninput=()=>{f.elements.issues.disabled=!!f.elements.ref.value.trim();save.disabled=false};
 save.onclick=()=>load(true);
 await load()
}
const iconPaths={
 user:'M5 21v-2a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v2 M16 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
 check:'M4 13l5 5L20 6',
 home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 members:'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M12.5 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M17 4a4 4 0 0 1 0 7 M22 21v-2a5 5 0 0 0-4-5',
 contracts:'M6 3h9l4 4v14H5V3h1 M14 3v6h5 M9 13h6 M9 17h4',
 access:'M3 4h7v6H3z M14 4h7v6h-7z M3 14h7v7H3z M14 14v4h7v3 M18 14h3 M14 21h1',
 operations:'M14 5.2a5 5 0 0 0-5.8 6.3L3 16.7a2.8 2.8 0 0 0 4 4l5.2-5.2a5 5 0 0 0 6.3-5.8l-3.1 3.1-4.5-4.5L14 5.2ZM18 3l3 3',
 envelope:'M3 5h18v14H3z M3 6l9 7 9-7',
 equipment:'M2 9v6M5 6v12M8 8v8M16 8v8M19 6v12M22 9v6M8 12h8',
 statistics:'M4 20h17M5 15v2M10 10v7M15 5v12M20 3v14',
 incidents:'M12 2L21 6V12C21 17 16 21 12 22C8 21 3 17 3 12V6Z M12 7V12 M12 16v.2',
 finance:'M3 5h18v14H3z M3 10h18 M6 15h4',
 partners:'M8 8a4 4 0 0 1 8 0v8a4 4 0 1 1-8 0v-3 M4 10h7 M19 15h3 M19 11h3',
 ai:'M11 3c1 6 3 8 9 9-6 1-8 3-9 9-1-6-3-8-9-9 6-1 8-3 9-9z M19 2v5 M16.5 4.5h5',
 tasks:'M3 6l2 2 4-5 M12 6h9 M3 16l2 2 4-5 M12 16h9',
 courses:'M3 5h18v16H3z M3 10h18 M7 3v4 M17 3v4 M8 14h2 M14 14h2 M8 17h2',
 settings:'M3 7h3 M10 7h11 M3 17h10 M17 17h4 M10 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M17 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
 logout:'M10 4H4v16h6 M14 7l5 5-5 5 M8 12h11',menu:'M3 5h18 M3 12h18 M3 19h18',chev:'M9 5l7 7-7 7',
 shop:'M4 8h16l1 13H3z M8 9V6a4 4 0 0 1 8 0v3',plus:'M4 12h16 M12 4v16',
 refresh:'M20 6v5h-5 M4 18v-5h5 M19 9a8 8 0 0 0-14-2 M5 15a8 8 0 0 0 14 2',
};
const icon=name=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${iconPaths[name]||iconPaths.home}"/></svg>`;
// Das Betreiberprofil ist standortgebunden. Dateiinhalte gelangen nie direkt ins DOM.
const gymLockup="<svg class=\"smg-lockup\" viewBox=\"0 45 3200 620\" role=\"img\" aria-label=\"ShapeMyGym\"><g transform=\"translate(6 7) scale(.93)\"><path fill=\"var(--eagle-accent, #5cf5bd)\" fill-rule=\"evenodd\" d=\"M143 155 A276 276 0 0 1 591 416 C588 182 354 58 164 190Z M50 331 C5 527 164 669 327 658 Q462 649 548 533 C358 731 40 581 78 352Z\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" d=\"M370 409 C431 370 451 397 469 412 Q478 375 438 362 C413 341 378 350 339 372 L311 362 L324 378 C246 344 122 163 113 92 Q79 136 120 217 Q87 188 57 124 Q34 185 105 251 Q74 239 22 183 Q13 244 92 286 Q49 280 19 252 Q22 303 104 326 L48 315 Q64 351 139 362 L91 360 Q115 395 190 400 L146 409 Q179 437 255 440 C225 464 176 468 129 471 Q128 497 171 493 L121 506 Q131 534 178 515 L136 542 Q156 565 196 535 L165 566 Q190 587 222 549 L211 582 Q243 593 265 544 L265 578 Q297 578 296 501 Q328 494 350 471 L327 500 Q391 530 452 532 L422 509 Q478 538 514 522 L481 501 Q551 528 579 503 L540 485 Q601 502 634 464 L587 466 Q648 445 671 385 C579 457 436 437 370 409Z M392 365 L424 367 Q411 381 392 365Z\"/></g><path fill=\"currentColor\" fill-rule=\"evenodd\" d=\"M941 194 L823 194 Q735 194 722 281 Q713 345 777 362 L836 377 Q857 382 855 399 Q851 428 819 428 L694 428 L684 494 L811 494 Q908 494 921 401 Q930 339 867 320 L808 304 Q786 298 789 281 Q792 259 819 259 L931 259 Z M970 194 L1038 194 L1024 288 Q1050 261 1092 261 Q1161 261 1148 346 L1127 494 L1059 494 L1079 354 Q1084 322 1056 322 Q1019 322 1012 368 L994 494 L926 494 Z M1320 267 L1387 267 L1354 494 L1288 494 L1291 473 Q1268 499 1231 499 Q1144 499 1162 380 Q1179 261 1267 261 Q1303 261 1317 288 Z M1230 380 Q1221 439 1258 439 Q1296 439 1305 380 Q1313 321 1275 321 Q1238 321 1230 380 Z M1413 267 L1479 267 L1476 288 Q1503 261 1540 261 Q1624 261 1607 380 Q1589 499 1501 499 Q1466 499 1451 475 L1438 566 L1370 566 Z M1464 380 Q1455 439 1493 439 Q1530 439 1539 380 Q1547 321 1510 321 Q1472 321 1464 380 Z M1825 402 L1687 402 Q1685 442 1737 442 Q1772 442 1810 429 L1802 485 Q1764 499 1721 499 Q1606 499 1623 381 Q1641 261 1749 261 Q1849 261 1834 366 Q1831 387 1825 402 Z M1694 356 L1770 356 Q1773 315 1739 315 Q1705 315 1694 356 Z\"/><path fill=\"var(--eagle-accent, #5cf5bd)\" fill-rule=\"evenodd\" d=\"M1843 494 L1887 194 L1958 194 L2005 343 L2095 194 L2166 194 L2122 494 L2053 494 L2077 329 L2011 439 L1970 439 L1936 329 L1912 494 Z M2168 267 L2242 267 L2260 404 L2320 267 L2391 267 L2277 497 Q2243 566 2180 566 L2140 566 L2148 507 L2180 507 Q2200 507 2214 484 Z\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" d=\"M2631 195 L2537 195 Q2404 195 2382 346 Q2361 495 2492 495 L2596 495 L2621 321 L2506 321 L2497 382 L2541 382 L2534 430 L2503 430 Q2443 430 2455 346 Q2468 260 2532 260 L2622 260 Z M2644 267 L2718 267 L2736 404 L2796 267 L2867 267 L2753 497 Q2719 566 2656 566 L2616 566 L2624 507 L2656 507 Q2676 507 2690 484 Z M2879 267 L2944 267 L2941 288 Q2966 261 3003 261 Q3045 261 3053 292 Q3085 261 3122 261 Q3180 261 3168 342 L3146 494 L3078 494 L3099 351 Q3103 322 3081 322 Q3055 322 3050 359 L3030 494 L2962 494 L2983 351 Q2987 322 2965 322 Q2939 322 2934 359 L2914 494 L2846 494 Z\"/></svg>";
const gymSymbol="<svg aria-hidden=\"true\" viewBox=\"0 0 700 700\"><rect width=\"700\" height=\"700\" rx=\"144\" fill=\"#082e36\"/><g transform=\"translate(48 22) scale(.875)\"><path fill=\"#5cf5bd\" fill-rule=\"evenodd\" d=\"M143 155 A276 276 0 0 1 591 416 C588 182 354 58 164 190Z M50 331 C5 527 164 669 327 658 Q462 649 548 533 C358 731 40 581 78 352Z\"/><path fill=\"#ffffff\" fill-rule=\"evenodd\" d=\"M370 409 C431 370 451 397 469 412 Q478 375 438 362 C413 341 378 350 339 372 L311 362 L324 378 C246 344 122 163 113 92 Q79 136 120 217 Q87 188 57 124 Q34 185 105 251 Q74 239 22 183 Q13 244 92 286 Q49 280 19 252 Q22 303 104 326 L48 315 Q64 351 139 362 L91 360 Q115 395 190 400 L146 409 Q179 437 255 440 C225 464 176 468 129 471 Q128 497 171 493 L121 506 Q131 534 178 515 L136 542 Q156 565 196 535 L165 566 Q190 587 222 549 L211 582 Q243 593 265 544 L265 578 Q297 578 296 501 Q328 494 350 471 L327 500 Q391 530 452 532 L422 509 Q478 538 514 522 L481 501 Q551 528 579 503 L540 485 Q601 502 634 464 L587 466 Q648 445 671 385 C579 457 436 437 370 409Z M392 365 L424 367 Q411 381 392 365Z\"/></g></svg>";
window.gymMark=logo=>{
 if(!logo||typeof logo!=='string'||logo.length!==49152||!/^[a-zA-Z0-9+/]+$/.test(logo))return gymSymbol;
 const canvas=document.createElement('canvas');canvas.width=canvas.height=96;
 const ctx=canvas.getContext('2d'),buf=ctx.createImageData(96,96),binary=atob(logo);
 for(let i=0;i<buf.data.length;i++)buf.data[i]=binary.charCodeAt(i);
 ctx.putImageData(buf,0,0);
 return `<img alt="" class="smg-custom" width="40" height="40" src="${canvas.toDataURL('image/png')}">`;
};
// Exakte Akzentfarbe für Zierlinien, abgedunkelte Variante für Text auf hellen Flächen.
const colour=v=>typeof v==='string'&&/^#[0-9a-f]{6}$/i.test(v)?v.toUpperCase():'#18675F';
window.gymTheme=(target,profile)=>{
 const accent=colour(profile?.accent);
 target.classList.toggle('smg-tinted',accent!=='#18675F');
 const style=target.style;
 for(const p of ['--brand','--accent','--studio-tint','--studio-hover','--studio-line'])style.removeProperty(p);
 if(accent==='#18675F')return;
 const rgb=accent.slice(1).match(/../g).map(x=>parseInt(x,16));
 const hex=values=>'#'+values.map(v=>Math.round(v).toString(16).padStart(2,'0')).join('');
 const linear=byte=>byte<=10?byte/3294.6:((byte/255+.055)/1.055)**2.4;
 const luminance=([r,g,b])=>.2126*linear(r)+.7152*linear(g)+.0722*linear(b);
 let ink=rgb;
 while(luminance(ink)>.14)ink=ink.map(v=>Math.floor(v*.966));
 style.setProperty('--brand',hex(ink));
 style.setProperty('--accent',hex(ink));
 style.setProperty('--studio-hover',hex(ink.map(v=>v*.82)));
 style.setProperty('--studio-tint',hex(rgb.map(v=>v*.31+255*.69)));
 style.setProperty('--studio-line',accent);
};
window.gymBrand=profile=>{
 const p=profile||{},name=p.name||'ShapeMyGym',accent=colour(p.accent);
 if(name==='ShapeMyGym'&&!p.logo&&!p.operator){
  return '<div class="brand smg-brand smg-standard" title="ShapeMyGym">'+gymLockup+'</div>';
 }
 const word=name==='ShapeMyGym'?'Shape<span class="accent">My</span>Gym':esc(name);
 const sub=p.operator?`<small>${esc(p.operator)}</small>`:'';
 return `<div class="brand smg-brand${name.length>12?' smg-long':''}" title="${esc(name+(p.operator?' · '+p.operator:''))}" style="--identity:${accent}">${window.gymMark(p.logo)}<span class="smg-text"><span class="smg-name">${word}</span>${sub}</span></div>`
};
const brand=window.gymBrand();
const arc=`<svg class="arc" viewBox="0 0 300 260" aria-hidden="true">${Array.from({length:10},(_,i)=>`<rect x="${i*11+8}" y="${i*7+18}" width="205" height="145" rx="64" stroke="currentColor" stroke-width="2.8" fill="none"/>`).join('')}</svg>`;
window.ui={caught,issue,browserIssue,support,readCSV,diagnostics,esc,money,day,badge,toast,call,refresh:()=>window.fitRefresh(),go:(p)=>window.fitGo(p),form,download,dialog,close,icon,brand,arc,auth,token:()=>key,site:()=>site};
})();
