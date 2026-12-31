/* Der Server führt Fristen auch bei geschlossenem Fenster. Die lokale Uhr dient nur der Anzeige. */
(()=>{
'use strict';
const {esc:E,icon:I,badge,call,dialog,form,close,caught,toast,token,site}=window.ui;
const kinds={help:'Hilfe am Eingang',contact:'Türkontakt fehlt',reader:'Leser nicht erreichbar',passage:'Zusätzlicher Durchgang',equipment:'Gerät gestört'};
const outcomes={resolved:'Störung behoben',checked:'Situation vor Ort geklärt',disproved:'Fehlmeldung bestätigt'};
const actions={report:'Testmeldung',backup:'An Ersatzkontakt',lead:'An Studioleitung',lost:'Zuständigkeit entfallen',ack:'Übernommen',handover:'Übergabe angefragt',close:'Abgeschlossen'};
const roles={admin:'Leitung',service:'Service',tech:'Technik'};
const labels={roster:'Dienstplan',report:'Testmeldung erstellen',ack:'Meldung übernehmen',handover:'Schicht übergeben',close:'Fall abschließen'};
const done={roster:'Dienstplan gespeichert',report:'Testmeldung eingegangen',ack:'Meldung übernommen',handover:'Übergabe angefragt',close:'Fall abgeschlossen'};
const ref=()=>Array.from(crypto.getRandomValues(new Uint32Array(4)),x=>x.toString(16).padStart(8,'0')).join('');
const fmt=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit',day:'2-digit',month:'2-digit'});
const stamp=v=>fmt.format(new Date(v*1000));
const interruption=c=>c.interruption?
 `<p class="small">${c.retrospective?'Nachsicht · ':''}Störung ab ${stamp(c.interruption.start)}${c.interruption.end!=null?' bis '+stamp(c.interruption.end):' · noch aktiv'}</p>`:'';
const options=(choices,selected)=>Object.entries(choices).map(([v,n])=>`<option value="${E(v)}" ${selected===v?'selected':''}>${E(n)}</option>`).join('');
const btn=(action,text,css='sm',id='')=>`<button type="button" class="${css}" data-rd="${action}" data-id="${E(id)}">${text}</button>`;
const render=()=>'<section id="rd-root" class="stack" aria-label="Ferndienst" aria-busy="true"><div class="card">Meldungen werden geladen …</div></section>';
function bind(s){
 const root=document.getElementById('rd-root'),session=token(),loc=s.ctx.site,user=s.ctx.user,admin=s.ctx.role==='admin';
 const active=()=>root.isConnected&&loc===site()&&session===token();
 let board,signature='',busy=false,loading=false,reload=false,received=0;
 const account=v=>v?`<strong>${E(v)}</strong>`:'Studioleitung';
 const team=()=>Object.entries(board.contacts);
 function caseCard(c){
  const closed=c.state==='closed',accepted=c.state==='accepted',handover=c.state==='handover';
  const canAccept=(admin||c.target===user)&&(c.owner!==user||c.level===2);
  const own=admin||c.owner===user;
  const status=closed?badge('Abgeschlossen'):accepted?badge('In Arbeit','good'):
    c.level===2?badge('Leitung erforderlich','bad'):c.level===1?badge('Ersatzkontakt','warn'):
    badge(handover?'Übergabe offen':'Ohne Quittung','warn');
  const buttons=closed?'':accepted&&own?
   (team().length>1?btn('handover','Übergeben','sm',c.id):'')+btn('close','Abschließen','primary sm',c.id):
   !accepted&&canAccept?btn('ack',handover?'Übergabe annehmen':'Übernehmen','primary sm',c.id):'';
  const detail=closed?`${E(outcomes[c.outcome])} · ${stamp(c.closed)}`:
    accepted?'Zuständig '+account(c.owner):
    `${handover?'Zuständig '+account(c.owner)+' · ':''}Quittung von ${account(c.target)}
     ${c.due?`<br>Frist ${stamp(c.due)} · <b data-rd-due="${c.due}"></b>`:'<br>Die Studioleitung muss die Meldung noch übernehmen.'}`;
  return `<article class="card rd-case${!closed&&!accepted&&c.level?' rd-escalated':''}" data-case="${E(c.id)}">
   <div class="row between"><small class="mono">${E(c.id)}</small>${status}</div>
   <h3>${E(kinds[c.kind])}</h3>${interruption(c)}
   <div class="rd-detail">${detail}</div>
   <div class="row between">${btn('history','Verlauf','ghost sm',c.id)}<div class="row">${buttons}</div></div></article>`;
 }
 function draw(){
  const {summary:k,roster:p}=board;
  const old=root.contains(document.activeElement)?document.activeElement:null;
  const chip=(value,label)=>`<div><b>${value}</b><span>${label}</span></div>`;
  const plan=(account,type)=>`<div><dt>${type}</dt><dd>${account&&Object.prototype.hasOwnProperty.call(board.contacts,account)?E(account):'<span class="rd-missing">Nicht besetzt</span>'}</dd></div>`;
  const completed=board.cases.filter(c=>c.state==='closed');
  const missing=!p.primary||!p.backup||![p.primary,p.backup].every(v=>Object.prototype.hasOwnProperty.call(board.contacts,v));
  const lead=team().some(([,r])=>r==='admin');
  root.innerHTML=`<section class="rd-summary">
   <div>${chip(k.open,'Offen')}${chip(k.waiting,'Ohne Quittung')}${chip(k.escalated,'Eskaliert')}</div>
   ${btn('report',I('plus')+'<span>Testmeldung</span>','rd-create')}</section>
   <div class="rd-columns">
    <div class="stack rd-cases">
     <div class="row between"><h2>Offene Meldungen</h2>${btn('refresh',I('refresh')+'<span>Aktualisieren</span>','sm')}</div>
     ${board.deferred?.active||board.deferred?.review?`<p class="notice warn">Warten auf einen freien Fallplatz · ${board.deferred.active} aktiv · ${board.deferred.review} zur Nachsicht</p>`:''}
     ${k.open?board.cases.filter(c=>c.state!=='closed').map(caseCard).join(''):
       '<div class="card rd-quiet"><strong>Keine offenen Meldungen</strong><p>Mit einer Testmeldung lässt sich die Annahmefrist prüfen.</p></div>'}
     ${completed.length?`<div class="row between"><h2>Zuletzt abgeschlossen</h2>${badge(completed.length===1?'1 Fall':completed.length+' Fälle')}</div>`+completed.map(caseCard).join(''):''}
    </div>
    <aside class="stack">
     <section class="card stack">
      <div class="row between"><h2>Bereitschaft</h2>${admin&&!s.ctx.restricted?btn('roster','Einrichten','sm'):''}</div>
      <dl class="rd-plan">${plan(p.primary,'Erstkontakt')}${plan(p.backup,'Ersatzkontakt')}<div><dt>Annahmefrist je Stufe</dt><dd>${p.seconds} s</dd></div></dl>
      ${missing||!lead?'<div class="notice warn">Die Bereitschaft ist unvollständig. Leitung und zwei aktive Teamkonten prüfen.</div>':''}
      <p class="muted small">Ohne Quittung wechselt die Meldung zum Ersatzkontakt und anschließend zur Leitung. Bei einer Übergabe bleibt die bisherige Schicht bis zur Annahme zuständig.</p>
     </section>
     <section class="card stack"><h3>Lokale Übung · ${E(loc)}</h3>
      <p>Aktuelle Meldungen erscheinen im Alarmfenster. Eine Nachsicht bleibt im Ferndienst. Eine Weiterleitung setzt einen separat eingerichteten Testempfänger voraus. Kein Notruf, keine Türschaltung.</p>
      <small class="muted">Serverstand <span data-rd-time></span> · Berlin<br>Abgleich alle fünf Sekunden bei geöffneter Ansicht.</small>
     </section>
    </aside>
   </div>`;
  if(old?.dataset.rd)Array.from(root.querySelectorAll('button[data-rd]')).find(el=>el.dataset.rd===old.dataset.rd&&el.dataset.id===old.dataset.id)?.focus({preventScroll:true});
  const nav=document.querySelector('nav [data-go="remote"]');
  if(nav){
   const counter=nav.querySelector('.counter')||document.createElement('span');
   counter.className='counter';counter.textContent=k.open;
   if(k.open)nav.append(counter);else counter.remove()
  }
 }
 function countdown(){
  const current=board.now+Math.floor((performance.now()-received)/1000);
  for(const node of root.querySelectorAll('[data-rd-due]')){
   const left=Number(node.dataset.rdDue)-current;
   node.textContent=left>0?'noch '+left+' s':'Frist erreicht';
  }
 }
 async function load(force=false){
  if(busy||!active())return;
  if(loading){if(force)reload=true;return}
  loading=true;
  try{
   const result=await call('remote.board');
   if(!active()||result.site!==loc)return;
   received=performance.now();board=result;
   const next=JSON.stringify({...board,now:0});
   if(force||signature!==next){draw();signature=next}
   root.querySelector('[data-rd-time]').textContent=stamp(board.now);countdown()
  }catch(e){
   if(active()){
    root.innerHTML='<div class="card stack"><strong>Aktueller Dienststand fehlt.</strong>'+btn('refresh','Erneut versuchen')+'</div>';
    signature='';caught(e)
   }
  }finally{
   loading=false;root.setAttribute('aria-busy','false');
   if(reload){reload=false;load(true)}
  }
 }
 function history(c){
  const list=c.events.map(h=>`<li><strong>${E(actions[h.event])}</strong>
    <p class="small muted">${stamp(h.at)} · ${E(h.actor||'System')}${h.target?' → '+E(h.target):''}</p></li>`).join('');
  dialog('Verlauf · '+c.id,`<div class="stack"><h3>${E(kinds[c.kind])}</h3>${interruption(c)}
   <p class="small muted">${E(loc)} · ${c.revision>20?'Letzte 20 Schritte · ':''}Berliner Ortszeit</p>
   <ol class="rd-history">${list}</ol>
   ${c.outcome?`<div class="notice">${E(outcomes[c.outcome])}</div>`:''}</div>`)
 }
 function ask(cmd,c){
  const r=board.roster;
  const people=(name,label,sel,except)=>`<label>${label}<select name="${name}" required><option value="">Konto wählen</option>
   ${team().filter(([v])=>v!==except).map(([v,role])=>`<option value="${E(v)}" ${v===sel?'selected':''}>${E(v)} · ${E(roles[role])}</option>`).join('')}</select></label>`;
  const content={
   report:()=>`<label>Art der Testmeldung<select name="kind">${options(kinds,'help')}</select></label>
    <p>Die Übung beginnt sofort. Die Meldung erscheint im Testverbund.</p>`,
   ack:()=>`<p>Du übernimmst die Meldung als <strong>${E(user)}</strong>.</p>`,
   handover:()=>people('to','Nächste Schicht','',c.owner)+'<p>Bis zur Quittung der nächsten Schicht bleibt die aktuelle Zuständigkeit bestehen.</p>',
   close:()=>`<label>Prüfergebnis<select name="outcome" required><option value="">Ergebnis wählen</option>${options(outcomes)}</select></label>
    <p>Der Fall wird mit diesem Ergebnis abgeschlossen. Es folgt keine Abrechnung.</p>`,
   roster:()=>people('primary','Erstkontakt',r.primary)+people('backup','Ersatzkontakt',r.backup)+
    `<label>Annahmefrist je Stufe in Sekunden<input type="number" min="10" max="3600" required name="seconds" value="${r.seconds}"></label>
     <p>Änderungen gelten für neue Fälle. Zwei verschiedene Teamkonten sind erforderlich. Die Leitung kann sie unter Einstellungen anlegen.</p>`
  };
  const button={ack:'Übernehmen',report:'Testmeldung erstellen',roster:'Dienstplan speichern',handover:'Übergabe anfragen',close:'Abschließen'};
  const modal=dialog(labels[cmd],`<form id="rd-edit" class="stack">
   <div><small class="muted">${E(loc)} ${c?' · '+E(c.id):''}</small>${c?'<h3>'+E(kinds[c.kind])+'</h3>':''}</div>
   ${content[cmd]()}<div class="row between"><button data-close type="button">Abbrechen</button><button type="submit" class="primary">${button[cmd]}</button></div></form>`);
  const edit=modal.querySelector('#rd-edit'),submit=edit.querySelector('[type=submit]');
  const rid=ref();
  edit.onsubmit=async event=>{
   event.preventDefault();
   if(!active()||busy||!modal.open||!edit.isConnected)return;
   busy=true;submit.disabled=true;
   const payload={...form(edit),request_id:rid};
   if(c)Object.assign(payload,{id:c.id,revision:c.revision});
   if(cmd==='roster')Object.assign(payload,{seconds:Number(payload.seconds),revision:r.revision});
   try{
    const reply=await call('remote.'+cmd,payload);
    if(!active()||reply.site!==loc)return;
    if(edit.isConnected)close();
    toast(reply.repeat?'Bereits gespeichert.':done[cmd]);
    busy=false;await load(true)
   }catch(e){if(active())caught(e)}
   finally{busy=false;submit.disabled=false}
  }
 }
 root.onclick=event=>{
  const button=event.target.closest('button[data-rd]');
  if(!button||!active()||busy||document.getElementById('navigation')?.classList.contains('show'))return;
  const {rd:cmd,id}=button.dataset;
  if(cmd==='refresh'){load(true);return}
  if(!board)return;
  const c=id?board.cases.find(x=>x.id===id):null;
  if(id&&!c)return;
  if(cmd==='history')history(c);
  else ask(cmd,c)
 };
 load(true);
 const timer=setInterval(()=>{
  if(!active()){clearInterval(timer);return}
  if(document.hidden||document.getElementById('modal').open||document.getElementById('fit-issue'))return;
  if(board)countdown();
  if(performance.now()-received>=4900)load()
 },500)
}
window.modules.remote={render,bind};
})();
