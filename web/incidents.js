/* Zutrittsfälle im Testbetrieb. Alle fachlichen Entscheidungen prüft der Verwaltungsdienst. */
(()=>{
'use strict';
const {esc:E,day,money,badge,call,refresh,go,form,dialog,close,toast,icon}=window.ui;
const times=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit',timeZoneName:'short'});
const dates=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',year:'numeric',month:'2-digit',day:'2-digit'});
const date=t=>dates.format(new Date(t));
const time=t=>times.format(new Date(t));
const stamp=t=>t?`<time datetime="${E(t)}">${date(t)} · ${time(t)}</time>`:'—';
const sources={video:'Videoauswertung',sensor:'Zählsensor',witness:'Gästehinweis',manual:'Manuelle Meldung'};
const kinds={intruder:'Ungeklärter Zutritt',tailgate:'Mitgegangen',side_entry:'Nebeneingang',refused:'Trotz Ablehnung im Studio'};
const states={
 open:['Neu','warn'],asked:['Antwort offen','neutral'],named:['Gast benannt','good'],
 refused:['Keine Auskunft','warn'],denied:['Bestritten','bad'],expired:['Frist abgelaufen','warn'],
 billed:['Berechnet','good'],closed:['Eingestellt','neutral']
};
const actions={
 report:'Hinweis eingegangen',ask:'Anfrage ins Testpostfach gelegt',named:'Gast benannt',
 refused:'Auskunft verweigert',denied:'Zutritt bestritten',expired:'Frist abgelaufen',bill:'Tageskarte berechnet',close:'Ohne Rechnung eingestellt'
};
const answers={named:'Gast benennen',refused:'Keine Auskunft geben',denied:'Einlass bestreiten'};
const groups={active:'In Bearbeitung',billed:'Mit Rechnung',closed:'Eingestellt',all:'Alle Fälle'};
const bucket=c=>['billed','closed'].includes(c.status)?c.status:'active';
const count=s=>(s.incidents?.cases||[]).filter(c=>bucket(c)==='active').length;
const mark=c=>c.dispute?badge('Widerspruch','warn'):c.status==='billed'&&c.open_amount===0?
 badge('Ausgeglichen','good'):badge(...(states[c.status]||['Prüfen','warn']));
const ref=id=>'ZF-'+String(id).padStart(4,'0');
const number=id=>'RE-'+String(id).padStart(5,'0');
const member=id=>'M-'+String(id).padStart(4,'0');
const admin=s=>s.ctx.role==='admin';
const button=(op,text,css='',submit=false)=>`<button type="${submit?'submit':'button'}" data-case-action="${op}" class="${css}">${text}</button>`;
const step=(i,title)=>`<h3 class="case-step"><span>${i}</span>${title}</h3>`;
let scope='',selected=0,group='all';

function caseList(cases,rows,isAdmin){
 const options=Object.entries(groups).map(([v,label])=>
  `<option value="${v}" ${group===v?'selected':''}>${label} (${v==='all'?cases.length:cases.filter(c=>bucket(c)===v).length})</option>`).join('');
 return `<section class="card case-queue">
  <div class="case-controls row between">
   ${isAdmin?`<select id="case-filter" aria-label="Fälle filtern">${options}</select>`:'<h2>Anfragen</h2>'}
   ${button('reload',icon('refresh')+'<span>Neu laden</span>','ghost sm')}
  </div>
  <div class="case-items">${rows.map(c=>`<button class="case-item" data-case-id="${E(c.id)}" ${selected===c.id?'aria-current="true"':''}>
   <span class="row between"><b>${ref(c.id)}</b>${mark(c)}</span>
   <span class="case-label">${isAdmin?E(c.host_name||kinds[c.kind]||'Hinweis'):'Anfrage zum Einlass'}</span>
   <small>${date(c.at)} · ${time(c.at)}</small>
  </button>`).join('')}</div>
 </section>`;
}
function empty(s,cases){
 const msg=cases.length?'Für diesen Filter sind keine Fälle vorhanden.':
  !admin(s)?'Hier erscheinen Ihre offenen Anfragen zum Einlass.':
  s.simulator?'Lösen Sie in der Spielwelt einen Zutrittsvorfall aus. Laden Sie die Liste nach der Meldung neu.':
  'Hier erscheinen eingegangene Hinweise für den gewählten Standort. Die Spielwelt hat einen eigenen Datenbestand.';
 return `<section class="card case-empty">${icon('incidents')}<h2>${admin(s)?'Keine Zutrittsfälle':'Postfach leer'}</h2><p class="muted">${msg}</p>
  ${cases.length?button('all','Alle Fälle zeigen'):button('reload','Neu laden')}</section>`;
}
function report(c){
 const hint=Number.isFinite(c.confidence)?`<span>Modellwert <b>${c.confidence} %</b></span>`:'';
 return `<div class="case-report">
  <div class="row between"><strong>${E(sources[c.source]||'Hinweis')} · Test</strong>${stamp(c.at)}</div>
  <div class="row small"><span>Leser <b>${E(c.reader)}</b></span>
   <span>Richtung <b>${c.direction==='entry'?'Eingang':'Unklar'}</b></span>
   <span>Personen <b>${E(c.count)}</b></span>${hint}</div>
  ${c.source==='video'?'<p class="small">Simulierte Zählung ohne Bilder oder Gesichtserkennung. Der Modellwert betrifft nur die Beobachtung.</p>':''}
 </div>`;
}
function investigate(c,days){
 const list=c.candidates||[];
 const pending=c.status==='open';
 const explain=`<p class="small muted">Bestätigte Öffnungen am selben Leser im Zeitfenster von ±${E(c.window)} Sekunden. Alle Zeiten gelten für Berlin.</p>`;
 if(c.direction!=='entry'||!list.length)return `${step(1,'Leserabgleich')}${explain}
  <p class="notice warn">${c.direction!=='entry'?'Die Richtung ist unklar.':'Keine verfügbare Öffnung im Zeitfenster.'} Eine Zuordnung und eine Rechnung sind gesperrt.</p>`;
 const options=list.map(e=>{
   const delta=e.seconds===0?'Zeitgleich':Math.abs(e.seconds)+' s '+(e.seconds>0?'danach':'davor');
   const line=`<span><b>${E(e.name)}</b> · ${member(e.member_id)}
    <small>Öffnung #${E(e.event_id)} · ${date(e.at)} · ${time(e.at)}</small></span><strong>${delta}</strong>`;
   return pending?`<label class="case-option"><input type="radio" name="event_id" value="${E(e.event_id)}" required>${line}</label>`:
    `<div class="case-option">${line}</div>`;
 }).join('');
 const compare=`${step(1,'Leserabgleich')}${explain}${list.length>1&&pending?
  '<p class="notice warn">Mehrere Öffnungen passen. Wählen Sie nur bei gesicherter Zuordnung eine Person aus. Andernfalls lassen Sie den Fall offen oder stellen ihn ein.</p>':''}
  <div class="case-options">${options}</div>`;
 return pending?`<form data-case-form="ask" class="stack">${compare}
  <p class="small muted">Eine zeitliche Übereinstimmung ist ein Hinweis. Die ausgewählte Person erhält zunächst eine Anfrage zum Gast.</p>
  <div class="row between end"><label>Wartefrist in Tagen<input name="days" type="number" min="1" max="30" value="${E(days)}" required></label>
   ${button('ask','Auskunft anfragen','primary',true)}</div>
 </form>`:compare;
}
function mail(c,isAdmin){
 const to=isAdmin?`An ${E(c.host_name)} · ${member(c.host_id)}`:'Von der Studioleitung';
 return `<div class="case-mail">
   <div class="row between"><b>${to}</b><small>${stamp(c.asked)}</small></div>
   <p>Haben Sie beim Zutritt am ${stamp(c.at)} am Leser „${E(c.reader)}“ eine weitere Person eingelassen? Bitte nennen Sie uns gegebenenfalls den Namen Ihres Gastes.</p>
   <p class="small muted">Fristende am ${day(c.due)} um 00:00 Uhr (Berlin) · Nur im Testpostfach</p>
  </div>`;
}
function reply(c,isAdmin){
 const options=Object.entries(answers).map(([v,text])=>
   `<label class="case-option"><input name="answer" type="radio" value="${v}" required><span>${text}</span></label>`).join('');
 return `<form data-case-form="reply" class="stack" autocomplete="off">
  <fieldset class="case-reply"><legend>${isAdmin?'Antwort des Mitglieds simulieren':'Ihre Antwort'}</legend>
   <div class="case-options">${options}</div>
  </fieldset>
  <label class="case-guest" hidden>Gast · ausschließlich erfundener Name
   <input type="text" name="name" disabled required minlength="2" maxlength="80" placeholder="z. B. Anna Muster">
  </label>
  <div class="row between"><small class="muted">Die Antwort wird im Fall gespeichert.</small>
   ${button('reply','Antwort senden','primary',true)}</div>
 </form>`;
}
function decision(c){
 const guest=c.status==='named';
 const person=guest?c.guest_name:c.host_name;
 if(!c.amount)return '<p class="notice warn">Der Tarif zum Durchgang fehlt, ist uneindeutig oder wurde geändert. Die Abrechnung bleibt gesperrt.</p>';
 return `<form class="stack" data-case-form="bill">
   ${step(3,'Tageskarte prüfen')}
   ${c.rate?`<p class="small">Zum Durchgang · ${E(c.rate.open_from)} bis ${E(c.rate.open_to)} Uhr (Berlin)<br>
     Tageskarte ${money(c.rate.price)} + einmalige Startgebühr ${money(c.rate.fee)}</p>`:''}
   <div class="case-report row between"><span>${guest?'Gast':'Einlassende Person'} · <b>${E(person)}</b></span><b>${money(c.amount)}</b></div>
   <p class="small muted">${guest?'Prüfen Sie die Namensangabe und die Grundlage der Forderung.':
    'Eine fehlende Auskunft allein belegt keine Zahlungspflicht. Prüfen Sie Sachverhalt und Grundlage der Forderung gesondert.'} Es entsteht ein lokaler Testbeleg.</p>
   <label class="check"><input type="checkbox" name="confirm" value="yes" required>
    <span>Ich habe Zuordnung, Forderung und Betrag geprüft und gebe die Testrechnung an <b>${E(person)}</b> frei.</span>
   </label>
   <div>${button('bill','Tageskarte berechnen','primary',true)}</div>
  </form>`;
}

function invoice(s,c){
 const item=s.finance?.invoices?.find(i=>i.id===c.invoice_id);
 const recipient=c.target==='guest'?c.guest_name:c.host_name;
 const note=c.dispute?'Widerspruch aktiv. Die Mahnung ist gesperrt.':
  c.credited?'Die Forderung wurde gutgeschrieben.':
  c.paid?'Die Forderung ist bezahlt.':
  'Der Beitragslauf erstellt fällige Mahnentwürfe. Das Team gibt sie im Mahnwesen einzeln frei.';
 return `${step(3,'Tageskarte · '+number(c.invoice_id))}
  <div class="case-report">
   <div class="row between"><b>${E(recipient)} · ${money(c.amount)}</b>${item?badge(item.status):''}</div>
   <div class="row between small"><span>Offen <b>${money(c.open_amount)}</b></span>
    ${item?`<span>Fällig am ${day(item.due)}</span>`:''}<span>Mahnstufe ${c.stage}</span></div>
  </div>
  <p class="${c.dispute?'notice warn':'muted small'}">${note}</p>
  <div class="row">${item||s.finance?.page?button('invoice','Beleg öffnen','primary'):''}${button('dunning','Mahnwesen '+icon('chev'))}</div>
  ${item&&c.open_amount?'<p class="small muted">Für Testzahlung, Gutschrift oder Widerspruch öffnen Sie den Beleg.</p>':''}`;
}
function trail(c){
 const items=c.history.map(h=>`<li><b>${E(actions[h.action]||'Aktualisierung')}</b>${stamp(h.at)}</li>`).join('');
 return `<details class="case-trail"><summary>Verlauf (${c.history.length})</summary><ol>${items}</ol></details>`;
}
function detail(s,c){
 const staff=admin(s);
 const active=bucket(c)==='active';
 const waiting=['asked','expired'].includes(c.status);
 const reason=c.status==='denied'?'<p class="notice warn">Das Mitglied bestreitet den Einlass. Die Abrechnung bleibt gesperrt.</p>':
  c.status==='closed'?'<p class="notice">Der Fall wurde ohne Rechnung eingestellt.</p>':
  c.status==='expired'?'<p class="notice warn">Die Frist ist abgelaufen. Bis zur Entscheidung ist eine Antwort weiter möglich.</p>':'';
 let body='';
 if(!staff)body=mail(c,false)+reason+reply(c,false);
 else{
  body=report(c);
  if(c.status==='open')body+=investigate(c,s.incidents.days);
  if(c.event_id){
   const match=c.candidates.find(m=>m.event_id===c.event_id);
   body+=`<div class="case-summary"><strong>Öffnung #${E(c.event_id)} · ${E(c.host_name)}</strong>
    ${match||c.event_at?`<span>${stamp(c.event_at||match.at)}</span>`:''}</div>`;
   if(active&&c.candidates.length>1)body+=`<details class="case-trail"><summary>Alle passenden Öffnungen</summary><div class="stack">${investigate(c,s.incidents.days)}</div></details>`;
   body+=step(2,'Testpostfach');
   if(waiting)body+=mail(c,true);
   else body+=`<details class="case-trail"><summary>Gesendete Anfrage</summary>${mail(c,true)}</details>`;
   if(c.answer)body+=`<p>${E(actions[c.answer])}${c.guest_name?` · <b>${E(c.guest_name)}</b>`:''}</p>`;
  }
  body+=reason;
  if(waiting)body+=reply(c,true);
  if(['named','refused','expired'].includes(c.status)){
   const valid=c.candidates.some(m=>m.event_id===c.event_id&&m.member_id===c.host_id);
   body+=valid?'<hr>'+decision(c):'<p class="notice warn">Die zugeordnete Öffnung ist nicht mehr bestätigt. Die Abrechnung ist gesperrt.</p>';
  }
  if(c.status==='billed')body+=invoice(s,c);
  body+='<hr>'+trail(c);
  if(active)body+=`<div class="row between"><span class="muted small">Fehlalarm oder unklarer Sachverhalt?</span>${button('close','Ohne Rechnung einstellen','sm')}</div>`;
 }
 return `<article class="card case-detail stack" id="case-detail" data-case-status="${E(c.status)}">
  <div class="row between"><h2 tabindex="-1">${ref(c.id)} · ${staff?E(kinds[c.kind]||'Hinweis'):'Anfrage zum Einlass'}</h2>${mark(c)}</div>
  ${body}
 </article>`;
}
function render(s){
 const id=JSON.stringify([s.ctx.site,s.ctx.role,s.ctx.user,s.ctx.member_id]);
 if(scope!==id){scope=id;selected=0;group='all'}
 const cases=s.incidents.cases;
 const requested=sessionStorage.getItem('simCase');
 if(requested&&admin(s)){
  sessionStorage.removeItem('simCase');
  selected=Number(requested);group='all';
  if(!cases.some(c=>c.id===selected)){
   return `<div class="case-layout">${caseList(cases,cases,true)}<section class="card"><h2>Fall nicht gefunden</h2>Bitte Standort und Spielstand prüfen.</section></div>`;
  }
 }
 const rows=cases.filter(c=>group==='all'||group===bucket(c));
 const current=rows.find(c=>c.id===selected)||rows[0];
 selected=current?.id||0;
 if(!cases.length)return empty(s,cases);
 return `<div class="case-layout">${caseList(cases,rows,admin(s))}
  ${current?detail(s,current):empty(s,cases)}</div>`;
}

const requestId=()=>Array.from(crypto.getRandomValues(new Uint32Array(4)),n=>n.toString(16).padStart(8,'0')).join('');
const messages={ask:'Anfrage im Testpostfach gespeichert.',reply:'Antwort im Fall gespeichert.',bill:'Testrechnung erstellt.',close:'Fall ohne Rechnung eingestellt.'};
function bind(s){
 const view=document.getElementById('view');
 const c=s.incidents.cases.find(x=>x.id===selected);
 const token=ui.token();
 const ownScope=()=>s.ctx.site===ui.site()&&token===ui.token()&&view.isConnected;
 let busy=false,last=null;
 function redraw(focus){
  if(busy||!ownScope())return;
  view.innerHTML=render(s);
  bind(s);
  view.querySelector(focus)?.focus();
 }
 async function save(op,params,btn){
  if(busy||!ownScope())return;
  const data={id:c.id,revision:c.revision,...params};
  const key=JSON.stringify([op,data]);
  if(last?.key!==key)last={key,id:requestId()};
  busy=true;btn.disabled=true;
  const modal=btn.closest('dialog');
  try{
   const result=await call('incidents.'+op,{...data,request_id:last.id});
   if(!ownScope())return;
   if(modal?.open&&modal.contains(btn))close();
   if(group!=='all')group=bucket(result);
   await refresh();
   if(token===ui.token()&&s.ctx.site===ui.site())toast(result.duplicate?'Bereits gespeichert.':messages[op]);
  }catch(e){ui.caught(e)}
  finally{busy=false;btn.disabled=false}
 }
 function dismiss(){
  const m=dialog('Fall '+ref(c.id)+' einstellen?',`<div class="stack">
   <p>Der Fall wird ohne Rechnung geschlossen. Eine offene Anfrage verschwindet aus dem Testpostfach. Der Verlauf bleibt in der Verwaltung sichtbar.</p>
   <div class="row between"><button data-close>Abbrechen</button>${button('confirm-close','Fall einstellen','danger')}</div>
  </div>`);
  const btn=m.querySelector('[data-case-action="confirm-close"]');
  btn.onclick=()=>save('close',{},btn);
 }
 view.querySelectorAll('button[data-case-id]').forEach(b=>b.onclick=()=>{
  if(busy)return;
  selected=Number(b.dataset.caseId);redraw('#case-detail h2');
  const current=view.querySelector('[aria-current=true]');
  if(current)current.parentElement.scrollTop=current.offsetTop-current.parentElement.clientHeight/3;
 });
 const filter=view.querySelector('#case-filter');
 if(filter)filter.onchange=()=>{
  if(busy){filter.value=group;return}
  group=filter.value;redraw('#case-filter')
 };
 view.querySelectorAll('[data-case-form]').forEach(f=>{
  const op=f.dataset.caseForm;
  if(op==='reply')f.onchange=()=>{
   const field=f.elements.namedItem('name');
   field.disabled=f.elements.answer.value!=='named';
   field.closest('label').hidden=field.disabled;
  };
  f.onsubmit=e=>{
   e.preventDefault();
   const d=form(f);
   if(op==='ask'){d.event_id=Number(d.event_id);d.days=Number(d.days)}
   if(op==='reply'&&d.answer==='named')d.name=d.name.trim();
   if(op==='bill'){d.target=c.status==='named'?'guest':'host';d.amount=c.amount}
   save(op,d,f.querySelector('[type=submit]'));
  }
 });
 view.querySelectorAll('button[data-case-action][type=button]').forEach(b=>b.onclick=async()=>{
  if(busy||!ownScope())return;
  switch(b.dataset.caseAction){
   case 'close':return dismiss();
   case 'invoice':return modules.finance.invoice(s,c.invoice_id);
   case 'dunning':modules.finance.openDunning(c.invoice_id,s.ctx.site);return go('finance');
   case 'reload':return refresh();
   case 'all':group='all';return redraw('#case-filter');
  }
 });
}
window.modules.incidents={render,bind,count};
})();
