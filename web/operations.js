/* Studioverwaltung. Das Datum und die Kennzahlen stammen aus dem Betriebsdienst. */
(()=>{
'use strict';
const {esc:E,icon:I,day,badge,call,refresh,go,download,token,site,form,dialog,close,toast,caught,browserIssue}=window.ui;
const kinds={inspection:'Prüfung',maintenance:'Wartung',repair:'Reparatur',task:'Aufgabe',course:'Kurs',done:'Erledigt',forecast:'Prognose',stopped:'Storniert'};
const repairSteps={assign:'Reparatur beauftragen',report:'Rückmeldung erfassen',rework:'Nacharbeit anfordern',accept:'Abnahme prüfen',cancel:'Auftrag stornieren'};
const repairEvents={assign:'Beauftragt',report:'Rückmeldung',rework:'Nacharbeit angefordert',fault:'Neue Störung',accept:'Abgenommen',cancel:'Storniert'};
const repairState={assigned:'Beauftragt',rework:'Nacharbeit offen',reported:'Abnahme offen'};
const labels={calendar:'Kalender',mail:'Posteingang',devices:'Geräte',metrics:'Kennzahlen',analysis:'Monatsanalyse'};
const symbols={calendar:'courses',mail:'envelope',devices:'equipment',metrics:'statistics',analysis:'finance'};
const library={betrieb:'calendar',kalender:'calendar',posteingang:'mail',geraete:'devices',kennzahlen:'metrics',analyse:'analysis'};
const deviceStatus={ok:'Bereit',dirty:'Reinigung',broken:'Defekt',offline:'Offline'};
const decisionStatus={pending:'Offen',done:'Bearbeitet',deferred:'Zurückgestellt',denied:'Abgelehnt'};
const mailStatus={new:'Neu',assigned:'In Arbeit',closed:'Erledigt'};
const categories={complaint:'Beschwerde',cancel:'Kündigung',pause:'Ruhezeit',payment:'Zahlung',device:'Gerät',other:'Sonstiges'};
const outcomes={passed:'Ohne Befund',advisory:'Mit Hinweis',failed:'Mangel festgestellt'};
const assetCost=n=>Number.isInteger(n)?(n/100).toLocaleString('de-DE',{style:'currency',currency:'EUR'}):'Nicht erfasst';
const pad=n=>String(n).padStart(2,'0');
const key=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const row=(a,b)=>`<div class="row between">${a}${b}</div>`;
const tag=(title,c='neutral')=>badge(title,c);
const attr=(k,v)=>` data-${k}="${E(v)}"`;
const button=(name,label,css='sm',extra='')=>`<button type="button" class="${css}"${attr('ops',name)}${extra}>${label}</button>`;
const plus=(name,label,extra='')=>button(name,I('plus')+' '+label,'primary sm',extra);
const options=(items,selected)=>Object.entries(items).map(([v,n])=>`<option value="${E(v)}"${v===selected?' selected':''}>${E(n)}</option>`).join('');
const input=(title,name,value='',attr='required',type='text')=>`<label>${title}<input type="${type}" name="${name}" value="${E(value)}" ${attr}></label>`;
const dateField=(title,name,date)=>input(title,name,date,'min="1900-01-01" max="2150-12-31" required','date');
const note=(title='Prüfvermerk',required=true)=>`<label class="full">${title}<textarea name="note" maxlength="600" ${required?'required':''}></textarea></label>`;
const blank=(title,msg='')=>`<div class="op-blank"><strong>${E(title)}</strong><small>${E(msg)}</small></div>`;
const dateText=iso=>day(iso)+(iso&&iso.length>10?' · '+E(iso.slice(11,16))+' Uhr':'');
const monthText=iso=>new Date(iso+'-15T12:00Z').toLocaleDateString('de-DE',{month:'long',year:'numeric',timeZone:'UTC'});
const shortDay=iso=>new Date(iso+'T12:00Z').toLocaleDateString('de-DE',{day:'numeric',month:'short',timeZone:'UTC',weekday:'short'});
const shift=(month,by)=>new Date(Date.UTC(+month.slice(0,4),+month.slice(5)-1+by,1)).toISOString().slice(0,7);
const weekEnd=iso=>new Date(Date.parse(iso+'T12:00Z')+6*86400000).toISOString().slice(0,10);
const nfmt=n=>Number(n||0).toLocaleString('de-DE');
const visits=n=>nfmt(n)+(n===1?' Zutritt':' Zutritte');
const fresh=()=>({tab:'calendar',month:'',range:'month',selected:'',offset:0,mailID:0,filter:'all',device:''});
let state=fresh(),owner='',jump='';
function open(name){
 if(!Object.prototype.hasOwnProperty.call(library,name))return false;
 jump=library[name];return true;
}
function render(){
 return '<section id="op-root" class="smg-ops" aria-label="Studiobetrieb" aria-busy="true"><div class="card">Betriebsdaten werden geladen …</div></section>'
}
function bind(studio){
 const mount=document.getElementById('op-root'),session=token(),loc=studio.ctx.site;
 const signature=session+'|'+loc;
 if(owner!==signature||jump){
   state=fresh();owner=signature;if(jump){state.tab=jump;jump=''}
 }
 const view=state;
 const active=()=>mount.isConnected&&loc===site()&&session===token()&&view===state;
 let data,next=[],serial=0;
 const device=code=>data.devices.find(d=>d.code===code);
 const deviceLabel=code=>code?(device(code)?.name||code):'Studio';
 const choosePlan=id=>data.plans.find(p=>p.id===Number(id));
 const records=()=>view.filter==='all'?data.mail:data.mail.filter(m=>m.state===view.filter);
 const currentMail=()=>records().find(m=>m.id===view.mailID)||records()[0];
 const currentDevice=()=>data.devices.find(d=>d.code===view.device)||data.devices.find(d=>d.status!=='ok')||data.devices[0];
 function tabs(){
   const links=Object.entries(labels).filter(([name])=>name!=='mail'||data.can.mail).map(([name,label])=>{
    const count=name==='mail'?data.kpi.openMail:name==='devices'?data.kpi.blocked:0;
    return button('tab',I(symbols[name])+label+(count?`<span class="op-count">${nfmt(count)}</span>`:''),'op-nav',attr('tab',name)+` aria-pressed="${view.tab===name}"`);
   });
   return `<div class="op-tabs" role="group" aria-label="Bereich">${links.join('')}</div>`
 }
 function monthPicker(){
   return `<div class="op-month"><div>${button('previous','‹','op-arrow',' aria-label="Vorheriger Monat"'+(data.month==='1900-01'?' disabled':''))}
    <strong>${E(monthText(data.month))}</strong>${button('next','›','op-arrow',' aria-label="Nächster Monat"'+(data.month==='2150-12'?' disabled':''))}</div>
    ${button('thisMonth','Dieser Monat','sm')}${button('nextMonth','Nächster Monat','sm',data.today.startsWith('2150-12')?' disabled':'')}</div>`;
 }
 async function load(){
   const ticket=++serial;
   mount.setAttribute('aria-busy','true');
   try{
    const args={includeMail:view.tab==='mail'};
    if(view.month)args.month=view.month;
    if(args.includeMail){
      args.mailFilter=view.filter;
      if(view.offset)args.offset=view.offset;
      if(view.mailID)args.mailFocus=view.mailID;
    }
    const r=await call('ops.view',args,()=>active()&&ticket===serial);
    if(!active()||ticket!==serial||r.site!==loc)return;
    if(view.tab==='analysis'){
      r.analysis=await call('ops.analysis',{month:r.month});
      if(!active()||ticket!==serial||r.analysis.site!==loc)return;
    }
    data=r;next=[];if(args.includeMail)view.offset=r.offset;
    if(view.tab==='mail'&&!r.can.mail)view.tab='calendar';
    if(view.tab==='calendar'&&view.range==='week'){
      const end=weekEnd(r.today).slice(0,7);
      if(end>r.month&&end<='2150-12'){
       const following=await call('ops.view',{month:end,includeMail:false});
       if(!active()||ticket!==serial||following.site!==loc)return;
       next=following.calendar
      }
    }
    draw();
   }catch(e){
    if(!active()||ticket!==serial)return;
    mount.innerHTML=`<div class="card">${button('retry','Betriebsdaten neu laden')}</div>`;caught(e)
   }finally{if(ticket===serial)mount.setAttribute('aria-busy','false')}
 }
 function draw(){
   const focus=mount.contains(document.activeElement)?document.activeElement:null;
   const list=mount.querySelector('.op-list');
   const scroll=focus?.closest('.op-list')&&list?list.scrollTop:0;
   const content={calendar,devices,mail:inbox,metrics,analysis:()=>window.monthAnalysis.render(data.analysis,monthPicker(),studio.brand)};
   mount.innerHTML=tabs()+content[view.tab]();
   mount.dataset.tab=view.tab;
   if(view.tab==='analysis')window.monthAnalysis.bind(mount,data.analysis,active,load,studio.brand);
   if(scroll&&mount.querySelector('.op-list'))mount.querySelector('.op-list').scrollTop=scroll;
   if(focus?.dataset.ops){
    const same=Array.from(mount.querySelectorAll('[data-ops]')).find(el=>el.dataset.ops===focus.dataset.ops&&el.dataset.id===focus.dataset.id&&el.dataset.tab===focus.dataset.tab);
    same?.focus({preventScroll:true})
   }
 }
 function overview(){
   const k=data.kpi;
   const tile=(title,value,detail,cmd,icon,alert=false)=>button(cmd,`<span class="op-tile-label">${I(icon)}${title}</span><b>${nfmt(value)}</b><small>${detail}</small>`,'op-tile'+(alert&&value?' hot':''));
   return `<div class="op-summary">
    ${tile('Überfällig',k.overdue,'Prüfung / Wartung','overdue','operations',true)}
    ${tile('Fällig im Monat',k.due,'Offene Termine','planned','courses')}
    ${tile('Gesperrt',k.blocked,'Von '+nfmt(data.devices.length)+' Geräten','deviceTab','equipment',true)}
    ${data.can.mail?tile('Offene Nachrichten',k.openMail,'Alle Zeiträume','mailTab','envelope'):tile('Abgeschlossen',k.completed,'Im gewählten Monat','done','tasks')}
   </div>`
 }
 function calendar(){
   const m=data.month,today=data.today;
   const start=(new Date(m+'-01T12:00Z').getUTCDay()+6)%7;
   const days=new Date(Date.UTC(+m.slice(0,4),+m.slice(5),0)).getUTCDate();
   const calendar=data.calendar;
   let grid=['Mo','Di','Mi','Do','Fr','Sa','So'].map(x=>`<span class="op-weekday">${x}</span>`).join('');
   for(let j=0;j<start;j++)grid+='<span class="op-empty"></span>';
   for(let j=1;j<=days;j++){
     const date=m+'-'+pad(j),events=calendar.filter(e=>e.date===date);
     const dots=[...new Set(events.map(e=>e.kind))].map(kind=>`<i class="op-key ${E(kind)}"></i>`).join('');
     const active=view.selected===date||view.range==='today'&&date===today;
     grid+=button('day',`<span>${j}</span>${events.length?'<b>'+events.length+'</b>':''}<small>${dots}</small>`,
      'op-day'+(date===today?' today':'')+(active?' picked':''),
      attr('id',date)+` aria-pressed="${active}" aria-label="${day(date)}, ${events.length} Termine"`+(date===today?' aria-current="date"':''));
   }
   const legend=Object.entries(kinds).filter(([k])=>!['stopped','forecast','task','course','repair'].includes(k)||calendar.some(e=>e.kind===k)).map(([k,label])=>`<span><i class="op-key ${k}"></i>${label}</span>`).join('');
   const alerts=data.plans.filter(p=>p.priority&&p.priority!=='later');
   const first=alerts[0];
   const headsUp=!first?'':`<div class="asset-reminder ${first.priority==='late'?'late':''}">
     <span>${I('courses')}</span><div><b>${first.priority==='late'?'Frist überschritten':first.priority==='today'?'Heute fällig':'Im Vorlauf'} · ${E(first.title)}</b>
     <small>${day(first.due)} · ${E(deviceLabel(first.code))}${data.can.edit?' · '+E(first.responsible||'Zuständigkeit offen'):''}</small></div>
     ${button('attention',nfmt(alerts.length)+' im Blick '+I('chev'),'sm')}</div>`;
   return overview()+headsUp+`<div class="op-panels">
    <article class="card op-card op-schedule">
     ${monthPicker()}
     <div class="op-grid" role="group" aria-label="Tage im Monat">${grid}</div>
     <div class="op-legend">${legend}</div>
    </article>
    <article class="card op-card op-timeline">${agenda()}</article>
   </div>`
 }
 function agenda(){
   const today=data.today;
   const filters={today:'Heute',week:'7 Tage',month:'Monat'};
   const titles={...filters,week:'Nächste 7 Tage',month:'Monatsplan',day:shortDay(view.selected||today),overdue:'Überfällige Termine',planned:'Prüfung & Wartung',done:'Abgeschlossen',attention:'Fristen im Blick'};
   let items=data.calendar;
   switch(view.range){
    case 'today':items=items.filter(t=>t.date===today);break;
    case 'day':items=items.filter(t=>t.date===view.selected);break;
    case 'week':items=items.concat(next).filter(t=>t.date>=today&&t.date<=weekEnd(today));break;
    case 'planned':items=items.filter(t=>['inspection','maintenance'].includes(t.kind));break;
    case 'done':items=items.filter(t=>t.kind==='done');break;
    case 'overdue':items=data.plans.filter(p=>p.due&&p.due<today).map(p=>({...p,date:p.due}));break;
    case 'attention':items=data.plans.filter(p=>p.priority&&p.priority!=='later').map(p=>({...p,date:p.due}));break;
   }
   const filter=Object.entries(filters).map(([mode,text])=>button('range',text,'sm',attr('id',mode)+` aria-pressed="${mode===view.range}"`)).join('');
   const content=items.slice().sort((a,b)=>a.date.localeCompare(b.date)||(a.time||'').localeCompare(b.time||'')).map(t=>{
    const plan=['inspection','maintenance','forecast'].includes(t.kind)?choosePlan(t.id):null;
    const sub=[t.code?deviceLabel(t.code):'',t.time?t.time+' Uhr':'',plan?.responsible].filter(Boolean).map(E).join(' · ');
    const late=t.date<today&&['inspection','maintenance','task','repair'].includes(t.kind);
    const inner=`<span class="op-pin ${E(t.kind)}"><strong>${E(t.date.slice(8,10))}</strong><small>${E(new Date(t.date+'T12:00Z').toLocaleDateString('de-DE',{month:'short',timeZone:'UTC'}))}</small></span>
     <span><small class="op-type ${late?'late':''}">${E(kinds[t.kind]||'Termin')}${late?' · überfällig':plan?.priority==='soon'&&t.kind!=='forecast'?' · im Vorlauf':''}</small><b>${E(t.title)}</b>${sub?'<small>'+sub+'</small>':''}</span>`;
    return button('appointment',inner+I('chev'),'op-event',attr('id',t.id)+attr('kind',t.kind)+attr('date',t.date))
   }).join('');
   return row(`<h2>${E(titles[view.range])}</h2>`,data.can.edit?plus('plan','Termin'):'')+
    `<div class="op-switch">${filter}</div><div class="op-events">${content||blank('Keine Termine','Wähle einen anderen Zeitraum.')}</div>`
 }

 function progress(m){
   if(m.published)return m.published.opened?'Im Konto geöffnet':'Im Konto sichtbar';
   if(m.history?.length&&m.state==='assigned')return 'Folgemeldung erhalten';
   return ''
 }
 function correspondence(m){
   const h=m.history||[];
   if(!h.length)return '';
   const pair=x=>`<div class="reply-card" data-correspondence>
      <small>Studio · ${dateText(x.reply.at)} · Geöffnet am ${dateText(x.reply.opened)}</small>
      <p class="reply-text pre">${E(x.reply.body)}</p>
      <strong>Folgemeldung · ${dateText(x.at)}</strong><p class="reply-text pre">${E(x.body)}</p>
    </div>`;
   return (h.length>1?`<details class="reply-version"><summary>Frühere Folgemeldungen (${h.length-1})</summary>${h.slice(0,-1).map(pair).join('')}</details>`:'')+pair(h[h.length-1])
 }
 function inbox(){
   const list=records(),item=currentMail(),total=data.mailMatches??data.mailTotal??data.mail.length,offset=data.offset||0,limit=data.limit||50;
   const filters=['all','new','assigned','closed'].map(kind=>button('mailFilter',kind==='all'?'Alle':mailStatus[kind],'sm',attr('id',kind)+` aria-pressed="${view.filter===kind}"`)).join('');
   const entries=list.map(m=>button('message',`<span class="op-meta">${tag(mailStatus[m.state],m.state==='new'?'warn':m.state==='closed'?'good':'neutral')}<small>${dateText(m.received)}</small></span><b>${E(m.subject)}</b><small>${E(m.sender)}</small>
     ${m.photo?'<small class="op-has-pic">Foto zum Hinweis</small>':''}
     ${m.service?.hold?`<small class="svc-preview">${I('equipment')} ${E(deviceLabel(m.service.code))} · ${m.service.anotherHold?'Neue Sperre':serviceTitle[m.service.phase]}</small>`:''}
     ${progress(m)?`<small class="reply-preview">${progress(m)}</small>`:''}
     ${m.draft&&!m.published?`<small class="reply-preview">${m.needsReview?'Prüfung erneuern':m.draft.reviewed?'Intern geprüft':'Antwortentwurf'} · Version ${m.draft.revision}</small>`:''}`,
               'op-entry',attr('id',m.id)+` aria-pressed="${item?.id===m.id}"`)).join('');
   const pager=total>limit?row(button('olderPage','Zurück','sm',offset===0?' disabled':''),`<span class="muted small">${offset+1}–${Math.min(total,offset+limit)} von ${total}</span>`+button('newerPage','Weiter','sm',offset+limit>=total?' disabled':'')):'';
   return `<div class="op-panels side">
    <article class="card op-card">
     ${row('<h2>Posteingang</h2>',tag(nfmt(data.kpi.openMail)+' offen','neutral'))}
     <small aria-live="polite">${total} von ${data.mailTotal} Nachrichten · alle Seiten</small><div class="op-switch">${filters}</div>
     <div class="op-list">${entries||blank(data.mailTotal?'Keine passenden Nachrichten':'Kein Posteingang',data.mailTotal?'Anderen Filter wählen.':'Erfasse eine E-Mail oder importiere eine Textnachricht im EML-Format.')}</div>
     ${pager}
     <div class="op-buttons">${plus('newMail','E-Mail erfassen')}${button('importMail','EML importieren')}</div>
    </article>
    <article class="card op-card op-read">${item?readMail(item):blank('Noch keine Nachricht ausgewählt','Die Zuordnung und Bearbeitung erfolgen hier im Studio.')}</article>
   </div>`
 }
 async function showPhoto(b,id){
   const item=currentMail(),panel=b.closest('.op-photo').querySelector('.op-picture');
   if(!item?.photo||item.id!==id)return;
   if(!panel.hidden){
     panel.hidden=true;panel.textContent='';b.setAttribute('aria-expanded','false');b.textContent='Foto ansehen';return
   }
   b.disabled=true;
   try{
     const answer=await call('ops.photo',{id});
     if(!active()||!panel.isConnected||document.hidden||currentMail()!==item)return;
     if(answer.id!==id||typeof answer.image!=='string'||!answer.image.startsWith('data:image/png;base64,')){
       toast('Bild nicht verfügbar. Bitte den Posteingang neu laden.',true);return
     }
     const img=new Image();
     img.alt='Bild zur Nachricht #'+id;
     img.src=answer.image;
     panel.append(img);panel.hidden=false;
     b.setAttribute('aria-expanded','true');b.textContent='Foto ausblenden'
   }finally{b.disabled=false}
 }
 const serviceTitle={blocked:'Sperre aktiv',assigned:'In Reparatur',rework:'Nacharbeit offen',
   reported:'Abnahme offen',cancelled:'Auftrag storniert',accepted:'Abgenommen',released:'Freigegeben',
   detached:'Bezug gelöst',unknown:'Status prüfen'};
 const serviceVersion=m=>m.service?{serviceVersion:m.service.version}:{};
 function serviceHistory(s){
   if(!s)return '';
   const steps={report:'Störung gemeldet',attach:'Verknüpft',detach:'Verbindung gelöst'};
   return `<details class="op-detail svc-history"><summary>Zuordnung · Verlauf (${s.history.length}${s.revision>8?' neueste':''})</summary>
     ${s.history.map(x=>`<div class="op-history"><b>${steps[x.action]} · ${E(x.code)} · Prüfung #${x.hold}</b>
         <small>${dateText(x.at)} · ${E(x.actor)}</small><p class="pre">${E(x.note)}</p></div>`).join('')}</details>`
 }
 function serviceCard(m){
   if(m.category!=='device'||!m.canDraft)return '';
   const s=m.service,write=m.state==='assigned',linked=s?.hold;
   const code=linked?s.code:m.code,x=device(code);
   if(!linked){
    if(!write&&!s)return '';
    return `<section class="svc-card"><div class="svc-id">${I('equipment')}<div><h3>Störung zuordnen</h3>
      <small>${x?'Gerätehinweis · '+E(x.name)+' · '+E(x.code):'Noch keine Prüfaufgabe verknüpft'}</small></div></div>
      ${write?(data.devices.length?`<div class="op-buttons">${button('serviceLink','Gerät und Sperre prüfen','sm')}</div>`:'<small>Zuerst ein Gerät im Geräteverzeichnis erfassen.</small>'):''}
      ${serviceHistory(s)}</section>`
   }
   const done=['accepted','released'].includes(s.phase);
   const steps=done?3:s.phase==='reported'?2:['assigned','rework'].includes(s.phase)?1:0;
   const names=['Störung',s.phase==='rework'?'Nacharbeit':'Auftrag','Rückmeldung','Freigabe'];
   const timeline=done&&s.phase==='released'?['Störung','Freigabe']:names;
   const state=s.phase==='reported'?'Werkstatt hat zurückgemeldet. Die technische Freigabe steht aus.':
    s.phase==='cancelled'?'Das Gerät bleibt gesperrt. Einen neuen Auftrag oder die Freigabe prüfen.':
    s.current?'Die Sperre gilt bis zur bestätigten Freigabe.':
    s.anotherHold?'Neue, eigenständige Sperre am Gerät. Vor der Antwort den aktuellen Stand prüfen.':
    done?'Diese Sperre ist beendet. Die Antwort im Posteingang separat prüfen.':'Verlauf in der Geräteakte prüfen.';
   const action=s.current&&x&&data.can.edit&&write?
      repairButton(x,!x.repair?'assign':x.repair.state==='reported'?'accept':'report'):'';
   return `<section class="svc-card ${s.anotherHold?'svc-new':''}" aria-label="Gerätebezug">
     <div class="svc-head"><div class="svc-id">${I('equipment')}<div><h3>${E(x?.name||s.code)}</h3>
       <small>${E(s.code)} · Prüfung #${s.hold}${s.repairId?' · Auftrag #'+s.repairId:''}</small></div></div>
       ${tag(serviceTitle[s.phase],done?'good':s.phase==='rework'?'bad':'warn')}</div>
     <ol class="svc-path">${timeline.map((name,i)=>`<li class="${i<=steps?'svc-done':''}">${name}</li>`).join('')}</ol>
     <div class="svc-note"><b>${s.anotherHold?'Andere Sperre aktiv':s.current?'Gesperrt · '+E(deviceStatus[x.status]):done?'Prüfung abgeschlossen':'Status offen'}</b>
       <small>${state}</small></div>
     ${x?.repair&&s.current&&data.can.edit?`<small>${E(x.repair.contractor)} · Frist ${day(x.repair.due)} · ${E(x.repair.scope)}</small>`:''}
     <div class="op-buttons">${action}${button('deviceTab','Gerät öffnen','sm',attr('id',code))}
       ${write?button('unlinkService','Zuordnung lösen','link'):''}</div>
     ${serviceHistory(s)}
   </section>`
 }
 function serviceEditor(m,detach=false){
   const s=m.service;
   const code=detach?s.code:m.code;
   const f=edit(detach?'Zuordnung lösen':'Gerätestörung prüfen',`
     <div class="notice full">Nachricht #${m.id} · ${E(m.subject)}</div>
     ${detach?`<p class="full"><strong>${E(deviceLabel(code))} · Prüfung #${s.hold}</strong><br>Die technische Aufgabe und ein offener Werkstattauftrag bleiben bestehen.</p>`:
     `<label class="full">Gerät<select name="code" required><option value="">Bitte auswählen</option>
       ${data.devices.map(x=>`<option value="${E(x.code)}" ${code===x.code?'selected':''}>${E(x.name)} · ${E(x.code)}</option>`).join('')}</select></label>
       <div id="svc-state" class="full"></div>`}
     ${note('Interner Zuordnungsgrund')}
     <small class="full">Diese Notiz bleibt beim Servicevorgang. Keine persönlichen Angaben in die technische Meldung übernehmen.</small>
     <label class="check full"><input type="checkbox" name="confirm" required><span id="svc-confirm">${detach?'Diese Verbindung ausdrücklich lösen.':'Gerät und Vorgang wurden geprüft.'}</span></label>`,
      detach?'Verbindung lösen':'Zuordnung bestätigen','serviceLink',d=>{
       const x=device(detach?code:d.code);
       if(!x)return;
       const action=detach?'detach':x.task_id?'attach':'report';
       return {id:m.id,task_id:m.task_id,action,code:x.code,deviceRevision:x.revision,
         ...(action==='report'?{status:d.status}:{hold:detach?s.hold:x.task_id}),
         confirmed:!!d.confirm,followups:m.history?.length||0,note:d.note,...serviceVersion(m)}
      });
   if(detach)return;
   f.elements.code.onchange=()=>{
     const x=device(f.elements.code.value),held=!!x?.task_id;
     f.elements.confirm.checked=false;
     f.querySelector('[type=submit]').disabled=!x;
     f.querySelector('[type=submit]').textContent=held?'Sperre verknüpfen':x?'Melden und sperren':'Zuordnung bestätigen';
     f.querySelector('#svc-confirm').textContent=held?'Ich habe geprüft, dass es sich um genau diese Sperre handelt.':
       x?'Ich habe die Störung geprüft und möchte das Gerät jetzt sperren.':'Gerät prüfen.';
     const field=f.querySelector('#svc-state');
     field.innerHTML=!x?'':held?`<div class="notice warn"><b>${deviceStatus[x.status]} · Prüfung #${x.task_id}</b>
       <p>Letzte Meldung am ${dateText(x.updated)}. Die vorhandene Prüfaufgabe bleibt bestehen.</p></div>`:
       `<div class="stack"><label>Festgestellte Störung<select name="status" required><option value="">Bitte auswählen</option>
         ${options({broken:'Defekt',dirty:'Reinigung',offline:'Offline'})}</select></label>
         <small>Das Gerät ist derzeit freigegeben. Die Meldung richtet eine Sperre und eine technische Prüfaufgabe ein.</small></div>`;
     if(f.elements.status)f.elements.status.onchange=()=>{f.elements.confirm.checked=false}
   };
   f.elements.code.onchange()
 }
 function decisionPanel(m){
   if(m.requestType!=='deletion')return '';
   const review=m.deletionReview;
   if(!review)return '<p class="notice">Die Studioleitung entscheidet nach der Zuordnung über die einzelnen Bereiche. Das Schließen des Gesprächs löscht keine Daten.</p>';
   return `<section class="reply-card"><h3>Entscheidungen zum Löschantrag</h3>
     <p>Die Entscheidung wird im Mitgliedskonto sichtbar. Sie löscht keine Daten und ändert den Gesprächsstatus nicht.</p>
     ${review.areas.map(a=>`<div class="op-body">
       ${row('<b>'+E(a.label)+'</b>',tag(decisionStatus[a.result],a.result==='deferred'?'warn':'neutral'))}
       ${a.explanation?`<p>${E(a.explanation)}</p><small>${dateText(a.at)} · ${E(a.actor)}</small>`:''}
       ${a.due?`<p>Wiedervorlage · ${day(a.due)}${a.due<=data.today?' · fällig':''}</p>`:''}
       ${['pending','deferred'].includes(a.result)?button('decision','Entscheiden','sm',attr('id',a.area)):''}
     </div>`).join('')}</section>`
 }
 function decide(m,area){
   const review=m.deletionReview,entry=review?.areas.find(a=>a.area===area);
   if(!entry||!['pending','deferred'].includes(entry.result))return;
   const f=edit('Löschantrag · '+E(entry.label),`
     <p class="full">Antrag #${m.id} · Mitglied M-${m.appMember} · ${E(loc)}</p>
     <label class="full">Ergebnis und Begründung<select name="reason" required>
       <option value="">Bitte auswählen</option>
       ${review.choices.map(c=>`<option value="${E(c.reason)}">${decisionStatus[c.result]} · ${E(c.explanation)}</option>`).join('')}
     </select></label>
     <label class="full" hidden>Wiedervorlage<input name="due" required disabled type="date" min="${review.earliest}" max="${review.latest}"></label>
     <p class="full notice">Die Entscheidung dokumentiert die Prüfung. Sie löscht weder Daten noch Belege.</p>
     <label class="check full"><input name="confirm" required type="checkbox">Ich habe den Bereich geprüft und gebe das Ergebnis für das Mitglied frei.</label>`,
     'Entscheidung freigeben','deletionDecision',v=>({id:m.id,task_id:m.task_id,area,revision:review.revision,
       reason:v.reason,confirmed:!!v.confirm,...(v.due?{due:v.due}:{})}));
   const {reason,due}=f.elements;
   reason.onchange=()=>{
     due.disabled=review.choices.find(c=>c.reason===reason.value)?.result!=='deferred';
     due.parentNode.hidden=due.disabled;
     if(due.disabled)due.value=''
   }
 }
 function readMail(m){
   const customer=studio.members.find(x=>x.id===m.member_id);
   const meta=(m.appMember?tag('Mitglieder-App','good')+' ':'')+tag(categories[m.category]||'Sonstiges')+' '+tag(mailStatus[m.state],m.state==='closed'?'good':m.state==='new'?'warn':'neutral');
   const assigned=m.state!=='new';
   const details=assigned?`<div class="op-body"><h3>Bearbeitung</h3>
      <p>${customer?`<button class="link" data-member="${customer.id}">${E(customer.name)} · M-${customer.id}</button>`:'Ohne Mitgliedszuordnung'} · ${button('tasks','Aufgabe #'+m.task_id,'link',attr('id',m.task_id))}</p>
      ${m.note?`<p class="pre">${E(m.note)}</p>`:''}
      ${m.resolution?`<hr><strong>Abschluss · ${dateText(m.closed)} · ${E(m.closed_by)}</strong><p class="pre">${E(m.resolution)}</p>`:''}</div>`:
    `<div class="notice">${m.appMember?'Mitgliedskonto M-'+m.appMember+' fest zugeordnet.':m.matches.length?m.matches.length===1?'Eine passende Absenderadresse gefunden.':'Mehrere Profile mit dieser Absenderadresse.':'Keine eindeutige Zuordnung über die Absenderadresse.'} Prüfe die Identität und den Inhalt vor der Bearbeitung.</div>`;
   return `<div class="op-meta"><span>${meta}</span><small>#${m.id} · ${dateText(m.received)}</small></div>
    <div><h2>${E(m.subject)}</h2><p class="muted">${E(m.sender)}</p></div>
    <p class="op-mail pre">${E(m.body)}</p>
    ${m.photo?`<section class="op-photo">
      <div class="op-buttons">${button('photo','Foto ansehen','sm',attr('id',m.id)+' aria-expanded="false"')}
      ${button('removePhoto','Foto löschen','sm danger',attr('id',m.id))}</div>
      <div class="op-picture" hidden></div></section>`:''}
    ${correspondence(m)}
    ${serviceCard(m)}
    ${details}
    ${decisionPanel(m)}
    ${assigned?replyPanel(m):''}
    <div class="op-buttons">${m.state==='new'?button('triage','Prüfen und zuordnen','primary sm',attr('id',m.id)):m.state==='assigned'&&m.canDraft!==false?button('closeMail','Bearbeitung abschließen','primary sm',attr('id',m.id)):''}
     ${m.category==='device'&&!m.service?.hold?button('deviceTab',m.code?'Gerät '+E(m.code)+' öffnen':'Zu den Geräten','',attr('id',m.code||'')):''}</div>
    <small class="muted">Eine Zuordnung ändert keinen Vertrag und löst keine Zahlung aus. ${m.appMember?'Eine Antwort wird erst durch ausdrückliche Freigabe im Mitgliedskonto sichtbar.':'Antworten werden hier nur intern dokumentiert.'}</small>`
 }
 function replyPanel(m){
   if(m.canDraft===false)return '<small class="muted">Entwürfe sind für die zuständige Person und die Studioleitung sichtbar.</small>';
   const writable=m.state==='assigned',d=m.draft;
   if(!m.canDraft)return '';
   if(m.published){
     const x=m.published;
     return `<section class="reply-card">
       ${row('<h3>Studioantwort</h3>',tag(progress(m),'good'))}
       <small>Version ${x.revision} · ${dateText(x.at)} · ${E(x.actor)}</small>
       <p class="reply-text pre">${E(x.body)}</p>
       <small>${x.opened?'Im Konto geöffnet am '+dateText(x.opened):'Noch keine Öffnung bestätigt.'} Keine E-Mail versendet.</small>
       <div class="op-buttons">${button('versions','Entwurfsverlauf','link')}</div>
     </section>`
   }
   if(!d&&!writable)return m.draftBase?button('versions','Entwurfsverlauf','link'):'';
   return `<section class="reply-card">
     ${row('<h3>Antwortentwurf</h3>',tag(m.needsReview?'Prüfung erneuern':d?.reviewed?'Intern geprüft':'Nur intern',m.needsReview?'warn':d?.reviewed?'good':'neutral'))}
     ${d?`<small>Version ${d.revision} · ${dateText(d.at)} · ${E(d.actor)}</small>
        <p class="reply-text pre">${E(d.body)}</p>`:'<small>Erstelle eine interne Antwort aus Textbausteinen oder eigenem Text.</small>'}
     <div class="op-buttons">
       ${m.appMember&&writable&&d?.reviewed&&!m.needsReview?button('postReply','Im Konto freigeben','primary'):''}
       ${writable?button('draft',d?'Bearbeiten':'Entwurf anlegen'):''}
       ${writable&&d&&(!d.reviewed||m.needsReview)?button('reviewDraft','Intern prüfen'):''}
       ${d||m.draftBase?button('versions','Verlauf','link'):''}
     </div>
     ${m.needsReview&&writable?'<small>Der technische Stand hat sich geändert. Prüfe den Text erneut vor der Freigabe.</small>':''}
     <small>${writable?'Kein Versand. Der Abschluss ist unabhängig vom Entwurf.':'Abgeschlossen · Schreibgeschützt · Kein Versand'}</small>
   </section>`
 }
 function draftEditor(m){
   const d=m.draft;
   const blocks=[
    ['Eingang','Guten Tag,\n\nvielen Dank für Ihre Nachricht. Wir haben Ihre Anfrage erhalten.'],
    ['Rückfrage','Für die Zuordnung benötigen wir noch eine kurze Beschreibung des Anliegens. Bitte senden Sie uns keine sensiblen Daten.'],
    ['Rückruf','Wann passt Ihnen ein Rückruf durch unser Studioteam?'],
    ['Gruß','Viele Grüße\nIhr Studioteam']
   ];
   if(m.category==='device')blocks.splice(1,0,['Gerätehinweis','Welches Gerät war betroffen und wann ist Ihnen das Problem aufgefallen?']);
   const fields=`<div class="full notice"><b>${E(m.subject)}</b><p>Interner Text zu Nachricht #${m.id} · Kein Versand</p></div>
    <div class="full stack"><small>Baustein an der Schreibposition einfügen</small>
     <div class="op-buttons">${blocks.map(([name],i)=>`<button class="sm" type="button" data-insert="${i}">${name}</button>`).join('')}</div>
    </div>
    <label class="full">Antworttext<textarea name="body" id="reply-body" required maxlength="6000" rows="9">${E(d?.body)}</textarea></label>
    <small class="full muted">${d?.reviewed?'Eine Bearbeitung setzt den Prüfstatus zurück. ':''}Jede gespeicherte Änderung ergibt eine neue Version. Der Text bleibt im Posteingang.</small>`;
   const f=edit(d?'Antwortentwurf bearbeiten':'Antwortentwurf anlegen',fields,'Entwurf speichern','draft',
      v=>({id:m.id,task_id:m.task_id,revision:d?.revision||m.draftBase||0,body:v.body}));
   const body=f.elements.body;
   for(const b of f.querySelectorAll('[data-insert]'))b.onclick=()=>{
     const pos=body.selectionEnd;
     const pre=body.value.slice(0,pos),post=body.value.slice(pos);
     const text=(pre&&!pre.endsWith('\n')?'\n\n':'')+blocks[+b.dataset.insert][1]+(post&&!post.startsWith('\n')?'\n\n':'');
     if(body.value.length+text.length>body.maxLength){toast('Bitte den Entwurf auf höchstens 6.000 Zeichen kürzen.',true);return}
     body.setRangeText(text,pos,pos,'end');body.focus()
   };
   body.focus();body.setSelectionRange(body.value.length,body.value.length)
 }
 function reviewDraft(m){
   const d=m.draft;
   edit('Entwurf intern prüfen',`<div class="full reply-card"><b>${E(m.subject)} · Version ${d.revision}</b>
     <p class="reply-text pre">${E(d.body)}</p></div>
     ${m.service?.hold?`<p class="full notice">${E(deviceLabel(m.service.code))} · Prüfung #${m.service.hold} · ${serviceTitle[m.service.phase]}${m.service.anotherHold?' · Andere Sperre aktiv':''}</p>`:''}
     <label class="check full"><input type="checkbox" name="reviewed" required>Ich habe diese Version geprüft. Es erfolgt kein Versand.</label>`,
     'Prüfung vermerken','draft',v=>({id:m.id,task_id:m.task_id,revision:d.revision,reviewed:!!v.reviewed,...serviceVersion(m)}))
 }
 async function replyVersions(m){
   const modal=dialog('Versionsverlauf',`<div class="stack"><h3>${E(m.subject)}</h3>
    <small>Nachricht #${m.id} · Nur interne Entwürfe</small>
    <div id="reply-history" class="stack"></div><button id="reply-more" class="sm" type="button">Laden</button></div>`);
   const panel=modal.querySelector('#reply-history'),more=modal.querySelector('#reply-more');
   let before=null;
   async function loadPage(){
     if(!panel.isConnected||!active()||more.disabled)return;
     more.disabled=true;more.textContent='Verlauf wird geladen …';
     try{
       const r=await call('ops.drafts',{id:m.id,task_id:m.task_id,...(before?{before}:{})});
       if(!panel.isConnected||!active()||!modal.open||r.site!==loc||r.id!==m.id)return;
       panel.insertAdjacentHTML('beforeend',r.records.map(x=>`<details class="reply-version">
         <summary>Version ${x.revision} · ${x.reviewed?'Intern geprüft':'Entwurf'} · ${dateText(x.at)} · ${E(x.actor)}</summary>
         <p class="reply-text pre">${E(x.body)}</p></details>`).join(''));
       before=r.before;
       if(!before)more.remove()
     }catch(e){if(panel.isConnected&&active())caught(e)}
     finally{more.disabled=false;more.textContent='Ältere Versionen laden'}
   }
   more.onclick=loadPage;
   await loadPage()
 }
 function devTag(x){
   if(x.repair)return tag(repairState[x.repair.state],x.repair.state==='rework'||x.repair.due<data.today?'bad':'warn');
   return tag(x.status==='ok'?'Bereit':x.reported==='ok'?'Freigabe offen':deviceStatus[x.status],x.status==='ok'?'good':x.status==='dirty'||x.reported==='ok'?'warn':'bad')
 }
 function devices(){
   const current=currentDevice();
   const entries=[...data.devices].sort((a,b)=>Number(a.status==='ok')-Number(b.status==='ok')||a.name.localeCompare(b.name,'de')).map(x=>
    button('device',`<span>${I('equipment')}<span><b>${E(x.name)}</b><small>${E(x.code)}</small></span></span>${devTag(x)}`,
     'op-machine',attr('id',x.code)+` aria-pressed="${current?.code===x.code}"`)).join('');
   return `<div class="op-panels side">
    <article class="card op-card">
     ${row('<h2>Geräteverzeichnis</h2>',tag(nfmt(data.kpi.blocked)+' gesperrt',data.kpi.blocked?'warn':'good'))}
     ${data.can.device?plus('newDevice','Gerät erfassen'):''}
     <div class="op-list">${entries||blank('Noch keine Geräte','Erfasse ein Gerät mit einer eindeutigen Kennung.')}</div>
    </article>
    <article class="card op-card op-read">${current?readDevice(current):`<h2>Prüfungen im Studio</h2><p class="muted">Allgemeine Termine wie eine Raumprüfung können auch ohne feste Gerätezuordnung geplant werden.</p>${data.can.edit?plus('plan','Termin anlegen'):''}`}</article>
   </div>`
 }
 function dueLine(p){
   const mode=p.due<data.today?'bad':p.due===data.today||p.priority==='soon'?'warn':'neutral';
   return button('planDetail',`<span><b>${E(p.title)}</b><small>${E(kinds[p.kind])} · ${cycle(p)}${p.responsible?' · '+E(p.responsible):''}</small></span>${tag(day(p.due),mode)}${I('chev')}`,'op-due',attr('id',p.id))
 }
 function cycle(p){return p.months===0?'Einmalig':p.months===1?'Monatlich':'Alle '+p.months+' Monate'}
 function readDevice(x){
   const plans=data.plans.filter(p=>p.code===x.code&&p.due).sort((a,b)=>a.due.localeCompare(b.due));
   const history=(x.events||[]).map(t=>`<div class="op-history"><b>${t.kind==='release'?'Freigabe':'Meldung · '+E(deviceStatus[t.reported])}</b><small>${dateText(t.at)} · ${E(t.actor)}</small>${t.note?`<p class="pre">${E(t.note)}</p>`:''}</div>`).join('');
   return `<div class="op-meta"><span class="mono">${E(x.code)}</span>${devTag(x)}</div>
     <div><h2>${E(x.name)}</h2><p class="muted">Stand ${dateText(x.updated)}</p></div>
     <div class="notice ${x.status==='ok'?'':'warn'}"><b>${x.status==='ok'?'Betriebsbereit':'Nutzung gesperrt'} · Letzte Meldung „${E(deviceStatus[x.reported])}“</b>
      ${x.note?`<p class="pre">${E(x.note)}</p>`:''}
      ${x.status!=='ok'?'<p>Eine positive Meldung allein hebt die Sperre nicht auf. Leitung oder Technik müssen die Freigabe bestätigen.</p>':''}</div>
     <div class="op-buttons">${data.can.device?button('signal','Zustand melden','sm',attr('id',x.code)):''}
      ${x.status!=='ok'&&data.can.edit&&!x.repair?repairButton(x,'assign')+button('release','Freigabe prüfen','sm',attr('id',x.code)):''}
      ${x.task_id&&studio.ctx.role!=='tech'?button('tasks','Aufgabe #'+x.task_id,'link',attr('id',x.task_id)):''}</div>
     ${data.can.edit&&x.repair?repairPanel(x):''}
     ${data.can.edit?assetPanel(x):''}
     <hr>${row('<h3>Prüfung & Wartung</h3>',data.can.edit?plus('plan','Termin',attr('id',x.code)):'')}
     <div>${plans.map(dueLine).join('')||blank('Keine offenen Termine')}</div>
     ${history?`<details class="op-detail"><summary>Letzte Meldungen und Freigaben</summary>${history}</details>`:''}`
 }
 function loadHour(value,h){
   return pad(h)+'–'+pad(+h+1)+' Uhr · '+(value==null?'Keine Messung':nfmt(value)+' % Auslastung');
 }
 function occupancy(o){
   const title='<h2>Studioauslastung</h2>';
   if(!o?.minutes)return `<article class="card op-card op-occupancy">
     ${row(title,tag('Personenzähler'))}
     ${blank('Keine Messdaten für diesen Monat','Die Auslastung benötigt anonyme Zählwerte und die verfügbare Platzzahl. Stunden ohne Messung bleiben offen.')}
   </article>`;
   const summary=nfmt(o.minutes)+' Min. an '+nfmt(o.days)+(o.days===1?' Tag':' Tagen');
   const max=Math.max(...o.hours.filter(v=>v!=null));
   const scale=Math.max(5,Math.ceil(max/(max>50?25:5))*(max>50?25:5));
   const selected=o.hours.indexOf(max);
   const bars=o.hours.map((value,i)=>{
     const gap=value==null,label=loadHour(value,i);
     return `<button type="button" class="op-load${gap?' gap':value>100?' over':''}" data-ops="loadHour" data-id="${i}" title="${label}" aria-label="${label}" aria-pressed="${i===selected}">
       ${gap?'':`<span style="height:${value*100/scale}%"></span>`}</button>`
   }).join('');
   const stat=(label,value,detail,hot=false)=>`<div${hot?' class="hot"':''}><small>${label}</small><strong>${value}</strong><small>${detail}</small></div>`;
   return `<article class="card op-card op-occupancy">
    ${row(title,tag('Gemessen · '+summary))}
    <div class="op-occupancy-body">
     <div class="op-occupancy-values">
      ${stat('Auslastung',nfmt(o.rate)+' %','Im Messzeitraum',o.rate>100)}
      ${stat('Ø gleichzeitig',nfmt(o.average),o.average===1?'Person':'Personen')}
      ${stat('Höchste Personenzahl',nfmt(o.peak),dateText(o.peakAt))}
      ${stat('Über Kapazität',nfmt(o.overMinutes)+' Min.','Mehr Personen als Plätze',o.overMinutes>0)}
     </div>
     <div class="op-occupancy-plot">
      ${row('<h3>Auslastung nach Uhrzeit</h3>','<small>Berliner Zeit</small>')}
      <div class="op-load-grid"><div class="op-load-axis"><span>${nfmt(scale)} %</span><span>0 %</span></div>
       <div class="op-load-chart" role="group" aria-label="Gemessene Auslastung pro Stunde">
        ${bars}${scale>100?`<i style="bottom:${10000/scale}%"></i>`:''}</div>
       <div class="op-axis">${[0,4,8,12,16,20,24].map(h=>'<span>'+pad(h)+'</span>').join('')}</div>
      </div>
      ${row(`<b role="status" id="op-load-time">${selected<0?'':loadHour(max,selected)}</b>`,'<small><i class="op-load-gap"></i> Ohne Messung</small>')}
     </div>
    </div>
    <small>Der anonyme Personenzähler erfasst die gleichzeitige Belegung. Nur gemessene Zeiten zählen. ${nfmt(o.peopleMinutes)} Personenminuten geteilt durch ${nfmt(o.slotMinutes)} verfügbare Platzminuten ergeben ${nfmt(o.rate)} %. Werte über 100 % zeigen Überbelegung.</small>
   </article>`
 }
 function metrics(){
   const k=data.kpi;
   const stat=(l,value,caption)=>`<div class="stat"><span>${l}</span><strong>${value}</strong><small>${caption}</small></div>`;
   const top=Math.max(0,...k.hours),peaks=k.hours.map((n,i)=>n===top?pad(i)+' Uhr':'').filter(Boolean);
   const bars=k.hours.map((count,i)=>`<button type="button" class="op-bar ${top&&count===top?'peak':''}" data-ops="hour" data-id="${i}" title="${pad(i)} Uhr · ${visits(count)}" aria-label="${pad(i)} Uhr, ${visits(count)}"><span style="height:${top&&count?100*count/top:0}%"></span></button>`).join('');
   const shifts=[0,6,12,18].map(h=>{
     const total=k.hours.slice(h,h+6).reduce((a,b)=>a+b,0);
     return `<div><small>${pad(h)}–${h+6} Uhr</small><strong>${nfmt(total)}</strong></div>`
   }).join('');
   const placeRate=k.fillRate==null?'–':E(k.fillRate)+' %';
   const card=(title,value,note)=>`<div class="op-statline"><div><b>${title}</b><small>${note}</small></div><strong>${value}</strong></div>`;
   return `<article class="card op-card">${row(monthPicker(),button('export','Kennzahlen als JSON'))}</article>
   <div class="grid four">
    ${stat('Zutritte',nfmt(k.entries),'Bestätigte Besuche')}
    ${stat('Besucher',nfmt(k.visitors),'Verschiedene Mitglieder')}
    ${stat('Abgelehnt',nfmt(k.denied),'Zutrittsversuche')}
    ${stat('Kursbelegung',placeRate,nfmt(k.booked)+' von '+nfmt(k.places)+' Plätzen')}
   </div>
   ${occupancy(k.occupancy)}
   <div class="op-panels"><article class="card op-card">
    ${row('<h2>Zutritte nach Uhrzeit</h2>',tag('Berliner Zeit'))}
    <div class="op-chart" role="group" aria-label="Zutritte pro Stunde">${bars}</div><div class="op-axis">${[0,4,8,12,16,20,24].map(h=>'<span>'+pad(h)+'</span>').join('')}</div>
    <div class="op-hours">${shifts}</div>
    <div class="notice" role="status" id="op-hour">${top?'Spitzenwert · '+visits(top)+' im Monatsverlauf um '+peaks.slice(0,3).join(', ')+(peaks.length>3?' und zu weiteren Zeiten.':'.'):'Für diesen Monat sind noch keine Zutritte dokumentiert.'}</div>
    <small class="muted">Gezählt werden Zutritte mit Türbestätigung und als genutzt geklärte Vorgänge.</small>
    </article>
    <article class="card op-card"><h2>Im gewählten Monat</h2>
      <div>${card('Kurse',nfmt(k.classes),'Kursbelegung nach Buchungen')}
       ${card('Zutritte in Klärung',nfmt(k.pending),'Noch offene Entscheidungen')}
       ${card('Prüfung & Wartung',nfmt(k.completed),'Abgeschlossene Termine')}
       ${card('Noch fällig',nfmt(k.due),'Verbindliche Termine')}
       ${data.can.mail?card('Posteingang',nfmt(k.mails),'Empfangene Nachrichten'):''}</div>
      <h3>Aktueller Stand · ${day(data.today)}</h3>
      <div>${card('Gesperrte Geräte',nfmt(k.blocked),'Alle Geräte des Standorts')}
       ${card('Überfällig',nfmt(k.overdue),'Prüfungen und Wartungen')}
       ${data.can.mail?card('Offene Nachrichten',nfmt(k.openMail),'Neu und in Arbeit'):''}</div>
    </article></div>`
 }

 // Die Kennung bleibt bei unveränderter Eingabe stabil, auch nach Antwortverlust.
 function edit(title,fields,submit,op,transform=d=>d){
   const modal=dialog(title,`<form id="op-edit" class="stack"><div class="fields">${fields}</div>
    <div class="row between"><button data-close type="button">Abbrechen</button><button type="submit" class="primary">${submit}</button></div></form>`);
   const formNode=modal.querySelector('#op-edit');
   let pending=false,rid='',last='';
   formNode.onsubmit=async event=>{
     event.preventDefault();
     if(!active()||pending)return;
     pending=true;
     const controls=Array.from(formNode.elements).filter(c=>!c.disabled);
     try{
       const input=form(formNode);
       controls.forEach(c=>c.disabled=true);
       const payload=await transform(input,formNode);
       if(!payload||!active()||!formNode.isConnected)return;
       const signature=JSON.stringify(payload);
       if(last!==signature){last=signature;rid=key()}
       const res=await call('ops.'+op,{...payload,request_id:rid});
       if(!active())return;
       if(formNode.isConnected)close();
       if(op==='deletionDecision'||op==='serviceLink'||op==='postReply'||op==='mail'||op==='triage'||op==='close'||op==='draft'){
         view.filter='all';view.mailID=res.id;
         if(op==='mail')view.offset=0
       }
       if(op==='signal'||op==='release'||op==='repair')view.device=payload.code;
       if(op==='plan'&&view.tab==='calendar'){
         view.month=payload.due.slice(0,7);view.range='day';view.selected=payload.due
       }
       if((op==='complete'||op==='stopPlan')&&view.tab==='calendar'){
         view.month='';view.range='today';view.selected=''
       }
       const text={deletionDecision:'Entscheidung im Mitgliedskonto veröffentlicht.',removePhoto:'Foto entfernt. Nachricht und Gespräch bleiben erhalten.',serviceLink:payload.action==='detach'?'Verbindung gelöst. Technischer Stand unverändert.':payload.action==='attach'?'Sperre verknüpft.':'Störung erfasst und Gerät gesperrt.',postReply:'Antwort im Mitgliedskonto freigegeben.',mail:'E-Mail erfasst.',triage:'Aufgabe #'+res.task_id+' angelegt.',close:'Anliegen abgeschlossen.',
        draft:res.reviewed?'Interne Prüfung vermerkt. Kein Versand.':'Entwurf gespeichert. Kein Versand.',
        signal:'Gerätezustand gespeichert.',release:'Gerät freigegeben.',plan:'Termin angelegt.',
        repair:res.state==='accepted'?'Abnahme dokumentiert und Gerät freigegeben.':'Auftrag aktualisiert. Gerät bleibt gesperrt.',
        asset:'Geräteakte gespeichert.',assign:'Zuständigkeit und Vorlauf gespeichert.',
        stopPlan:'Stornierung dokumentiert.',complete:res.next?'Nächster Termin am '+day(res.next)+'.':'Termin abgeschlossen.'};
       await refresh();
       if(token()===session&&loc===site())toast(res.duplicate?'Bereits erfasst. Kein weiterer Eintrag.':
         op==='complete'&&payload.result==='failed'?'Mangel dokumentiert. Prüfaufgabe offen.':text[op])
     }catch(e){caught(e)}
     finally{pending=false;controls.forEach(c=>c.disabled=false)}
   };
   return formNode
 }
 function addMail(file){
   if(file){
     edit('E-Mail importieren',`<label class="full">EML-Datei in UTF-8<input type="file" accept=".eml,message/rfc822" name="source" required></label>
       <p class="notice full">Bis 40 kB. Nur eine Nachricht mit Textteil wird übernommen. Anhänge und HTML werden nicht geöffnet.</p>`,'Importieren','mail',async(d,f)=>{
       const source=f.elements.source,selected=d.source;
       if(!selected.size||selected.size>40000){browserIssue('FILE_SIZE','Bitte eine EML-Datei mit maximal 40 kB auswählen.',source);return}
       try{return {eml:new TextDecoder('utf-8',{fatal:true}).decode(await selected.arrayBuffer())}}
       catch{browserIssue('FILE_ENCODING','Die E-Mail ist nicht als UTF-8 lesbar.',source)}
     });
   }else{
    edit('Eine E-Mail erfassen',
     input('Absender','sender','','maxlength="254" required','email')+input('Message-ID (optional)','message_id','','maxlength="240"')+
     `<label class="full">Betreff<input name="subject" maxlength="180" required></label>
     <label class="full">Nachricht<textarea name="body" maxlength="6000" rows="6" required></textarea></label>
     <small class="full muted">Ohne Message-ID zählen identische Inhalte vom selben Absender als Duplikat.</small>`,
     'Im Posteingang ablegen','mail')
   }
 }
 function triage(m){
   const matches=new Set(m.matches.map(x=>+x.id));
   const opt=studio.members.slice().sort((a,b)=>Number(matches.has(b.id))-Number(matches.has(a.id))||a.name.localeCompare(b.name,'de')).map(p=>
    `<option value="${p.id}">${matches.has(p.id)?'Adresse passt · ':''}${E(p.name)} · M-${p.id}</option>`).join('');
   const f=edit('Nachricht prüfen und zuordnen',`<div class="notice full"><b>${E(m.subject)}</b><p>${E(m.sender)}</p></div>
     <label>Kategorie prüfen<select name="category">${options(categories,m.category)}</select></label>
     ${dateField('Aufgabe fällig am','due',data.today)}
     <label class="full" id="op-device-link">Gerät zuordnen (optional)<select name="code"><option value="">Keine Zuordnung</option>
       ${data.devices.map(x=>`<option value="${E(x.code)}">${E(x.name)} · ${E(x.code)}</option>`).join('')}</select>
       <small>Nach der Zuordnung am Gerät prüfen und den Zustand gesondert melden.</small></label>
     <label class="full">Mitglied<select name="member_id"><option value="">Keine Zuordnung</option>${opt}</select></label>
     <label class="check full" id="op-identity" style="display:none"><input name="confirm" type="checkbox">Identität und Zuordnung zum gewählten Mitglied wurden geprüft.</label>
     ${note('Interne Notiz (optional)',false)}
     <small class="muted full">Der Vorschlag beruht auf Stichwörtern. Absender und Nachricht bleiben im Posteingang. Die Aufgabenliste enthält die Kategorie und gegebenenfalls das ausgewählte Mitglied.</small>`,
    'Aufgabe anlegen','triage',d=>{
      if(d.member_id&&!d.confirm){browserIssue('FORM_REQUIRED','Bitte die Zuordnung bestätigen.',f.elements.confirm);return}
      return {id:m.id,category:d.category,due:d.due,code:d.category==='device'?d.code:'',member_id:d.member_id?Number(d.member_id):null,confirmed:!!d.confirm,note:d.note}
    });
   f.elements.category.onchange=()=>{
     f.querySelector('#op-device-link').style.display=f.elements.category.value==='device'?'grid':'none'
   };
   f.elements.category.onchange();
   f.elements.member_id.onchange=()=>{
     const on=!!f.elements.member_id.value;
     f.elements.confirm.checked=false;f.elements.confirm.required=on;
     f.querySelector('#op-identity').style.display=on?'flex':'none'
   }
   if(m.appMember){
     const sel=f.elements.member_id;
     for(const option of Array.from(sel.options))if(option.value!==String(m.appMember))option.remove();
     sel.value=String(m.appMember);sel.onchange()
   }
 }
 function signal(x){
   const fields=x?`<div class="notice full"><b>${E(x.name)}</b> · ${E(x.code)}</div>`:
    input('Gerätekennung','code','','required maxlength="48" pattern="[a-zA-Z0-9_\\-]+" placeholder="z. B. CARDIO-01"')+input('Bezeichnung','name','','required maxlength="80"');
   edit(x?'Gerätezustand melden':'Gerät erfassen',fields+
    `<label class="full">Meldung<select name="status">${options(deviceStatus,x?.reported||'ok')}</select></label>
     ${note('Hinweis zum Zustand (optional)',false)}
     <small class="full muted">Störungen erzeugen eine Sperre und eine Prüfaufgabe. Eine positive Meldung erfordert anschließend eine eigene Freigabe.</small>`,
    'Speichern','signal',d=>{
     if(!x&&device(d.code)){browserIssue('FORM_FORMAT','Diese Kennung gibt es bereits. Das vorhandene Gerät auswählen.',document.querySelector('#op-edit [name=code]'));return}
     return x?{...d,code:x.code}:d
    })
 }
 function release(x){
   const still=x.reported!=='ok';
   edit('Freigabe prüfen',`<div class="notice warn full"><b>${E(x.name)} · ${E(x.code)}</b><p>Letzte Meldung „${E(deviceStatus[x.reported])}“ vom ${dateText(x.updated)}.</p></div>
    ${note('Prüfergebnis und durchgeführte Maßnahmen')}
    <label class="check full"><input name="inspected" type="checkbox" required>${still?'Trotz offener Störungsmeldung wurde der Zustand vor Ort überprüft und korrigiert.':'Die Prüfung ist abgeschlossen und das Gerät kann freigegeben werden.'}</label>
    <small class="muted full">Die Freigabe beendet die Sperre und schließt die Prüfaufgabe. Geplante Wartungstermine bleiben bestehen.</small>`,
    'Gerät freigeben','release',d=>({code:x.code,revision:x.revision,note:d.note,inspected:!!d.inspected}))
 }
 function assetFacts(items){
   return `<dl class="asset-facts">${items.map(([label,value])=>`<div><dt>${E(label)}</dt><dd>${E(value||'—')}</dd></div>`).join('')}</dl>`
 }
 function repairButton(x,step,style='primary sm'){
   return button('repair',repairSteps[step],style,attr('id',x.code)+attr('step',step))
 }
 function repairPanel(x){
   const r=x.repair,reported=r.state==='reported',redo=r.state==='rework';
   const phase=reported?'Abnahme':redo?'Nacharbeit':'Rückmeldung';
   const item=(text,past)=>`<li class="${past?'past':'next'}">${text}</li>`;
   return `<section class="rep-box ${redo?'redo':''}" aria-label="Reparaturauftrag">
    ${row('<h3>Reparatur #'+r.id+'</h3>',tag((r.due<data.today?'Überfällig seit ':'Frist ')+day(r.due),r.due<data.today?'bad':'neutral'))}
    <ol class="rep-road" aria-label="Fortschritt">${item('Auftrag',true)}${item(redo?'Nacharbeit':'Rückmeldung',reported)}
     <li class="${reported?'next':''}">Abnahme</li></ol>
    ${assetFacts([['Dienstleister',r.contractor],['Seriennummer',r.serial],[redo?'Letzter Nachweis':'Nachweis',r.proof]])}
    <div><small>Auftrag vom ${day(r.assignedAt)}</small><p class="pre">${E(r.scope)}</p></div>
    ${r.state==='assigned'?'':`<div><small>${reported?'Rückmeldung':'Grund der Nacharbeit'}</small><p class="pre">${E(r.note)}</p></div>`}
    <small>Version ${r.revision} · ${dateText(r.at)} · ${E(r.actor)}</small>
    <div class="op-buttons" aria-label="${phase}">
      ${reported?repairButton(x,'accept')+repairButton(x,'rework','sm'):repairButton(x,'report')}
      ${repairButton(x,'cancel','link')}
    </div>
   </section>`
 }
 function repairForm(x,step){
   const r=x.repair,p=x.profile||{},first=step==='assign';
   const fields={
     assign:()=>input('Dienstleister oder Team','contractor',p.contractor,'required maxlength="100"')+
       dateField('Reparaturfrist','due',data.today)+note('Arbeiten und Prüfauftrag')+
       '<small class="full">Der Auftrag bleibt im Studio. Eine externe Firma wird nicht automatisch benachrichtigt.</small>',
     report:()=>`<label class="full">Nachweis oder Belegnummer<input name="proof" maxlength="100" required placeholder="z. B. NS-2026-1042"></label>`+
       note('Durchgeführte Arbeiten')+
       '<small class="full">Je Dienstleister eine eindeutige Referenz verwenden. Nacharbeit erhält eine neue Referenz. Die Sperre gilt bis zur Abnahme.</small>',
     rework:()=>note('Erneut zu prüfende Punkte')+'<small class="full">Die Abnahme wird zurückgestellt. Den Dienstleister separat benachrichtigen.</small>',
     accept:()=>`<div class="notice full"><b>${E(r.contractor)} · ${E(r.proof)}</b><p class="pre">${E(r.note)}</p></div>`+
       note('Ergebnis der Abnahme')+`<label class="check full"><input name="inspected" type="checkbox" required>
       ${x.reported!=='ok'?'Ich habe die gemeldete Störung vor Ort geprüft und korrigiert.':'Ich habe die Arbeiten vor Ort geprüft.'} Ich bestätige die Freigabe und schließe die Prüfaufgabe.</label>`,
     cancel:()=>note('Grund für die Stornierung')+
       '<label class="check full"><input name="confirmed" type="checkbox" required>Auftrag beenden. Die Sperre und die Prüfaufgabe bleiben bestehen.</label>'
   };
   const submit={assign:'Auftrag speichern',report:'Rückmeldung speichern',accept:'Abnehmen und freigeben',rework:'Nacharbeit vermerken',cancel:'Auftrag stornieren'};
   const formNode=edit(repairSteps[step],`<div class="notice warn full"><b>${E(x.name)} · ${E(x.code)}${r?' · Auftrag #'+r.id:''}</b>
     <p>Letzte Meldung „${E(deviceStatus[x.reported])}“ vom ${dateText(x.updated)}.</p></div>`+fields[step](),
     submit[step],'repair',d=>({
       ...d,step,code:x.code,deviceRevision:x.revision,
       ...(first?{task_id:x.task_id,assetRevision:p.revision||0}:{id:r.id,revision:r.revision}),
       ...(step==='accept'?{inspected:!!d.inspected}:step==='cancel'?{confirmed:!!d.confirmed}:{})
     }));
   if(first)formNode.elements.due.min=data.today;
 }
 function assetPanel(x){
   const p=x.profile;
   return `<section class="asset-panel">
    ${row('<h3>Geräteakte</h3>',button('asset',p?'Bearbeiten':'Akte anlegen','sm',attr('id',x.code)))}
    ${p?assetFacts([['Seriennummer',p.serial],['Verantwortlich',p.responsible],['Dienstleister',p.contractor]]):
      '<small>Hinterlege Seriennummer und zuständiges Team für künftige Berichte.</small>'}
    ${row(p?`<small>Version ${p.revision} · ${day(p.at)}</small>`:'<span></span>',button('dossier','Berichte & Verlauf '+I('chev'),'link',attr('id',x.code)))}
   </section>`
 }
 function assetForm(x){
   const p=x.profile||{};
   const f=edit('Geräteakte bearbeiten',
     `<div class="notice full"><b>${E(x.name)}</b> · ${E(x.code)}${p.revision?' · Version '+p.revision:''}</div>`+
     input('Seriennummer','serial',p.serial,'required maxlength="80"')+
     input('Verantwortlich','responsible',p.responsible,'required maxlength="80"')+
     `<label class="full">Dienstleister (optional)<input name="contractor" maxlength="100" value="${E(p.contractor)}"></label>
      <label class="full">Hinweise (optional)<textarea name="note" maxlength="600">${E(p.note)}</textarea></label>
      <label class="full" id="asset-change" style="display:none">Grund für den Seriennummernwechsel<input name="reason" maxlength="200"></label>
      <small class="full muted">Bestehende Berichte behalten ihre Seriennummer. Prüfe bei einem Tausch die offenen Termine und Sperren am Platz. Sie gelten weiter.</small>`,
      'Akte speichern','asset',d=>({...d,code:x.code,revision:p.revision||0}));
   f.elements.serial.oninput=()=>{
     const changed=!!p.serial&&f.elements.serial.value.trim()!==p.serial;
     f.elements.reason.required=changed;
     if(!changed)f.elements.reason.value='';
     f.querySelector('#asset-change').style.display=changed?'grid':'none'
   }
 }
 function reportFacts(r){
   const review=tag(outcomes[r.result]||'Vermerk ohne Einstufung',r.result==='failed'?'bad':r.result==='advisory'?'warn':r.result==='passed'?'good':'neutral');
   return `<div class="asset-report">${review}
     ${data.can.edit?assetFacts([['Ausgeführt durch',r.performedBy],['Kosten',assetCost(r.costCent)],['Seriennummer',r.serial],['Dienstleister',r.contractor],['Verantwortlich',r.responsible],['Akte',r.assetRevision?'Version '+r.assetRevision:'']]):''}
     <p class="pre op-body">${E(r.note)}</p>${r.task_id?`<small>Prüfaufgabe #${r.task_id} im Anschluss an die Meldung.</small>`:''}</div>`
 }
 function historyEntry(r){
   let title,body;
   if(r.entry==='asset'){
     title='Akte · Version '+r.revision;
     body=assetFacts([['Seriennummer',r.serial],['Verantwortlich',r.responsible],['Dienstleister',r.contractor]])+
       (r.previousSerial?`<p>Vorher ${E(r.previousSerial)} · ${E(r.reason)}</p>`:'')+
       (r.note?`<p class="pre op-body">${E(r.note)}</p>`:'')
   }else if(r.entry==='repair'){
     title='Reparatur #'+r.repairId+' · '+repairEvents[r.step]+' · Version '+r.revision;
     body=assetFacts([['Dienstleister',r.contractor],['Seriennummer',r.serial],['Frist',day(r.due)],['Nachweis',r.proof]])+
       `<p class="pre op-body">${E(r.note)}</p><small>Prüfaufgabe #${r.task_id} · Gerätestand ${r.deviceRevision}</small>`
   }else if(r.entry==='assign'){
     title='Zuständigkeit · '+r.title;
     body=`<p>${E(r.oldResponsible||'Offen')} (${r.oldLeadDays} Tage) → ${E(r.responsible)} (${r.leadDays} Tage)</p>`
   }else{
     title=(r.entry==='stop'?'Stornierung':kinds[r.kind]+' #'+r.id)+' · '+r.title;
     body=`<p>Fällig am ${day(r.due)}</p>`+(r.entry==='stop'?`<p class="pre op-body">${E(r.note)}</p>`:reportFacts(r))
   }
   return `<section class="asset-entry"><small>${dateText(r.at||r.date)} · ${E(r.actor)}</small><h3>${E(title)}</h3>${body}</section>`
 }
 async function dossier(x){
   const modal=dialog('Berichte & Verlauf',`<div class="stack" id="asset-history"><div><h3>${E(x.name)}</h3><span class="muted">${E(loc)} · ${E(x.code)}</span></div>
     <div id="asset-entries"></div><button id="asset-more" type="button" class="sm">Verlauf laden</button></div>`);
   const history=modal.querySelector('#asset-entries'),more=modal.querySelector('#asset-more');
   let before=null;
   async function loadPage(){
     if(!history.isConnected||!active()||more.disabled)return;
     more.disabled=true;more.textContent='Verlauf wird geladen …';
     try{
       const items=await call('ops.dossier',{code:x.code,...(before?{before}:{})});
       if(!history.isConnected||!active()||!modal.open||items.site!==loc||items.code!==x.code)return;
       history.insertAdjacentHTML('beforeend',items.records.map(historyEntry).join('')||(!before?blank('Keine Einträge vorhanden'):''));
       before=items.before;
       if(!before)more.remove()
     }catch(e){if(history.isConnected&&active())caught(e)}
     finally{more.disabled=false;more.textContent='Ältere Einträge laden'}
   }
   more.onclick=loadPage;
   await loadPage()
 }
 function assignmentFields(p,required=true){
   return input('Verantwortlich'+(required?'':' (optional)'),'responsible',p.responsible,(required?'required ':'')+'maxlength="80"')+
     input('Vorlauf in Tagen','leadDays',p.leadDays||0,'min="0" max="365" step="1" required','number')
 }
 function plan(code=''){
   const due=view.tab!=='calendar'||view.range==='today'||!view.selected&&data.today.startsWith(data.month)?data.today:view.selected||data.month+'-01';
   const opt=data.devices.map(x=>`<option value="${E(x.code)}"${code===x.code?' selected':''}>${E(x.name)} · ${E(x.code)}</option>`).join('');
   const f=edit('Prüfung oder Wartung planen',`<label class="full">Bezeichnung<input name="title" maxlength="120" required placeholder="z. B. Sichtprüfung der Laufbänder"></label>
     <label>Art<select name="kind">${options({inspection:'Prüfung',maintenance:'Wartung'})}</select></label>
     <label>Geltungsbereich<select name="code"><option value="">Gesamtes Studio</option>${opt}</select></label>
     ${dateField('Erste Fälligkeit','due',due)}
     ${input('Alle wie viele Monate?','months','0','min="0" max="120" step="1" required','number')}
     ${assignmentFields(device(code)?.profile||{},false)}
     <small class="muted full">0 Monate für einmalige Termine. Der Vorlauf bestimmt, wie früh die Fälligkeit im Kalender hervorgehoben wird. Wähle die Frist nach den Vorgaben für das Gerät.</small>`,
    'Termin anlegen','plan',d=>({...d,months:Number(d.months),leadDays:Number(d.leadDays)}));
   f.elements.code.onchange=()=>{
     f.elements.responsible.value=device(f.elements.code.value)?.profile?.responsible||''
   }
 }
 function detail(p,forecast=''){
   const profile=device(p.code)?.profile;
   const info=`<div class="full op-body"><h3>${E(p.title)}</h3><span>${E(deviceLabel(p.code))} · ${E(kinds[p.kind])} · ${cycle(p)}</span>
    <b>Fällig am ${day(p.due)}</b>${p.latest?'<small>Zuletzt abgeschlossen am '+day(p.latest)+'</small>':''}
    ${data.can.edit?`<small>${E(p.responsible||'Zuständigkeit offen')} · Vorlauf ${p.leadDays||0} Tage</small>`:''}
    ${profile?`<small>Seriennummer ${E(profile.serial)} · Version ${profile.revision}</small>`:''}</div>`;
   const stopLabel=p.months?'Serie beenden':'Termin stornieren';
   const stop=data.can.edit&&!forecast?`<div class="full op-buttons"><button type="button" class="sm" id="op-assign">Zuständigkeit & Vorlauf</button>
     <button type="button" class="sm" id="op-stop">${stopLabel}</button></div>`:'';
   let modal;
   if(forecast||!data.can.edit||p.latest>=data.today){
    modal=dialog('Termin im Studio',`<div class="stack">${info}${forecast?`<p class="notice">Der ${day(forecast)} ist ein voraussichtlicher Folgetermin. Erst der Abschluss des aktuellen Termins bestimmt die nächste Fälligkeit.</p>`:p.latest>=data.today?'<p>Dieser Plan wurde heute bereits bearbeitet.</p>':'<p>Abschluss durch Leitung oder Technik.</p>'}${stop}</div>`);
   }else modal=edit('Termin dokumentieren',info+
    `<label>Ergebnis<select name="result" required><option value="">Bitte auswählen</option>${options(outcomes,'')}</select></label>
    <label>Kosten in € (optional)<input name="cost" inputmode="decimal" maxlength="8" placeholder="z. B. 125,50"></label>
    <label class="full">Ausgeführt durch<input name="performedBy" maxlength="100" required placeholder="Name oder Betrieb"></label>
    <div class="notice warn full" hidden id="asset-warning">${p.code?'Ein Mangel sperrt das Gerät und öffnet einen Prüfauftrag.':'Ein Mangel öffnet einen Prüfauftrag für das Studio.'}</div>`+
    note('Durchgeführte Arbeiten und Ergebnis')+
    `<label class="check full"><input name="confirm" type="checkbox" required>Am ${day(data.today)} durchgeführt. Abschluss jetzt dokumentieren.</label>
    <small class="muted full">${p.due>data.today?'Der geplante Termin wird vorzeitig abgeschlossen. ':''}Eine bestehende Gerätesperre muss separat geprüft werden.</small>${stop}`,
    'Abschluss speichern','complete',(d,f)=>{
     let costCent=null;
     if(d.cost.trim()){
       const parts=/^([0-9]{1,5})(?:[,.]([0-9]{1,2}))?$/.exec(d.cost.trim());
       if(!parts){browserIssue('FORM_FORMAT','Kosten bis 99.999,99 € ohne Tausendertrennzeichen eingeben.',f.elements.cost);return}
       costCent=Number(parts[1])*100+Number((parts[2]||'').padEnd(2,'0'))
     }
     return {id:p.id,revision:p.revision,note:d.note,result:d.result,performedBy:d.performedBy,costCent,assetRevision:profile?.revision||0}
    });
   const result=modal.querySelector('[name=result]');
   if(result)result.onchange=()=>{modal.querySelector('#asset-warning').hidden=result.value!=='failed'};
   if(stop)modal.querySelector('#op-assign').onclick=()=>edit('Zuständigkeit & Vorlauf',info+assignmentFields(p)+
     '<small class="muted full">Die Änderung gilt für den offenen Termin und die weitere Serie. Der Rhythmus bleibt unverändert.</small>',
     'Änderung speichern','assign',d=>({id:p.id,revision:p.revision,responsible:d.responsible,leadDays:Number(d.leadDays)}));
   if(stop)modal.querySelector('#op-stop').onclick=()=>edit(stopLabel,info+
     `<p class="notice warn full">Der offene Termin${p.months?' und alle weiteren Folgetermine entfallen':' entfällt'}. Der Vorgang wird mit Begründung dokumentiert und zählt nicht als durchgeführte Arbeit.</p>`+
     note('Grund der Stornierung'),stopLabel,'stopPlan',d=>({id:p.id,revision:p.revision,note:d.note}));
 }
 async function openRecord(kind,id){
   if(!active())return;
   if(kind==='task')return modules.aufgaben321.open(Number(id));
   await go('courses');
   if(token()!==session||loc!==site())return;
   const marker=document.querySelector('#view [data-'+kind+'="'+Number(id)+'"]');
   const target=kind==='course'?marker?.closest('.card'):marker;
   if(!target){toast('Eintrag nicht mehr verfügbar.');return}
   target.classList.add('op-selected');
   target.tabIndex=-1;
   target.focus({preventScroll:true});
   target.scrollIntoView({block:'center'});
 }
 function agendaItem(b){
   const {kind,id,date}=b.dataset;
   if(kind==='course'||kind==='task')return openRecord(kind,id);
   if(kind==='repair'){
     const x=data.devices.find(x=>x.repair?.id===Number(id));
     if(!x)return load();
     view.device=x.code;return switchTab('devices');
   }
   if(kind==='done'||kind==='stopped'){
     const stopped=kind==='stopped';
     const item=(stopped?data.stopped:data.history).find(r=>r.id===Number(id));
     if(!item)return;
     return dialog(stopped?'Stornierung':'Dokumentierter Abschluss',`<div class="stack"><h3>${E(item.title)}</h3>
      <p>${E(kinds[item.kind])} · ${E(deviceLabel(item.code))} · fällig ${day(item.due)}</p>
      ${stopped?`<p class="pre op-body">${E(item.note)}</p>`:reportFacts(item)}
      <p>${stopped?'Storniert':'Erledigt'} am ${day(item.date)} durch ${E(item.actor)}</p>${item.next?'<p>Nächste Fälligkeit bei Abschluss · '+day(item.next)+'</p>':''}</div>`)
   }
   const p=choosePlan(id);if(p)detail(p,kind==='forecast'?date:'')
 }
 function switchMonth(m,range='month'){
   view.month=m;view.range=range;view.selected='';return load()
 }
 function switchTab(name){
   view.tab=name;
   return load()
 }
 function select(b){
   const {ops,id}=b.dataset;
   switch(ops){
    case 'tab':return switchTab(b.dataset.tab);
    case 'retry':return load();
    case 'previous':return switchMonth(shift(data.month,-1));
    case 'next':return switchMonth(shift(data.month,1));
    case 'thisMonth':return switchMonth('');
    case 'nextMonth':return switchMonth(shift(data.today.slice(0,7),1));
    case 'day':view.selected=id;view.range='day';draw();
     if(innerWidth<740)mount.querySelector('.op-timeline').scrollIntoView({block:'nearest'});return;
    case 'range':return switchMonth(id==='month'?data.month:'',id);
    case 'overdue':case 'planned':case 'done':view.range=ops;view.selected='';return draw();
    case 'attention':view.range=ops;view.selected='';draw();mount.querySelector('.op-timeline')?.scrollIntoView({block:'nearest'});return;
    case 'appointment':return agendaItem(b);
    case 'deviceTab':if(id)view.device=id;return switchTab('devices');
    case 'mailTab':return switchTab('mail');
    case 'tasks':return openRecord('task',id);
    case 'message':view.mailID=Number(id);draw();break;
    case 'device':view.device=id;draw();break;
    case 'newDevice':return signal();
    case 'signal':return signal(device(id));
    case 'asset':return assetForm(device(id));
    case 'repair':return repairForm(device(id),b.dataset.step);
    case 'dossier':return dossier(device(id));
    case 'release':return release(device(id));
    case 'plan':return plan(id);
    case 'planDetail':return detail(choosePlan(id));
    case 'mailFilter':view.filter=id;view.mailID=0;view.offset=0;return load();
    case 'olderPage':case 'newerPage':view.offset=data.offset+(ops==='olderPage'?-1:1)*data.limit;view.mailID=0;return load();
    case 'newMail':case 'importMail':return addMail(ops==='importMail');
    case 'photo':return showPhoto(b,Number(id));
    case 'removePhoto':{
      const m=currentMail();
      if(!m?.photo||m.id!==Number(id))return;
      return edit('Foto endgültig entfernen?',`<p class="full">Das Foto zu Nachricht #${m.id} „${E(m.subject)}“ wird aus der laufenden Verwaltung und dem Mitgliedskonto entfernt. Nachricht und Antworten bleiben erhalten. Frühere Sicherungen enthalten das Bild möglicherweise weiterhin.</p>
         <label class="check full"><input name="confirm" required type="checkbox">Foto zum Hinweis entfernen</label>`,
         'Foto löschen','removePhoto',v=>({id:m.id,confirmed:!!v.confirm}))
    }
    case 'decision':return decide(currentMail(),id);
    case 'triage':return triage(currentMail());
    case 'serviceLink':return serviceEditor(currentMail());
    case 'unlinkService':return serviceEditor(currentMail(),true);
    case 'draft':return draftEditor(currentMail());
    case 'postReply':{
     const m=currentMail(),d=m.draft;
     const person=studio.members.find(x=>x.id===m.appMember);
     if(!person||!d?.reviewed||m.needsReview||m.published)return;
     return edit('Im Mitgliedskonto freigeben',`<p class="full">Für <strong>${E(person.name)} · M-${person.id}</strong> · Version ${d.revision}</p>
       <p class="full pre reply-text">${E(d.body)}</p>
       <label class="check full"><input name="confirm" required type="checkbox">Diese Antwort soll dauerhaft im Mitgliedskonto erscheinen. Es wird keine E-Mail verschickt.</label>`,
       'Jetzt freigeben','postReply',v=>({id:m.id,task_id:m.task_id,revision:d.revision,confirmed:!!v.confirm}))
    }
    case 'reviewDraft':return reviewDraft(currentMail());
    case 'versions':return replyVersions(currentMail());
    case 'closeMail':{
     const m=currentMail(),followups=m.history?.length||0;
     const hint=(m.requestType==='deletion'?'Der Abschluss betrifft nur das Gespräch. Bereichsentscheidungen bleiben unabhängig davon offen. ':'')+(m.appMember?'Danach kann das Mitglied in diesem Verlauf nicht mehr antworten. ':'')+
       (m.service?.current?'Die Gerätesperre und der technische Auftrag bleiben bestehen. ':'');
     return edit('Anliegen abschließen',`<p class="full notice">Die Nachricht und die zugehörige Aufgabe werden abgeschlossen. ${hint}Es erfolgt kein E-Mail-Versand.</p>${note('Interner Abschlussvermerk')}`,
       'Abschließen','close',d=>({id:m.id,note:d.note,closeVersion:m.closeVersion,...serviceVersion(m),...(followups?{followups}:{})}))
    }
    case 'loadHour':
     mount.querySelector('#op-load-time').textContent=loadHour(data.kpi.occupancy.hours[id],id);
     mount.querySelectorAll('.op-load').forEach(el=>el.setAttribute('aria-pressed',String(el===b)));return;
    case 'hour':mount.querySelector('#op-hour').textContent=pad(id)+' Uhr bis '+pad(+id+1)+' Uhr · '+visits(data.kpi.hours[id])+' im Monat';return;
    case 'export':return download('Studiobetrieb-'+loc+'-'+data.month+'.json',JSON.stringify({format:'studio.operations/1',site:loc,today:data.today,month:data.month,kpi:data.kpi},null,2),'application/json;charset=utf-8');
    default:return
   }
   if(innerWidth<740)mount.querySelector('.op-read')?.scrollIntoView({block:'start'})
 }
 mount.onclick=event=>{
   const b=event.target.closest('button[data-ops]');
   if(!b||b.disabled||!active()||mount.getAttribute('aria-busy')==='true'||document.getElementById('navigation')?.classList.contains('show'))return;
   try{Promise.resolve(select(b)).catch(caught)}catch(e){caught(e)}
 };
 load()
}
window.modules.operations={render,bind,open};
})();
