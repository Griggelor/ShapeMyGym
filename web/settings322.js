(()=>{
'use strict';
const {esc:E,toast,call,refresh,form,download,site}=window.ui;
const $=id=>document.getElementById(id);
function photos(profile,rules){
 return profile.photoLimits??{site:rules.site.default,member:rules.member.default};
}
function facilityView(s,field){
 if(!s.facility)return '';
 const {profile:p,limits,photoRules}=s.facility;
 const bounds=k=>limits?.[k]?`min="${E(limits[k].minimum)}" max="${E(limits[k].maximum)}" required`:'required';
 const photoField=(key,name,label)=>{
  const {minimum,maximum}=photoRules[key];
  return field(label+' ('+minimum+'–'+maximum+')',name,'number',photos(p,photoRules)[key],
               `min="${E(minimum)}" max="${E(maximum)}" required`);
 };
 const mode=(id,title,sub,active)=>`<label class="facilityChoice"><input name="mode" type="radio" value="${id}" ${active?'checked':''}><span><b>${title}</b><small>${sub}</small></span></label>`;
 return `<form id="facility-editor" class="card stack">
 <header><span>Standortprofil · Kennung ${E(p.site)} · Version ${s.facility.revision}</span>
 <h2>${E(p.label)}</h2>
 ${p.unstaffed?'Ohne Personal · Ferndienst':'Besetzter Empfang'} · ${s.facility.linked?'Mit der Spielwelt verbunden':'Lokales Profil'}</header>
 <div class="facilityModes">
 ${mode('remote','Ohne Personal','Ferndienst und Prüfung von Zutrittsmeldungen',p.unstaffed)}
 ${mode('staff','Besetzter Empfang','Ansprechperson vor Ort und Rundgänge',!p.unstaffed)}
 </div>
 <div class="fields">
 ${field('Anzeigename','label','text',p.label,limits?.label?'maxlength="'+E(limits.label.maximum)+'" required':'required')}
 ${field('Zeitfenster für neue Meldungen (Sek.)','window','number',p.window,bounds('window'))}
 ${field('Antwortfrist bei Namensauskunft (Tage)','days','number',p.days,bounds('days'))}
 </div>
 <small>${s.facility.linked?'Betriebsart und Zeitfenster gelten auch im Spiel. Vor dem Wechsel offene Vorfälle klären.':'Die Betriebsart steuert die Hinweise auf der Übersicht. Zeitfenster und Frist sind Vorgaben für den Testverbund.'} Bestehende Fälle bleiben unverändert. Keine automatische Abrechnung.</small>
 ${photoRules?`<div class="stack facility-photos"><b>Hinweisfotos aus der Mitglieder-App</b>
 <div class="fields">${photoField('site','photoSite','Fotos je Standort')}${photoField('member','photoMember','Fotos je Mitglied')}</div>
 <small>Beide Grenzen gelten nur hier. Ab dem Limit sind weitere Nachrichten ohne Bild möglich. Gespeicherte Fotos bleiben erhalten.</small></div>`:''}
 <div id="facility-diff" aria-live="polite"></div>
 <div class="row"><button class="primary" type="submit">Standort speichern</button>
 <button type="button" class="sm" id="facility-load">Profil einlesen</button>
 <button type="button" class="sm" id="facility-save">Gespeichertes Profil exportieren</button>
 <span hidden><input type="file" id="facility-file" accept=".json,application/json"></span></div>
 <output id="facility-status" aria-live="polite"></output>
 <details id="facility-catalog"><summary>Werte, Speicher und Verlauf</summary><section class="stack"></section></details></form>`
}
function bindFacility(s,key){
 const f=$('facility-editor'),{profile:p,revision}=s.facility,file=$('facility-file');
 const valid=()=>f.isConnected&&p.site===site();
 const {photoRules,profileBytes=4096}=s.facility;
 bindCatalog(f,valid,s.facility);
 $('facility-save').onclick=()=>download('Standort-'+p.site+'.json',JSON.stringify(p,null,2),'application/json');
 $('facility-load').onclick=()=>file.click();
 file.onchange=async()=>{
  const item=file.files[0];file.value='';if(!item)return;
  if(item.size>profileBytes)return toast('Bitte eine Standortdatei bis '+profileBytes+' Byte wählen.');
  let source;
  try{source=new TextDecoder('utf-8',{fatal:true}).decode(await item.arrayBuffer())}
  catch{return toast('Datei lässt sich nicht als UTF-8 lesen.')}
  if(!valid())return;
  try{
   const {profile}=await call('studio.profilePreview',{source});
   if(!valid())return;
   fill(f,profile,photoRules);
   $('facility-status').textContent='Vorschau geladen. Bitte prüfen und mit „Standort speichern“ übernehmen.'
  }catch(err){ui.caught(err)}
 };
 f.onsubmit=async e=>{
  e.preventDefault();if(!valid())return;
  const data=form(f),b=f.querySelector('[type=submit]');
  b.disabled=true;
  try{
   const profile={...p,label:data.label.trim(),days:Number(data.days),window:Number(data.window),unstaffed:data.mode==='remote'};
   if(photoRules)profile.photoLimits={site:Number(data.photoSite),member:Number(data.photoMember)};
   await call('studio.profileSet',{request_id:key(),revision,confirmed:true,profile});
   await refresh();toast('Standortprofil gespeichert.')
  }catch(err){ui.caught(err)}finally{b.disabled=false}
 }
}
const format=(k,v)=>k==='unstaffed'?(v?'Ferndienst':'Besetzt'):String(v);
function size(n){
 if(!Number.isFinite(n))return 'nicht ermittelt';
 const units=['B','KiB','MiB','GiB','TiB'];
 let i=0;
 while(n>=1024&&i<units.length-1){n/=1024;i++}
 return n.toLocaleString('de-DE',{maximumFractionDigits:2})+' '+units[i];
}
function footprint(b,location){
 const a=b.breakdown;
 if(a?.version!==1||a.site!==location)return '';
 const parts=a.groups.map(g=>`<div><span>${E(g.title)} · ${g.count}${g.limit?' von '+g.limit:''}</span><b>${size(g.bytes)}</b></div>`).join('');
 return `<div class="catalog-space" data-usage="${E(location)}">
  <small>${b.contracts} Verträge · ${b.courses} Kurse · ${b.bookings} Buchungen</small>
  ${parts}<div><strong>Erfasste Inhalte</strong><strong>${size(a.measuredBytes)}</strong></div>
  <small>Gespeicherte Texte und Bilddaten dieses Standorts. Die Auswahl umfasst nur die aufgeführten Inhalte. Tabellen, Indizes und Sicherungen werden hier nicht mitgezählt.</small>
 </div>`;
}
function instanceMetrics(info){
 if(!info)return '';
 const copies=info.localCopies;
 return `<h3>Gemeinsamer Server</h3>
  <div class="catalog-metrics">
   <div><small>Frei auf dem Datenlaufwerk</small><b>${size(info.freeBytes)}</b></div>
   <div><small>Lokale Datenbankkopien${copies?' ('+copies.count+')':''}</small><b>${size(copies?.bytes)}</b></div>
   <div><small>Diagnosedatei</small><b>${size(info.diagnosticsBytes)}</b></div>
   <div><small>SQLite-Schreibprotokoll (WAL)</small><b>${size(info.walBytes)}</b></div>
   <div><small>Cache-Ziel je Verbindung</small><b>${size(info.cacheTargetBytes)}</b></div>
   <div><small>Wartegrenze bei Sperren</small><b>${info.busyTimeoutMs} ms</b></div>
  </div>
  <small>Stand ${E(new Date(info.at).toLocaleString('de-DE',{timeZone:'Europe/Berlin'}))} · Berlin. Lokale Kopien umfassen nur passende Dateien im Sicherungsordner. Externe Archive sind ausgenommen. Cache und Wartezeit sind Vorgaben der Verbindung.</small>`;
}
function registry(entries){
 if(!entries)return '';
 const quota=entries.filter(x=>x.key.startsWith('photoLimits.'));
 const fixed=entries.filter(x=>x.scope==='Software');
 const references=entries.filter(x=>x.referenceOnly);
 return `<div class="catalog-metrics">${quota.map(x=>`<div><small>${E(x.title)}</small><b>${x.value}</b>
  <small>Standard ${x.default} · ${x.minimum}–${x.maximum}</small>
  <small>${E(x.origin)} · Version ${x.revision} · ${E(x.effective)}</small></div>`).join('')}</div>
  <details class="catalog-technical"><summary>Feste Vorgaben${references.length?' und Startumgebung':''}</summary>
  <small>Die Software legt diese Grenzen fest. Änderungen erfordern ein Update und einen Neustart.</small>
  ${fixed.map(x=>`<div><strong>${E(x.title)} · ${x.value} ${E(x.unit)}</strong>
   <small>${E(x.purpose)} · ${E(x.owner)}</small></div>`).join('')}
  ${references.length?`<h3>Startumgebung</h3>
   <small>Nur die Angabe der Variablen ist sichtbar. Inhalt und Funktion werden hier nicht geprüft. Änderungen durch den Betreiber erfordern einen Neustart.</small>
   ${references.map(x=>`<div><strong>${E(x.title)} · ${x.value?'angegeben':'nicht angegeben'}</strong>
    <small>${E(x.key)} · ${E(x.purpose)}</small></div>`).join('')}`:''}
  </details>`;
}
function bindCatalog(f,valid,{profile:p,revision,linked,photoRules,catalogVersion=1}){
 const panel=f.querySelector('#facility-catalog'),body=panel.querySelector('section');
 let seq=0,base=p,previousBytes;
 function diff(){
  const v=f.elements;
  const draft={label:v.label.value.trim(),unstaffed:v.mode.value==='remote',window:Number(v.window.value),days:Number(v.days.value)};
  const changes=Object.keys(draft).filter(k=>base[k]!==draft[k]).map(k=>
   ({label:'Anzeigename',unstaffed:'Betrieb',window:'Suchfenster (s)',days:'Frist (Tage)'})[k]+' von '+format(k,base[k])+' auf '+format(k,draft[k]));
  if(photoRules){
   const current=photos(p,photoRules),total=Number(v.photoSite.value),person=Number(v.photoMember.value);
   v.photoMember.setCustomValidity(person>total?'Die Grenze je Mitglied darf die Standortgrenze nicht überschreiten.':'');
   if(total!==current.site)changes.push('Fotos je Standort von '+current.site+' auf '+total);
   if(person!==current.member)changes.push('Fotos je Mitglied von '+current.member+' auf '+person);
  }
  $('facility-diff').textContent=changes.length?'Entwurf für '+p.label+' · '+changes.join(' · '):'';
 }
 f.addEventListener('input',diff);
 async function load(before){
  const n=++seq;
  body.textContent='Gespeicherte Einstellungen werden geladen …';
  try{
   const query=before===undefined?{}:{before};
   if(catalogVersion===2)query.catalogVersion=2;
   const data=await call('studio.profileCatalog',query,()=>valid()&&n===seq);
   if(!valid()||n!==seq)return;
   if(data.site!==p.site||data.revision!==revision||data.version!==catalogVersion){
    body.textContent='Der Stand hat sich geändert. Einstellungen neu öffnen und erneut prüfen.';return;
   }
   const {fields,history,storage:b}=data;
   const bytes=b.breakdown?.measuredBytes,delta=bytes-previousBytes;
   previousBytes=bytes;
   const quota=b.breakdown?.groups.find(g=>g.key==='photos');
   base=Object.fromEntries(fields.map(x=>[x.key,x.value]));
   diff();
   const value=(k,v,u)=>E(format(k,v))+(u&&k!=='label'?' '+E(u):'');
   body.innerHTML=`<small>Gespeichert für ${E(p.label)} · Version ${revision} · ${E(data.origin)} · Änderungen durch die Studioleitung gelten sofort.${linked?' Die Spielwelt kann Werte abgleichen.':''}</small>
    <div class="catalog-fields">${fields.map(x=>`<div><small>${E(x.title)}</small><b>${value(x.key,x.value,x.unit)}</b>
    <small>Standard ${value(x.key,x.default,x.unit)}${x.maximum?' · '+x.minimum+'–'+x.maximum+' '+E(x.unit):''}</small>
    <small>${E(x.purpose)}</small></div>`).join('')}</div>
    ${registry(data.entries)}
    <h3>Speicher</h3><span>${E(p.label)} · ${b.members} Mitglieder · ${b.invoices} Belege · ${b.tasks} Aufgaben</span>
    <small>${b.versions} gespeicherte Profilstände · ${size(b.historyBytes)} Profildaten</small>
    ${footprint(b,data.site)}
    ${quota?.remaining==null?'':`<strong>${quota.remaining?'Weitere Fotos am Standort möglich · '+quota.remaining:'Fotogrenze erreicht. Nachrichten sind ohne Bild möglich.'}</strong>`}
    <div class="row"><button type="button" class="sm" data-measure>Erneut messen</button>
     <small>${Number.isFinite(delta)?'Änderung der erfassten Inhalte seit der letzten Messung · '+(delta<0?'−':delta>0?'+':'')+size(Math.abs(delta)):'Erneut messen, um die Veränderung am Standort zu sehen.'}</small></div>
    ${b.databaseBytes==null?'':`<small>Gesamte Datenbank beider Standorte · ${size(b.databaseBytes)} · davon intern wiederverwendbar ${size(b.reusableBytes)}</small>`}
    ${instanceMetrics(b.instance)}
    <h3>Frühere Versionen</h3><small>${history.length?'Ein Entwurf ersetzt die aktuellen Formularwerte. Erst „Standort speichern“ legt eine neue Version an.':'Keine älteren Versionen gespeichert.'}</small>
    ${history.map((h,i)=>`<div class="catalog-row"><div><b>V${h.revision} · ${E(h.profile.label)}</b>
    <small>${h.at?E(new Date(h.at).toLocaleString('de-DE',{timeZone:'Europe/Berlin'}))+' · Berlin':E(h.origin)} · ${format('unstaffed',h.profile.unstaffed)} · ${h.profile.window} s · ${h.profile.days} Tage</small>
    ${photoRules?`<small>Fotos je Standort ${photos(h.profile,photoRules).site} · je Mitglied ${photos(h.profile,photoRules).member}</small>`:''}</div>
    <button class="sm" type="button" data-restore="${i}">Als Entwurf laden</button></div>`).join('')}
    <div class="row">${before===undefined?'':'<button type="button" class="sm" data-newest>Zum Anfang</button>'}${data.next==null?'':'<button type="button" class="sm" data-older>Ältere Versionen</button>'}</div>`;
   body.onclick=e=>{
    if(!valid()||n!==seq)return;
    const b=e.target.closest('button');
    if(!b)return;
    if(b.hasAttribute('data-measure'))return load(before);
    if(b.hasAttribute('data-newest'))return load();
    if(b.hasAttribute('data-older'))return load(data.next);
    const h=history[Number(b.dataset.restore)];
    if(!h)return;
    fill(f,h.profile,photoRules);
    $('facility-status').textContent='Version '+h.revision+' als Entwurf geladen. Bitte prüfen und speichern.';
    f.elements.label.focus();
   };
  }catch(err){if(valid()&&n===seq){body.textContent='Einstellungen konnten nicht geladen werden.';ui.caught(err)}}
 }
 panel.ontoggle=()=>{if(panel.open&&valid())load();else ++seq};
}
function fill(f,profile,rules){
 for(const k of ['label','window','days'])f.elements[k].value=profile[k];
 f.elements.mode.value=profile.unstaffed?'remote':'staff';
 if(rules){
  const limits=photos(profile,rules);
  f.elements.photoSite.value=limits.site;
  f.elements.photoMember.value=limits.member;
 }
 f.dispatchEvent(new Event('input'));
}
window.standort322={view:facilityView,bind:bindFacility};
})();
