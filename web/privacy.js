/* Nur eine bewusste Auswahl verlässt den Manager als Datei. Der Antrag ist davon unabhängig. */
(()=>{
'use strict';
const {esc:E,icon:I,day,dialog,close,toast,caught}=window.ui;
const fields={
 profile:['Profil','Name, E-Mail und Geburtstag','M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0'],
 contracts:['Verträge','Tarif, Laufzeit und Restbesuche','M3 5h18v14H3zM3 10h18M7 15h4'],
 bookings:['Kursbuchungen','Kurstitel und Beginn','M4 5h16v16H4zM4 10h16M8 3v4M16 3v4M9 15l2 2 4-4'],
 training:['Trainingsbuch','Abgeschlossene Einheiten und Sätze','M3 12h4l4-9 3 18 4-9h3']
};
const line=path=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor"
 stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
const art=`<svg class="pd-art" viewBox="0 0 140 120" aria-hidden="true">
 <circle cx="87" cy="58" r="44" fill="#227567"/><circle cx="87" cy="58" r="54" fill="none" stroke="#22625b" stroke-dasharray="3 5"/>
 <path d="M22 18v12M16 24h12M118 83v10M113 88h10M126 7v7M122 10h8" stroke="#fdd396" stroke-width="2" stroke-linecap="round"/>
 <path fill="#fcb75e" d="M26 48q0-5 5-5h22l7 8h32q5 0 5 5v38H26Z"/>
 <g transform="rotate(10 75 54)"><rect x="51" y="21" width="50" height="65" rx="6" fill="#eaffef"/>
 <path d="M60 33h19M60 41h31M60 49h17" fill="none" stroke="#529e88" stroke-width="4" stroke-linecap="round"/></g>
 <path d="M25 92l-7-28q-1-5 5-5h71q5 0 6 6l6 32H33q-7 0-8-5Z" fill="#ffd493"/>
 <path d="M83 47l24 8v14q0 17-24 28-24-11-24-28V55Z" fill="#0b403e" stroke="#acf4c6" stroke-width="3"/>
 <path d="M73 70l7 7 14-16" stroke="#acf4c6" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>`;
const back=`<button type="button" class="club-link pd-back" data-move="home">${I('chev')} Zur Startseite</button>`;
const states={new:'Eingegangen',assigned:'In Bearbeitung',closed:'Gespräch geschlossen'};
function render(){
 return window.clubDemo?`<section class="club-box"><h2>Offline-Vorschau</h2>
  <p>Für deinen Datenexport und Anträge brauchst du eine Verbindung mit dem Studio.</p></section>${back}`:
  `<div id="club-inbox"><div id="pd-panel" aria-busy="true"><p role="status">Übersicht wird geladen …</p></div></div>${back}`
}
const results={pending:'Noch offen',done:'Bearbeitet',deferred:'Zurückgestellt',denied:'Abgelehnt'};
function decisions(r){
 if(!r?.items.length)return '';
 return `<section class="club-box" id="pd-decisions">
   <h2>Entscheidungen des Studios</h2>
   <p>Hier siehst du die Prüfung je Bereich. Ein geschlossenes Gespräch bestätigt keine Löschung.</p>
   <div id="pd-reviews">${reviewList(r)}</div>
   <button type="button" id="pd-older" ${r.next?'':'hidden'}>Ältere Anträge anzeigen</button>
 </section>`
}
function reviewList(r){
 return r.items.map(x=>`<details ${x===r.items[0]?'open':''}><summary>Löschantrag #${E(x.id)}</summary>
  ${x.areas.map(a=>`<div class="pd-area"><b>${E(a.label)}</b> · ${E(results[a.result])}
    ${a.explanation?`<p>${E(a.explanation)} · ${E(day(a.at))}</p>`:''}
    ${a.due?`<p>Nächste Prüfung am ${E(day(a.due))}</p>`:''}</div>`).join('')}
 </details>`).join('')
}
function deletion(x){
 const start=`<button type="button" id="pd-delete">${x?'Neuen Antrag stellen':'Löschung beantragen'}${I('chev')}</button>`;
 return `<section class="club-box pd-request">
   <div class="club-line"><h2>${x?'Gespräch zum Löschantrag':'Daten löschen?'}</h2>${x?`<span class="club-tag">${states[x.state]}</span>`:''}</div>
   ${x?`<p>Nr. ${E(x.id)} · ${E(day(x.received))} · ${E(x.received.slice(11,16))} Uhr</p>
    <p>${x.state==='closed'?'Der Abschluss des Gesprächs bestätigt keine Löschung.':'Dein Studio prüft den Antrag. Es wird nichts automatisch gelöscht.'}</p>
    <button type="button" data-thread="${E(x.id)}">${x.unread?'Neue Antwort lesen':'Gespräch öffnen'}${I('chev')}</button>`:
    '<p>Dein Studio prüft deinen Antrag. Es wird nichts automatisch gelöscht.</p>'}
   ${!x||x.state==='closed'?start:''}</section>`
}
function form(counts){
 return `<form id="pd-selection" class="club-box" autocomplete="off">
  <div class="pd-card">${art}<h2>Daten mitnehmen</h2><p>Du wählst, was in deiner JSON-Datei steht.</p></div>
  <div class="pd-heading"><b>Bereiche</b><output id="pd-count" aria-live="polite">0 von 4 gewählt</output></div>
  ${Object.entries(fields).map(([key,[title,hint,path]])=>`<label class="pd-choice">
    <span class="club-glyph">${line(path)}</span>
    <span><b>${title}</b><small>${hint}</small></span><span class="pd-number" aria-label="Anzahl">${E(counts[key])}</span>
    <input type="checkbox" name="section" value="${key}" ${counts[key]?'':'disabled'}></label>`).join('')}
  <div id="pd-filter" hidden><label>Trainingsmonat (optional)
    <input name="month" type="month" placeholder="JJJJ-MM" disabled></label>
    <small>Leer lassen für alle abgeschlossenen Einheiten.</small></div>
  <button class="primary" type="submit" disabled>${line('M12 3v12M7 10l5 5 5-5M4 15v5h16v-5')} Export prüfen</button>
 </form>`
}
function review(data,sections,month,api,run){
 const names=sections.map(k=>E(fields[k][0])+(k==='training'&&month?' · '+E(month):''));
 const m=dialog('Export prüfen',`<section class="pd-confirm">
  <p>Du erhältst die folgenden Daten aus ${E(data.site)}.</p>
  <ul>${names.map(x=>`<li>${x}</li>`).join('')}</ul>
  <p>Große Auswahlen erhältst du in nummerierten Teilen bis 1,5 MiB. Speichere jeden Teil einzeln an einem privaten Ort. Die Dateien sind unverschlüsselt.</p>
  <p>Postfach, Zahlungen und laufende Trainings sind nicht enthalten.</p>
  <p id="pd-progress" role="status" hidden></p>
  <button class="primary" id="pd-download">JSON-Datei speichern</button>
  <button data-close>Auswahl ändern</button></section>`);
 const ok=m.querySelector('#pd-download'),progress=m.querySelector('#pd-progress');
 let part=1,snapshot,totals;
 const saved=Object.fromEntries(sections.map(k=>[k,0]));
 ok.onclick=()=>run(async()=>{
   let r;
   try{
     r=await api('exportData',{sections,confirmed:true,part,...(snapshot?{snapshot}:{}),...(month?{month}:{})})
   }catch(err){
     if(err.status===409&&m.open&&ok.isConnected){
       progress.hidden=false;
       progress.textContent='Der Stand hat sich geändert. Verwirf die bisherigen Teile und starte den Export erneut.';
       ok.hidden=true
     }
     throw err
   }
   if(!ok.isConnected||!m.open||document.hidden)return;
   if(r.version!==1||r.site!==data.site||r.month!==(month||undefined)||!r.data||
     r.part!==part||typeof r.more!=='boolean'||!/^[a-f0-9]{64}$/.test(r.snapshot)||snapshot&&r.snapshot!==snapshot||
     !r.counts||Object.keys(r.data).length!==sections.length||sections.some(k=>
       !Object.prototype.hasOwnProperty.call(r.data,k)||!Number.isSafeInteger(r.counts[k])||r.counts[k]<0||
       totals&&r.counts[k]!==totals[k]||(k==='profile'?(part===1?!r.data[k]:r.data[k]!==null):!Array.isArray(r.data[k])))){
     toast('Die Antwort passt nicht zur Auswahl. Bitte aktualisieren.',true);return
   }
   const next={};
   for(const k of sections)next[k]=saved[k]+(k==='profile'?Number(!!r.data[k]):r.data[k].length);
   if(sections.some(k=>next[k]>r.counts[k])||r.more!==sections.some(k=>next[k]<r.counts[k])){
     toast('Unvollständige Auswahl. Bitte den Export neu starten.',true);return
   }
   const text=JSON.stringify(r);
   if(new Blob([text]).size>1536*1024){toast('Bitte weniger Bereiche oder einen einzelnen Trainingsmonat wählen.',true);return}
   const name=part===1&&!r.more?'ShapeMyGym-Daten.json':`ShapeMyGym-Daten-Teil-${part}.json`;
   await ui.download(name,text,'application/json;charset=utf-8');
   if(!ok.isConnected||!m.open)return;
   if(!r.more){close();return}
   snapshot=r.snapshot;totals=r.counts;Object.assign(saved,next);
   progress.hidden=false;
   progress.textContent=`Teil ${part} · Stand ${snapshot.slice(0,10)} · `+
     sections.map(k=>`${fields[k][0]} ${saved[k]} von ${totals[k]}`).join(' · ');
   part++;
   ok.textContent=`Teil ${part} speichern`
 })
}
function submitRequest(data,previous,{api,run,update}){
 const m=dialog('Löschung beantragen',`<section class="pd-confirm">
   <p>Der Antrag betrifft deine persönlichen Daten im Studio ${E(data.site)}, unabhängig von deiner Exportauswahl.</p>
   <p>Das Team prüft deinen Antrag und kann dir im Postfach antworten. Deine Daten und dein Vertrag bleiben beim Absenden unverändert.</p>
   <label class="check"><input type="checkbox" autocomplete="off">Ich möchte die Löschung meiner Daten beantragen.</label>
   <button id="pd-send" class="primary" disabled>Antrag ans Studio senden</button>
   <button data-close>Abbrechen</button></section>`);
 const ok=m.querySelector('#pd-send'),check=m.querySelector('input');
 const request_id=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
 check.onchange=()=>{ok.disabled=!check.checked};
 ok.onclick=()=>run(async()=>{
   if(!check.checked)return;
   await api('deletion',{request_id,confirmed:true,previous});
   close();await update();toast('Dein Antrag ist im Studio eingegangen.')
 })
}
async function bind(helpers){
 const {data,api,run}=helpers;
 const panel=document.getElementById('pd-panel');
 if(!panel||window.clubDemo)return;
 try{
   const r=await api('privacy',{reviews:true});
   if(!panel.isConnected)return;
   if(r.site!==data.site||r.version!==1)throw Error('Standort prüfen');
   const request=r.request;
   panel.innerHTML=form(r.counts)+deletion(request)+decisions(r.reviews);
   const more=panel.querySelector('#pd-older');
   let before=r.reviews?.next;
   if(more)more.onclick=()=>run(async()=>{
     if(!before)return;
     const older=await api('privacy',{reviews:true,before});
     if(!panel.isConnected||older.site!==data.site||older.version!==1)return;
     panel.querySelector('#pd-reviews').insertAdjacentHTML('beforeend',reviewList(older.reviews));
     before=older.reviews.next;more.hidden=!before
   });
   const f=panel.querySelector('form'),submit=f.querySelector('button'),month=f.elements.month;
   const selected=()=>Array.from(f.querySelectorAll('input[type=checkbox]:checked'),x=>x.value);
   f.onchange=()=>{
     const keys=selected();
     f.querySelector('output').textContent=keys.length+' von 4 gewählt';
     submit.disabled=!keys.length;
     month.disabled=!keys.includes('training');
     f.querySelector('#pd-filter').hidden=month.disabled;
     if(month.disabled)month.value=''
   };
   f.onsubmit=e=>{
     e.preventDefault();
     if(!submit.disabled)review(data,selected(),month.value,api,run)
   };
   const remove=panel.querySelector('#pd-delete');
   if(remove)remove.onclick=()=>submitRequest(data,request?.id||0,helpers);
   if(request)window.clubMail.bind(helpers)
 }catch(err){
   if(!panel.isConnected)return;
   panel.innerHTML='<section class="club-box"><p>Übersicht nicht verfügbar.</p><button data-move="refresh">Erneut laden</button></section>';
   caught(err)
 }finally{panel.setAttribute('aria-busy','false')}
}
window.clubPrivacy={render,bind}
})();
