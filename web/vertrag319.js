/* Fristen, Gegenüberstellung und bestätigte Korrekturen in der Mitgliederakte. */
(()=>{
'use strict';
const {esc:E,day,money,dialog,close,form,call,refresh,toast,badge,caught}=window.ui;
const ref=id=>String(id).padStart(4,'0');
const key=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
const fields={name:'Name',email:'E-Mail',birth:'Geburtstag',guardian:'Gesetzliche Vertretung'};
const labels={edit:'Stammdaten korrigieren',cancel:'Vertrag kündigen',pause:'Pause eintragen',
              resume:'Pause aufheben',continue:'Kündigung zurücknehmen'};
const show=(n,v)=>n==='birth'?day(v):E(v||'—');
const isTeam=s=>['admin','service'].includes(s.ctx.role);
const input=(label,n,kind,v,attrs)=>`<label>${label}<input type="${kind}" name="${n}" value="${E(v)}" ${attrs}></label>`;
const dateInput=(label,n,v,min,max)=>input(label,n,'date',v,`min="${E(min)}" max="${E(max||'2150-12-31')}" required`);
const billed=ids=>ids.map(id=>'RE-'+String(id).padStart(5,'0')).join(' · ');
const detail=(id,title)=>`<button type="button" class="sm" data-act="details" data-id="${id}">${E(title)}</button>`;

function board(s){
 if(!isTeam(s))return '';
 const last=new Date(s.today+'T00:00:00Z');
 last.setUTCDate(last.getUTCDate()+30);
 const until=last.toISOString().slice(0,10), seen=new Map(s.members.map(m=>[m.id,m.name]));
 const events=[];
 function add(c,stamp,kind,tone){
  if(stamp>=s.today&&stamp<=until)events.push({c,stamp,kind,tone})
 }
 for(const c of s.contracts){
  if(!['active','cancelled'].includes(c.status)||c.visits===0)continue;
  if(c.start>s.today)add(c,c.start,'Vertragsbeginn','good');
  if(c.end)add(c,c.end,c.status==='cancelled'?'Kündigung wirksam':'Gültig bis','warn');
  if(c.pause_from)add(c,c.pause_from,'Pause ab','warn');
  if(c.pause_to)add(c,c.pause_to,'Letzter Pausentag','neutral');
 }
 if(!events.length)return '';
 events.sort((a,b)=>a.stamp.localeCompare(b.stamp)||a.c.id-b.c.id);
 const rows=events.map(({c,stamp,kind,tone})=>`<li><time datetime="${stamp}">${stamp===s.today?'Heute':day(stamp)}</time>
   <div><button class="link" data-member="${c.member_id}">${E(seen.get(c.member_id))}</button>
   <p class="muted small">${E(c.tariff_name)}</p></div>${badge(kind,tone)}${detail(c.id,'V-'+ref(c.id))}</li>`).join('');
 return `<details class="card v319-board"><summary><span><strong>Fristen &amp; Pausen</strong>
  <span class="muted"> · Bis ${day(until)}</span></span><span class="v319-count">${events.length} ${events.length===1?'Termin':'Termine'}</span></summary>
  <ul>${rows}</ul></details>`
}

function corrections(s,c){
 if(!isTeam(s)||!['active','cancelled'].includes(c.status)||c.end&&c.end<s.today||
    !['monthly','flex','u18'].includes(c.kind))return [];
 const options=[];
 if(c.pause_from&&c.pause_to>=s.today)options.push('resume');
 if(c.status==='cancelled'&&c.end)options.push('continue');
 return options
}
function contract(s,c){
 const options=corrections(s,c);
 const available=s.ctx.role==='admin'&&!s.simulator&&(!s.partnerProfile||s.server315);
 if(!options.length&&!available)return '';
 return `<div class="v319-correct row between"><span class="small">Änderung mit Vorschau</span>
  <div class="row">${available?`<button type="button" class="sm" data-party321="${c.id}">Vertragsparteien prüfen</button>`:''}
  ${options.length?`<button type="button" data-act="vertrag319" data-id="${c.id}" class="sm">${options.length===1?labels[options[0]]:'Vertrag korrigieren'}</button>`:''}</div></div>`
}
const visible=el=>el.isConnected&&el.closest('dialog')?.open;
const pfields={holder:'Vertragspartner',payer:'Zahlende Person'};
const version=v=>v?'Version '+v:'Ausgangsstand';
function pair(p){
 return `<dl class="p321-pair">${Object.entries(pfields).map(([field,label])=>
  `<div><dt>${label}</dt><dd>${E(p[field])}</dd></div>`).join('')}</dl>`
}
function compare(p){
 const rows=Object.entries(pfields).map(([k,label])=>{
  const same=p.before[k]===p.after[k];
  return `<li><strong>${label}</strong>
    <span class="muted"><small>Bisher</small>${E(p.before[k])}</span>
    <span class="${same?'muted':'p321-new'}"><small>${same?'Unverändert':'Neu'}</small>${E(p.after[k])}</span></li>`
 }).join('');
 return `<ul class="v319-changes">${rows}</ul>`
}
function records(p){
 const log=p.history.slice().reverse().map(h=>`<li>
   <div class="row between"><strong>${version(h.version)} · ${E(h.reason)}</strong>
   <span class="small muted">${E(h.actor)} · ${E(new Date(h.at).toLocaleString('de-DE',{timeZone:'Europe/Berlin'}))}</span></div>
   ${compare(h)}</li>`).join('');
 const bills=p.invoices.slice().reverse().map(i=>`<li>
   <div class="row between"><strong>${billed([i.id])} · ${money(i.amount)}</strong>
   ${i.blocked?badge('Bitte prüfen','warn'):''}<span class="small muted">${day(i.period)} · ${version(i.version)}</span></div>
   ${pair(i)}</li>`).join('');
 const mandates=p.mandates.slice().reverse().map(m=>`<li>
   <div class="row between"><strong>Mandat ${ref(m.id)}</strong>${m.revoked?badge('Widerrufen'):badge('Aktiv','warn')}
   <span class="small muted">${day(m.created)} · ${version(m.version)}</span></div>${pair(m)}</li>`).join('');
 const list=(label,n,html,open)=>n?`<details class="p321-fold" ${open?'open':''}>
    <summary>${label} · ${n}</summary><ol>${html}</ol></details>`:'';
 return list('Belegzuordnung',p.invoices.length,bills,p.invoices.some(x=>x.blocked))+
   list('SEPA-Mandate',p.mandates.length,mandates,p.mandates.some(x=>!x.revoked))+
   list('Verlauf',p.history.length,log,false)
}
function parties(p,values={}){
 const heading=`<div class="p321-head"><div><strong>${E(p.member)}</strong>
   <p class="small">${E(p.site)} · V-${ref(p.id)} · ${E(p.tariff)}</p></div>${badge(version(p.version))}</div>`;
 const warnings=p.warnings.map(x=>`<p class="notice warn">${E(x)}</p>`).join('');
 const back=detail(p.id,'Zum Vertrag');
 const draft={action:'parties',id:p.id,version:p.version,revision:p.revision,request_id:key()};
 function step(title,body,button,fn){
  const modal=dialog(title,`<form id="parteien321" class="stack" autocomplete="off">${heading}${body}
   <div class="row between">${button}</div></form>`);
  const f=modal.querySelector('#parteien321');
  f.onsubmit=async e=>{
   e.preventDefault();
   const submit=f.querySelector('[type=submit]');
   if(!submit||submit.disabled)return;
   const values=form(f);
   const actions=f.querySelectorAll('button');
   actions.forEach(b=>b.disabled=true);
   try{await fn(f,values)}catch(err){
    caught(err);
    if(visible(f)&&!f.querySelector('[data-party321]')){
     f.querySelector('.p321-head').insertAdjacentHTML('afterend',
      `<button type="button" class="link" data-party321="${p.id}">Gespeicherten Stand neu laden</button>`)
    }
   }
   finally{actions.forEach(b=>b.disabled=false)}
  };
  return f
 }
 if(p.blocked.length){
  step('Vertragsparteien',pair(p)+p.blocked.map(x=>`<p class="notice warn">${E(x)}</p>`).join('')+
   warnings+records(p),back);
  return
 }
 const inputs=Object.entries(pfields).map(([k,label])=>input(label,k,'text',values[k]??p[k],'maxlength="100" required')).join('');
 const options=p.reasons.map(reason=>`<option ${reason===values.reason?'selected':''}>${E(reason)}</option>`).join('');
 const body=`<p>Prüfe beide Namen einzeln. Die Mitgliederakte und bisherige Unterlagen bleiben unverändert.</p>
   <div class="fields">${inputs}</div><label>Grund der Korrektur<select name="reason" required>
    <option value="">Bitte auswählen</option>${options}</select></label>${warnings}${records(p)}`;
 step('Vertragsparteien',body,back+'<button type="submit" class="primary">Vorschau prüfen</button>',async(f,entries)=>{
  const change=await call('vertrag.preview',{...draft,...entries});
  if(visible(f))preview(change,entries)
 });
 function preview(v,entries){
  const contents=`<div class="row between"><h3>${version(v.version)} · ${E(v.reason)}</h3>
    ${badge('Vorschau','good')}</div>${compare(v)}${warnings}
    <div class="p321-kept"><h3>Bisherige Zuordnung bleibt erhalten</h3>
     <div class="p321-counts">${[['Beleg',v.invoices],['Dokument',v.documents],['Mandat',v.mandates]].map(([label,n])=>
       `<span><strong>${n}</strong> ${label}${n===1?'':'e'}</span>`).join('')}</div>
     <p class="small">Die neuen Angaben gelten ab dem Speichern für diesen Vertrag und neu erstellte Belege. Mitglied, Zutritt und bestehende Zahlungen bleiben unverändert.</p></div>
    <label class="check"><input name="confirm" type="checkbox" required value="yes">
     Ich habe beide Namen geprüft und bestätige die Korrektur im Testbestand.</label>`;
  const f=step('Vertragsparteien prüfen',contents,
   '<button type="button" data-p321-back>Zurück zur Eingabe</button><button type="submit" class="primary">Korrektur speichern</button>',
   async(current,{confirm})=>{
    const result=await call('vertrag.apply',{...draft,...entries,proof:v.proof,confirm});
    if(visible(current))close();
    await refresh();
    toast('V-'+ref(p.id)+' · '+version(result.version)+(result.repeat?' bereits gespeichert.':' gespeichert.'))
   });
  f.querySelector('[data-p321-back]').onclick=()=>parties(p,entries)
 }
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button[data-party321]');
 if(!b||b.disabled)return;
 b.disabled=true;
 try{
  const result=await call('vertrag.parties',{id:+b.dataset.party321});
  if(visible(b))parties(result)
 }catch(err){caught(err)}finally{b.disabled=false}
});
function open(s,id){
 const c=s.contracts.find(x=>x.id===id);
 if(!c)return;
 const options=corrections(s,c);
 if(options.length===1)return schedule(s,c,options[0]);
 if(options.length){
  const modal=dialog('V-'+ref(id)+' · Korrektur wählen',
   `<div class="stack">${options.map(a=>`<button type="button" data-v319-action="${a}">${labels[a]}</button>`).join('')}</div>`);
  modal.querySelectorAll('[data-v319-action]').forEach(b=>b.onclick=()=>schedule(s,c,b.dataset.v319Action))
 }
}
function edit(s,m){
 const body=input(fields.name,'name','text',m.name,'maxlength="100" required')+
   input(fields.email,'email','email',m.email,'maxlength="180" required')+
   input(fields.birth,'birth','date',m.birth,`min="1900-01-01" max="${s.today}"`)+
   input(fields.guardian,'guardian','text',m.guardian,'maxlength="100"');
 wizard(s,m,'edit',body,'Kontaktadressen dürfen mehrfach vorkommen, etwa bei Familien. Die Anmeldedaten bleiben unverändert.')
}

function schedule(s,c,action){
 let body='',hint='';
 if(action==='pause'){
  const min=c.start>s.today?c.start:s.today;
  body=dateInput('Von','from',min,min,c.end)+dateInput('Bis einschließlich','to',min,min,c.end);
  hint='Während der Pause ruht der Zutritt über dieses Abo. Die Vertragslaufzeit bleibt gleich.'
 }else if(action==='cancel'){
  body=input('Letzter Vertragstag (optional)','end','date','',`min="${c.start>s.today?c.start:s.today}" max="${c.end||'2150-12-31'}"`);
  hint='Leer lassen, um den frühesten Termin der Testregel zu prüfen. Der letzte Tag zählt noch zur Laufzeit.'
 }else if(action==='resume'){
  hint='Pause vom '+day(c.pause_from)+' bis '+day(c.pause_to)+'. Ab heute entfällt die Pause. Bisherige Pausentage bleiben erhalten.'
 }else{
  hint='Aktuelles Ende am '+day(c.end)+'. Die Fortsetzung verwendet die bisherigen Bedingungen. Das Studio prüft vorab, ob sich ein anderes Abo überschneidet.'
 }
 wizard(s,c,action,body,hint)
}

function changed(p){
 const rows=Object.entries(p.changes).map(([field,vals])=>`<li><strong>${fields[field]}</strong>
   <span class="muted"><small>Bisher</small>${show(field,vals[0])}</span>
   <span><small>Neu</small>${show(field,vals[1])}</span></li>`).join('');
 const task=p.birthday?`<p class="notice">Aufgabe zur Volljährigkeit · Fällig am ${day(p.birthday.due)}</p>`:'';
 return `<ul class="v319-changes">${rows}</ul>${task}
  <p class="muted small">Verträge, Vertragspartner, Zahlende, Dokumente und Anmeldedaten behalten ihre bisherigen Angaben.</p>`
}
function dates(periods,label,price){
 if(!periods.length)return '';
 return `<div><strong>${label} · ${periods.length} × ${money(price)}</strong><p>${periods.map(day).join(' · ')}</p></div>`
}
function impact(p){
 const delta=dates(p.added,'Wieder vorgesehen',p.price)+dates(p.removed,'Entfällt',p.price);
 const review=p.review?.length?`<div class="notice warn">Diese Belege in Finanzen prüfen · ${billed(p.review)}</div>`:'';
 const note=p.review?'Bereits erstellte Belege zählen separat.':'Die Studioleitung prüft bereits erstellte Belege in Finanzen.';
 return `<div class="v319-impact">
  <div><small>Vertragsende</small><strong>${p.end?day(p.end):'Offen'}</strong></div>
  <div><small>Pause</small><strong>${p.pauseFrom?day(p.pauseFrom)+' – '+day(p.pauseTo):'Keine'}</strong></div>
  <div><small>Zutrittsrecht heute</small><strong>${!p.valid?'Ruht':p.paid?'Im Zeitfenster':'Erstzahlung offen'}</strong></div></div>
  <div class="v319-periods"><h3>${p.review?'Folgebeiträge':'Beitragsstichtage'} bis ${day(p.until)}</h3>
   ${delta||'<p>Keine Änderung im Vorschauzeitraum.</p>'}
   <p class="muted small">${note} Die Änderung löst weder eine Abbuchung noch eine Erstattung aus.</p>
  </div>${review}`
}

function wizard(s,record,action,body,hint){
 const master=action==='edit',id=record.id;
 const who=master?record:s.members.find(m=>m.id===record.member_id);
 const identity=(master?'M-':'V-')+ref(id)+' · '+E(who?.name)+(master?'':' · '+E(record.tariff_name));
 const heading=`<p class="v319-who">${E(s.ctx.site)} · ${identity}</p>`;
 const cancel='<button type="button" data-close>Abbrechen</button>';
 const payload={id,action,revision:record.revision319,request_id:key()};
 function run(title,contents,label,fn){
  const modal=dialog(title,`<form id="v319" class="stack">${heading}${contents}
    <div class="row between">${cancel}<button type="submit" class="primary">${label}</button></div></form>`);
  const f=modal.querySelector('#v319');
  f.onsubmit=async e=>{
   e.preventDefault();
   const button=f.querySelector('[type=submit]');
   if(button.disabled)return;
   button.disabled=true;
   try{await fn(f)}catch(err){caught(err)}
   finally{button.disabled=false}
  };
  return f
 }
 function inputStep(previous={}){
  const f=run(labels[action],`<p class="muted">${E(hint)}</p>${body?'<div class="fields">'+body+'</div>':''}`,
   'Vorschau prüfen',async formEl=>{
     const entries=form(formEl);
     const preview=await call('vertrag.preview',{...payload,...entries});
     if(formEl.isConnected&&formEl.closest('dialog').open)confirmStep(entries,preview)
   });
  for(const [k,v] of Object.entries(previous))f.elements[k].value=v;
  if(action==='pause')f.elements.from.onchange=()=>{
   f.elements.to.min=f.elements.from.value;
   if(f.elements.to.value<f.elements.from.value)f.elements.to.value=f.elements.from.value
  }
 }
 function confirmStep(entries,p){
  const result=master?changed(p):impact(p);
  const review=`<div class="row between"><h3>${labels[action]}</h3>
   <button type="button" class="link" data-v319-back>Zurück zur Eingabe</button></div>
   ${result}<label class="check"><input type="checkbox" name="confirm" required value="yes">
   Ich bestätige die angezeigte Änderung im Testbestand.</label>`;
  const f=run('Vorschau prüfen',review,master?'Stammdaten speichern':'Vertragsänderung speichern',async formEl=>{
   const back=formEl.querySelector('[data-v319-back]');
   back.disabled=true;
   let response;
   try{response=await call('vertrag.apply',{...payload,...entries,proof:p.proof,confirm:form(formEl).confirm})}
   finally{back.disabled=false}
   if(formEl.isConnected)close();
   await refresh();
   toast(response.repeat?'Bereits gespeichert.':master?'Stammdaten aktualisiert.':p.title+' · Im Vertragsverlauf dokumentiert.')
  });
  f.querySelector('[data-v319-back]').onclick=()=>inputStep(entries)
 }
 inputStep()
}
window.modules.vertrag={board,edit,contract,open,schedule};
})();
