(()=>{
'use strict';
const {esc:E,money,day,badge,toast,call,refresh,go,form,download,dialog,close,icon:I,brand,auth,token,site}=window.ui;
const $=id=>document.getElementById(id);
let s,page,seq=0,connection;
ui.viewStamp=()=>seq;
ui.readerAt=id=>s?.access?.events?.find(e=>e.id===id&&e.site===site())?.reader;
const linked=()=>connection?.mode==='manager';
const buildText=sim=>linked()?
 'Manager '+E(connection.managerVersion)+' · Verbund mit Simulator '+E(connection.simulatorVersion):
 'Manager 0.26.0 · '+(sim?'Labor 3.27.0':s?.partnerProfile?.mode==='sandbox'?'Anbietertest':'Lokaler Testbetrieb');
const roles={admin:'Studioleitung',service:'Service',finance:'Finanzen',member:'Mitglied',tech:'Technik'};
const labels={leitung:'Standorte',server:'Serverstatus',remote:'Ferndienst',home:'Übersicht',members:'Mitglieder',contracts:'Verträge & Tarife',access:'Zutritt',finance:'Finanzen',partners:'Firmenfitness',operations:'Studiobetrieb',tasks:'Aufgaben',courses:'Kurse & Termine',ai:'KI-Assistent',settings:'Einstellungen',portal:'Mein Studio',shop:'Mitglied werden',docs:'Meine Unterlagen'};
const demoNames={admin:'Studioleitung',service:'Service',finanzen:'Finanzen',technik:'Technik',mitglied:'Mitglied · privat',gast:'Mitglied · Epassi',wellpass:'Mitglied · Wellpass',team2:'Service · zweites Studio'};
const allowed={admin:'home leitung members contracts access finance partners operations courses tasks ai settings',service:'home members contracts access partners operations courses tasks ai',finance:'home finance partners tasks ai',tech:'access operations',member:'portal shop courses docs'};
const nav=r=>{
 const items=allowed[r].split(' ');
 if(['admin','member'].includes(r)&&Array.isArray(s?.incidents?.cases)){
  items.splice(items.indexOf(r==='admin'?'access':'portal')+1,0,'incidents');
 }
 if(s?.remote&&['admin','tech','service'].includes(r))items.splice(items.indexOf('operations')+1,0,'remote');
 if(s?.server&&r==='admin')items.push('server');
 return items
};
const admin=()=>s.ctx.role==='admin',staff=()=>['admin','service'].includes(s.ctx.role), own=()=>s.ctx.role==='member';
const name=id=>s.members.find(m=>m.id===+id)?.name||'Mitglied '+id;
const ref=id=>String(id).padStart(4,'0');
const key=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const plus=(text,action)=>`<button class="primary" data-act="${action}">${I('plus')} ${text}</button>`;
const act=(t,a,v='',c='sm')=>`<button type="button" class="${c}" data-act="${a}" data-id="${E(v)}">${t}</button>`;
const route=(p,label,c='ghost sm')=>`<button class="${c}" data-go="${p}">${label} ${I('chev')}</button>`;
const member=id=>staff()?`<button class="link" data-member="${id}">${E(name(id))}</button>`:E(name(id));
const mopts=(sel=0)=>s.members.map(m=>`<option value="${m.id}" ${m.id===+sel?'selected':''}>${E(m.name)} · M-${ref(m.id)}</option>`).join('');
const none=text=>`<p class="muted">${E(text)}</p>`;
const table=(cols,trs,empty='Noch keine Einträge.')=>trs.length?`<div class="table-wrap"><table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>${trs.join('')}</tbody></table></div>`:none(empty);
const card=(title,body,button='')=>`<section class="card stack"><div class="row between"><h2>${title}</h2>${button}</div>${body}</section>`;
const stat=(label,value,note)=>`<div class="stat"><span>${label}</span><strong>${value}</strong><small>${note}</small></div>`;
const time=iso=>new Date(iso).toLocaleTimeString('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit'});
const initial=v=>E(String(v).split(' ').slice(0,2).map(n=>n[0]).join('').toUpperCase());
const dates=c=>`${day(c.start)} → ${c.end?day(c.end):'offen'}`;
const status=c=>c.status==='consumed'?badge('Nachberechnet'):c.status==='revoked'?badge('Widerrufen','bad'):c.end&&c.end<s.today?badge('Beendet'):c.start>s.today?badge('Geplant'):c.visits===0?badge('Aufgebraucht'):!c.valid?badge('Pause','warn'):!c.paid?badge('Zahlung offen','warn'):c.status==='cancelled'?badge('Gekündigt','warn'):badge('Aktiv','good');
const price=t=>money(t.price)+(['u18','monthly','flex'].includes(t.kind)?' / Monat':'');
const checked=(n,t,required=true)=>`<label class="check full"><input type="checkbox" name="${n}" value="yes" ${required?'required':''}>${t}</label>`;
const field=(l,n,t='text',v='',a='required')=>`<label>${l}<input name="${n}" type="${t}" value="${E(v)}" ${a}></label>`;
const select=(l,n,options)=>`<label>${l}<select name="${n}" required>${options}</select></label>`;
const options=obj=>Object.entries(obj).map(([v,n])=>`<option value="${E(v)}">${E(n)}</option>`).join('');
const uid=()=>s.ctx.member_id||'';
function editor(title,body,submit,fn){
 const m=dialog(title,`<form id="edit" class="stack"><div class="fields">${body}</div><div class="row between"><button data-close type="button">Abbrechen</button><button type="submit" class="primary">${submit}</button></div></form>`);
 const f=$('edit');f.onsubmit=async e=>{e.preventDefault();const d=form(f);const b=f.querySelector('[type=submit]');b.disabled=true;try{await fn(d)}catch(err){ui.caught(err)}finally{b.disabled=false}};return m
}
async function run(op,d={},message='Gespeichert.'){
 const r=await call('studio.'+op,d);close();await refresh();toast(r.message||message);return r
}
// Kleine technische Zeichnung der Hantel für das lokale Studio. Alle Maße im selben Koordinatensystem.
const gymMark=(()=>{
 const disc=(x,r,w,face=false)=>{
  const rx=r*.47;
  return `<g transform="translate(${x} 0)">
   <path d="M0 -${r} H${w} a${rx} ${r} 0 0 1 0 ${2*r} H0Z" fill="url(#plate)" stroke="#0f342e" stroke-width="1"/>
   <ellipse rx="${rx}" ry="${r}" fill="url(#rim)" stroke="#cbffd5" stroke-width="1"/>
   <ellipse rx="${rx-2.6}" ry="${r-4}" fill="url(#face)" stroke="#0d7261" stroke-width="1"/>
   ${face?`<ellipse rx="${rx-6}" ry="${r-12}" fill="none" stroke="#8ae5bd" stroke-width="1"/>
    <ellipse rx="${rx-6}" ry="${r-12}" cy="1" fill="none" stroke="#0a695c" stroke-width="1"/>
    <g transform="scale(.55 1)" font-family="Arial,sans-serif" font-weight="bold" font-size="12" text-anchor="middle" fill="#d0ffdf">
     <text y="-25">10</text><text y="33">KG</text>
    </g>`:''}
  </g>`;
 };
 return `<svg class="gym-mark" aria-hidden="true" viewBox="0 0 340 234" fill="none">
  <defs>
   <linearGradient id="plate" x2="0" y2="1">
    <stop stop-color="#bfffd8"/><stop offset=".08" stop-color="#93fabe"/>
    <stop offset=".19" stop-color="#56daaa"/><stop offset=".33" stop-color="#4fb991"/>
    <stop offset=".54" stop-color="#197f6a"/><stop offset=".73" stop-color="#125749"/>
    <stop offset=".91" stop-color="#0e423d"/><stop offset=".98" stop-color="#267964"/>
   </linearGradient>
   <linearGradient id="face" x1="0" y1="0" x2=".95" y2=".6">
    <stop stop-color="#9efbc3"/><stop offset=".54" stop-color="#4dba91"/><stop offset="1" stop-color="#167864"/>
   </linearGradient>
   <linearGradient id="rim" x2=".36" y2=".86"><stop stop-color="#edffe9"/><stop offset="1" stop-color="#47b196"/></linearGradient>
   <linearGradient id="bar" x2="0" y2="1"><stop stop-color="#b8d5d3"/><stop offset=".16" stop-color="#fff"/>
    <stop offset=".4" stop-color="#9bb5b8"/><stop offset=".58" stop-color="#61778a"/><stop offset=".86" stop-color="#26475a"/><stop offset="1" stop-color="#8ba9a6"/></linearGradient>
   <pattern id="grip" patternUnits="userSpaceOnUse" width="4" height="4"><path d="m0 0 4 4m0-4L0 4" stroke="#082d3c" stroke-width=".75"/></pattern>
  </defs>
  <g transform="translate(168 118) rotate(-23)">
   ${disc(113,28,14)}${disc(88,49,22)}${disc(63,55,22)}${disc(48,22,12)}
   <path d="M-75-11H54a5.5 11 0 0 1 0 22H-75Z" fill="url(#bar)"/>
   <rect x="-45" y="-10" width="87" height="20" fill="url(#grip)" opacity=".64"/>
   ${disc(-80,55,22)}${disc(-106,49,22,true)}${disc(-118,19,12)}
   <path d="M-131-10H-118a5 10 0 0 1 0 20H-131Z" fill="url(#bar)"/>
   <ellipse cx="-131" rx="5" ry="10" stroke="#defff2" fill="#6c9695"/>
   <ellipse cx="-131" rx="2.7" ry="5.6" fill="#133f41"/>
  </g>
 </svg>`;
})();
const pin='<svg aria-hidden="true" class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M20 10c0 5-6 10-8 12C10 20 4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.7"/></svg>';
const longDay=iso=>new Date(iso+'T12:00:00Z').toLocaleDateString('de-DE',{timeZone:'Europe/Berlin',weekday:'long',day:'numeric',month:'long',year:'numeric'});
async function login(){
 ++seq;modules.aufgaben321.pause(true);
 document.title='ShapeMyGym · Studioverwaltung';
 const init=await call('info');
 if(init.simulator && sessionStorage.getItem('fromSim')){
   const target=sessionStorage.getItem('fromSim');sessionStorage.removeItem('fromSim');
   const result=await call('login',{login:'admin'});
   if(sessionStorage.getItem('simView')==='mahnwesen'){
     sessionStorage.removeItem('simView');page='finance';modules.finance.openDunning()
   }
   auth(result.session,target==='Sued'?target:'Nord');return refresh()
 }
 const demo=init.mode==='demo'&&init.demo.length>0;
 const sites=init.siteLabels||{Nord:'Standort 1',Sued:'Standort 2'};
 const setupSites=init.fresh&&init.siteLabels?`<div class="fields">
   ${Object.values(sites).map((name,i)=>field('Standort '+(i+1),'siteLabel'+i,'text',name,
     'required autocomplete="off" maxlength="'+E(init.siteLabelMax)+'"')).join('')}</div>
   <small>Beide Namen sind bei der Registrierung sichtbar. Du kannst sie später im Standortprofil ändern.</small>`:'';
 $('root').innerHTML=`<div class="entry"><div class="sign">
 <section class="hero"><div>${brand}<p class="brand-caption">Studioverwaltung</p></div>
 ${gymMark}
 <div class="sign-copy"><h1>Dein Studio.<br>Dein Überblick.</h1><p>Mitgliedschaften, Zutritt und Beiträge an einem Ort.</p></div></section>
 <section class="stack"><div class="row">${badge(init.server315?'Server 3.27.0 · Lokaler Test':init.partnerMode==='sandbox'?'Anbietertest · HTTPS':init.partnerMode?'Partner lokal':demo?'Demo mit Beispieldaten':'Eigener Testbestand','good')}</div><h2>${init.fresh?'Leitung einrichten':'Willkommen'}</h2>
 <p class="muted">${init.fresh?'Lege für „admin“ ein Kennwort mit mindestens zehn Zeichen fest.':demo?'Wähle ein Testprofil oder dein eigenes Konto.':'Melde dich mit deinem lokalen Konto an.'}</p>
 <form id="login" class="stack">${demo?select('Testprofil','login',init.demo.map(u=>`<option value="${E(u.login)}">${E(demoNames[u.login]||u.login)}</option>`).join('')+'<option value="custom">Eigenes Konto</option>'):''}
 <div id="account" class="stack" ${demo?'style="display:none"':''}>${init.fresh?'':field('Benutzername','username','text','','autocomplete="username"')}${field('Kennwort','password','password','','autocomplete="'+(init.fresh?'new-password':'current-password')+'"')}${init.fresh?field('Kennwort wiederholen','again','password'):''}</div>
 ${setupSites}
 <button class="primary" type="submit">${init.fresh?'Einrichten':demo?'Studio öffnen':'Anmelden'} ${I('chev')}</button></form>
 ${init.fresh?'':'<button id="enrol">Neues Mitgliedskonto erstellen</button>'}
 <div class="notice warn">${init.partnerMode==='sandbox'?'Externe Testdienste aktiv. Nur freigegebene Testdaten verwenden. Keine Echtzahlungen oder Türschaltung.':'Bitte nur Testdaten verwenden. Zahlungen, Partnermeldungen und Türöffnungen sind simuliert.'}</div>
 <p class="small muted build">ShapeMyGym · ${buildText(init.simulator)}</p></section></div></div>`;
 if(!init.fresh)$('enrol').onclick=()=>editor('Mitgliedskonto erstellen',
 select('Standort','site',options(sites))+field('Vollständiger Name','name')+
 field('E-Mail','email','email')+field('Geburtstag','birth','date')+field('Bei U18 · Vertretung','guardian','text','','')+
 field('Benutzername','login','text','','required autocomplete="username"')+
 field('Kennwort · mind. 10 Zeichen','password','password','','required minlength="10" autocomplete="new-password"')+
 field('Kennwort wiederholen','again','password','','required autocomplete="new-password"')+
 checked('consent','Ich erstelle ein lokales Testkonto mit erfundenen Daten.'),
 'Konto erstellen',async d=>{
   if(d.password!==d.again)return ui.browserIssue('FORM_PASSWORD','Die Kennwörter stimmen nicht überein. Bitte beide Eingaben prüfen.',$('edit').elements.again);
   const info=await call('register',d);close();auth(info.session,info.site);page='shop';await refresh()
 });
 if(demo)$('login').elements.login.onchange=e=>$('account').style.display=e.target.value==='custom'?'flex':'none';
 $('login').onsubmit=async e=>{e.preventDefault();const d=form(e.target);
 if(init.fresh&&d.password!==d.again)return ui.browserIssue('FORM_PASSWORD','Die Kennwörter stimmen nicht überein. Bitte beide Eingaben prüfen.',$('login').elements.again);
 const login=demo&&d.login!=='custom'?d.login:d.username;
 const payload={login,password:d.password};
 if(setupSites){
   payload.siteLabels={};
   Object.keys(sites).forEach((id,i)=>{payload.siteLabels[id]=d['siteLabel'+i].trim()});
 }
 const info=await call(init.fresh?'setup':'login',payload);auth(info.session,info.site);page=nav(info.role)[0];await refresh()
 };
}
window.fitLogin=login;
// Ein alter Portal-Tab darf nach Wechsel des Mitgliedskontos keine frühere Sitzung zeigen.
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
const todayTasks=()=>s.tasks.filter(t=>t.status==='Offen');
const openTasks=()=>s.taskSummary321?.open??todayTasks().length;
function tasks(list,today=s.today){
 if(!list.length)return none('Aktuell gibt es hier nichts zu tun.');
 return `<div>${list.map(t=>{
  const open=t.status==='Offen';
  return `<div class="listItem task-row" data-task="${t.id}"><button class="sm task-toggle" ${(t.owner&&t.owner!==s.ctx.user&&!admin())||t.locked319?'disabled':''} data-act="task_toggle" data-id="${t.id}" aria-label="${open?'Als erledigt markieren':'Wieder öffnen'}" title="${open?'Als erledigt markieren':'Wieder öffnen'}">${open?'':'✓'}</button>
   <div class="truncate"><strong>${t.urgent319?'Dringend · ':''}${E(t.title)}</strong><p class="muted small">${t.member_id?E(name(t.member_id))+' · ':''}${day(t.due)}${t.owner?' · '+E(t.owner):''}${t.locked319?' · Im Gerätebuch abschließen':''}</p></div>
   ${badge(!open?'Erledigt':t.due<today?'Überfällig':t.due===today?'Heute':'Geplant',!open?'good':t.due<today?'bad':t.due===today?'warn':'neutral')}
   ${open&&(!t.owner||t.owner===s.ctx.user||admin())?act(t.owner?'Freigeben':'Übernehmen','task_claim',t.id):''}</div>`;
 }).join('')}</div>`
}
function metric(target,label,value,note){
 const active=nav(s.ctx.role).includes(target);
 const tag=active?'button':'div';
 return `<${tag} class="stat metric ${target}" ${active?`data-go="${target}"`:''}>
 <span>${label}</span><strong>${value}</strong><small>${note}</small>
 <span class="symbol">${I(target)}</span></${tag}>`
}
function rightsChart(total,partner){
 const share=total?partner*100/total:0;
 return `<div class="rights">
 <div class="donut">
 <svg viewBox="0 0 120 120" aria-hidden="true" fill="none" stroke-width="13">
 <circle cx="60" cy="60" r="51" stroke="${total?'#183d47':'#e5eceb'}"/>
 <circle cx="60" cy="60" r="51" stroke="#2fbc8b" transform="rotate(-90 60 60)" pathLength="100" stroke-dasharray="${share} 100"/>
 </svg><div><strong>${total}</strong><small>gültig</small></div></div>
 <div class="legend"><div>Privat<strong>${total-partner}</strong></div><div>Firmenfitness<strong>${partner}</strong></div></div>
 </div>`;
}
function home(){
 const f=s.finance.summary,a=s.access.summary,alive=s.contracts.filter(c=>c.valid&&c.paid),partner=alive.filter(c=>['epassi','wellpass'].includes(c.kind)).length;
 const open=todayTasks(),due=s.taskSummary321?.due??open.filter(t=>t.due<=s.today).length;
 const numbers=[
  metric('members','Mitglieder',s.members.length,alive.length+(alive.length===1?' gültiges Vertragsrecht':' gültige Vertragsrechte')),
  metric('access','Scans heute',a.scans,a.denied+' ohne Freigabe'),
  f?metric('finance','Offene Beiträge',money(f.open),f.overdue+(f.overdue===1?' überfälliger Beleg':' überfällige Belege')):
    metric('courses','Termine',s.courses.filter(c=>c.starts>s.today+'T'+s.clock).length,'Kurse und Trainings'),
  metric('tasks','Offene Aufgaben',openTasks(),due+' bis heute fällig')
 ];
 const next=s.access.events.slice(0,5).map(e=>`<div class="listItem scan-row">
 <span class="avatar">${e.member_id?initial(name(e.member_id)):I('access')}</span>
 <div class="truncate"><strong>${e.member_id?member(e.member_id):'Ohne Zuordnung'}</strong><p class="muted small">${E(e.reason)}</p></div>
 <span class="small muted">${e.day===s.today?'':day(e.day)+' · '}${time(e.created)} Uhr</span>
 ${badge(e.decision==='granted'&&!e.pending?'Freigabe':'Prüfen',e.decision==='granted'&&!e.pending?'good':'warn')}</div>`).join('');
 return `<div class="stack dashboard">${facilityNow()}
  <div class="grid four">${numbers.join('')}</div>
  <div class="dash-top">
   <div class="hero"><div class="copy stack"><div>
    <div class="kicker">${E(s.brand?.label||s.ctx.site)}</div><h2>${staff()?'Mitglied aufnehmen':'Beiträge prüfen'}</h2></div>
    <p>${staff()?'Profil erstellen, Tarif auswählen und Vertrag abschließen.':'Belege und Rückgaben prüfen, Teilzahlungen buchen und Mahnungen vorbereiten.'}</p>
    <div>${staff()?plus('Mitglied anlegen','member'):route('finance','Zu den Beiträgen')}</div></div>${gymMark}
   </div>
   ${card('Vertragsrechte',rightsChart(alive.length,partner),staff()?route('contracts','Details'):'')}
  </div>
  <div class="strip">
   <div class="stack">
    ${card('Aufgaben',tasks(open.slice(0,5)),route('tasks','Alle anzeigen'))}
    ${staff()?card('Letzte Scans',next?'<div>'+next+'</div>':none('Noch keine Scans. Starte den virtuellen Leser im Bereich Zutritt.'),route('access','Zum Leser')):''}
   </div>
   <div class="stack">
    ${f?card('Zahlungsübersicht',`<div class="row between"><span class="muted">Eingegangen</span><strong>${money(f.paid)}</strong></div><div class="row between"><span class="muted">Erstattung prüfen</span><strong>${money(f.refund)}</strong></div>`,route('finance','Details')):''}
    <section class="card assistant stack"><h2>${I('ai')} Studio-Assistent</h2><p>Frage nach dem Tagesbericht oder prüfe die letzten Einlassversuche.</p>${route('ai','Assistent öffnen','dark')}</section>
   </div>
  </div>
 </div>`
}
function memberRows(q=''){
 const query=q.trim().toLowerCase(),number=/^m-[0-9]{4,}$/.test(query);
 return table(['Mitglied','Nummer','Tarife','Geburtstag',''],s.members.filter(m=>number?query==='m-'+ref(m.id):(m.name+' '+m.email+' '+ref(m.id)).toLowerCase().includes(query)).map(m=>`<tr><td><div class="person"><span class="avatar">${initial(m.name)}</span><div>${member(m.id)}<p class="muted small">${E(m.email)}</p></div></div></td><td>M-${ref(m.id)}</td><td>${s.contracts.filter(c=>c.member_id===m.id&&c.status!=='revoked').map(c=>badge(c.tariff_name)).join(' ')||'—'}</td><td>${day(m.birth)}</td><td>${act('Vertrag +','contract',m.id)}</td></tr>`),'Keine passenden Mitglieder.')
}
function people(){
 return `<div class="stack">${modules.vertrag.board(s)}${card('Mitgliederverzeichnis','<input id="find" type="search" placeholder="Name, E-Mail oder Nummer" aria-label="Mitglieder suchen"><div id="matches">'+memberRows()+'</div>',plus('Mitglied','member'))}
 ${card('Interessenten & Probetrainings',table(['Name','Termin','Kontakt erlaubt','Status',''],s.leads.map(l=>`<tr><td>${E(l.name)}<br>${E(l.email)}</td><td>${day(l.day)}</td><td>${l.consent?'Ja':'Nein'}</td><td>${E(l.status)}</td><td>${l.status==='Mitglied'?'':act('Übernehmen','convert',l.id)}</td></tr>`)),plus('Probetraining','lead'))}</div>`
}
function agreements(list){
 return table(['Vertrag',own()?'Zugang':'Mitglied','Laufzeit','Beitrag','Status',''],list.map(c=>`<tr><td><strong>${E(c.tariff_name)}</strong><p class="small muted">V-${ref(c.id)}${c.visits>=0?' · '+c.visits+' übrig':''}</p></td><td>${own()?E(c.open_from+'–'+c.open_to):member(c.member_id)}</td><td>${dates(c)}</td><td>${price(c)}</td><td>${status(c)}</td><td>${act('Details','details',c.id)}</td></tr>`))
}
function tariffs(){
 return `<div class="grid three">${s.tariffs.filter(t=>!own()||t.enabled).map(t=>`<section class="card stack"><div class="row between"><h2>${E(t.name)}</h2>${t.enabled?'':badge('Archiv')}</div><strong>${price(t)}</strong><p class="muted">${E(t.open_from)}–${E(t.open_to)} Uhr · ${t.visits>0?t.visits+' Besuch(e)':'Unbegrenzt'}<br>Startgebühr ${money(t.fee)}</p><div class="row">${t.enabled?act(own()?'Auswählen':'Abschließen','pick',t.id,'primary sm'):''}${admin()?act(t.enabled?'Archivieren':'Aktivieren','toggle_tariff',t.id):''}</div></section>`).join('')}</div>`
}
function agreementsPage(){return `<div class="stack">${card('Alle Verträge',agreements(s.contracts),'<div class="row">'+(admin()&&!s.simulator&&!linked()&&(!s.partnerProfile||s.server315)?act('Altfälle','altfaelle'):'')+plus('Vertrag','contract')+'</div>')}
 <div class="row between"><h2>Tarifkatalog</h2>${admin()?plus('Tarifversion','tariff'):''}</div>${tariffs()}
 ${admin()?card('Gutscheine für Einzelkarten',table(['Code','Wert','Ablauf','Status'],s.coupons.map(c=>`<tr><td>${E(c.code)}</td><td>${money(c.cents)}</td><td>${day(c.expires)}</td><td>${c.used?'Eingelöst':c.expires<s.today?'Abgelaufen':'Verfügbar'}</td></tr>`)),plus('Gutschein','coupon')):''}</div>`}
function documents(mid){
 return table(['Dokument','Vertrag','Datum',''],s.docs.filter(x=>x.member_id===+mid).map(x=>`<tr><td>${E(x.kind)}</td><td>V-${ref(x.contract_id)}</td><td>${day(x.created)}</td><td>${act('Öffnen','doc',x.id)}</td></tr>`))
}
function journal(id,prop){
 return s[prop].filter(n=>n.member_id===+id).map(n=>`<div class="listItem"><small class="muted">${day(n.created)} · ${time(n.created)}</small><p class="pre">${E(n.body)}</p></div>`).join('')||none('Noch keine Einträge.')
}
function ledger(id){
 const visible=items=>items.filter(x=>x.member_id===+id);
 const bills=admin()?'<div id="member-bills" class="stack"></div>':'';
 return bills+'<h3>Letzte sichtbare Scans</h3>'+table(['Vorgang','Tag','Ergebnis'],visible(s.access.events).map(e=>`<tr><td>${act('#'+e.id,'scan_event',e.id)}</td><td>${day(e.day)}</td><td>${E(e.reason)}</td></tr>`))
}
function detail(id){
 const m=s.members.find(x=>x.id===+id);if(!m)return;
 dialog('M-'+ref(id)+' · '+m.name,`<div class="stack"><div class="row between"><div>${E(m.email)}<p class="small muted">Geboren ${day(m.birth)} · Vertreter ${E(m.guardian||'—')}</p></div>${act('Bearbeiten','member',m.id)}</div>
 <div class="row">${act('Neuer Vertrag','contract',m.id,'primary')}${act('Notiz','note',id)}${act('Trainingsplan','plan',id)}<button class="sm" data-ai-member="${id}">${I('ai')} KI</button></div>
 ${agreements(s.contracts.filter(c=>c.member_id===+id))}${ledger(id)}<h3>Unterlagen</h3>${documents(id)}<h3>Notizen</h3>${journal(id,'notes')}<h3>Trainingspläne</h3>${journal(id,'plans')}</div>`)
 if(admin())modules.finance.member(s,+id,$("member-bills"));
}
function contractDetail(id){
 const c=s.contracts.find(x=>x.id===+id);
 const monthly=['monthly','flex','u18'].includes(c.kind);
 dialog('V-'+ref(c.id)+' · '+c.tariff_name,`<div class="stack"><div class="row between"><strong>${E(name(c.member_id))}</strong>${status(c)}</div>
 <div class="grid two">${stat('Beitrag',price(c),'Startgebühr '+money(c.fee))}${stat('Zutritt',c.open_from+'–'+c.open_to,c.visits>=0?c.visits+' Besuch(e) übrig':'Ohne Kartenlimit')}</div>
 <p>Vertragspartner · ${E(c.holder)}<br>Zahlende Person · ${E(c.payer)}</p><p>Vertragslaufzeit · ${dates(c)}<br>${c.pause_to&&c.pause_to<s.today?'Letzte Pause':'Pause'} · ${c.pause_from?day(c.pause_from)+' bis '+day(c.pause_to):'Keine'}</p>
 <div class="notice">${E(c.terms)}</div><div class="row">${!['revoked','consumed'].includes(c.status)&&(!c.end||c.end>=s.today)?`${monthly&&(!c.pause_to||c.pause_to<s.today)?act(staff()?'Pause eintragen':'Pause anfragen','pause',id):''}${monthly&&staff()&&c.status==='active'?act('Tarifwechsel','switch',id):''}${c.status==='active'?act('Kündigen','cancel',id):''}${act('Widerrufen','revoke',id,'danger sm')}`:''}</div>
 ${modules.vertrag.contract(s,c)}<h3>Verlauf</h3>${s.docs.filter(x=>x.contract_id===c.id).map(x=>act(day(x.created)+' · '+E(x.kind),'doc',x.id)).join('')||none('Beispielbestand ohne frühere Dokumente.')}</div>`)
}

function portal(){
 return `<div class="stack"><div class="hero">${gymMark}<div class="copy stack"><h2>Hallo, ${E(name(uid()).split(' ')[0])}!</h2><p>Deine Mitgliedschaft in ${E(s.brand?.label||s.ctx.site)}</p><div class="row"><button id="member-app" class="primary" data-act="mobileApp">App-Vorschau ${I('chev')}</button>${act('Geräte koppeln','devices')}${route('shop','Tarif buchen')}${act('Service fragen','task')}</div></div></div>
 ${modules.access.portal(s)}${card('Meine Verträge',agreements(s.contracts))}${modules.finance.portal(s)}${card('Trainingspläne',journal(uid(),'plans'))}</div>`
}
// Ein erneuter Klick nach fehlender Antwort bleibt derselbe Auftrag, solange
// dieselbe Kursfassung angezeigt wird. Eine neue Ansicht braucht neue Absichten.
const courseOrders=new WeakMap();
function participation(action,id){
 const [courseId,mid]=id.split('-').map(Number);
 const course=s.courses.find(c=>c.id===courseId);
 const stamp=seq,session=token(),loc=site(),personal=own();
 const valid=()=>stamp===seq&&session===token()&&loc===site()&&page==='courses';
 if(!course||course.site!==loc||!Number.isSafeInteger(course.revision)){
  toast('Bitte den Kursplan mit der aktuellen Programmversion neu laden.',true);return
 }
 const intent=action==='unbook'?'cancel':course.booked>=course.capacity?'wait':'book';
 const title={book:'Platz buchen',wait:'Auf die Warteliste',cancel:'Absagen'}[intent];
 async function submit(memberId){
  if(!valid())return;
  const command=personal?'member.booking':'studio.'+action;
  const data={id:course.id,revision:course.revision,intent};
  if(personal)data.version=1;
  else{
   data.member_id=memberId;
   if(intent==='cancel'){
    const entry=course.bookings.find(b=>b.member_id===memberId);
    if(!entry?.booking_id)return refresh();
    data.booking_id=entry.booking_id
   }
  }
  if(!courseOrders.has(course))courseOrders.set(course,new Map());
  const orders=courseOrders.get(course),target=intent+'-'+memberId;
  if(!orders.has(target))orders.set(target,key());
  data.request_id=orders.get(target);
  const form=$('edit');
  const current=()=>valid()&&form===$('edit');
  let result;
  try{result=await call(command,data,current)}
  catch(error){
   if(!current())return;
   if(error.uncertain){
    ui.issue({error:'Die Bestätigung fehlt. Dieselbe Auswahl erneut senden oder den Kursplan aktualisieren.'});
    return
   }
   if(error.status!==400&&error.status!==409)throw error;
   close();
   if(await refresh())ui.issue({error:error.message});
   return
  }
  if(!current())return;
  close();
  if(await refresh())toast(result.duplicate?'Auftrag bereits bestätigt. Der aktuelle Kursplan ist geladen.':
    {book:'Kursplatz gebucht.',wait:'Auf der Warteliste eingetragen.',cancel:'Teilnahme abgesagt.'}[intent])
 }
 if(personal||intent==='cancel')return submit(personal?uid():mid);
 return editor('Teilnahme eintragen',select('Mitglied','member_id',mopts()),title,d=>submit(Number(d.member_id)))
}
function courses(){
 return `<div class="stack"><div class="row between"><p class="muted">Bei voller Belegung rückst du nach einer Absage automatisch nach.</p>${staff()?plus('Termin anlegen','course'):''}</div><div class="grid two">${s.courses.map(c=>{
 const future=c.starts>s.today+'T'+s.clock;
 return card(E(c.title),`<p data-course="${c.id}">${day(c.starts)} · ${c.starts.slice(11)} Uhr · ${E(c.coach)}</p><p>${Math.min(c.booked,c.capacity)} von ${c.capacity} Plätzen belegt · ${Math.max(0,c.booked-c.capacity)} auf der Warteliste</p>
 ${own()?(c.position?badge(c.position>c.capacity?'Warteplatz '+(c.position-c.capacity):'Gebucht','good'):''):c.bookings.map((b,i)=>`<div class="row between">${member(b.member_id)}${badge(i<c.capacity?'Gebucht':'Warteliste')}${future?act('Absagen','unbook',c.id+'-'+b.member_id):''}</div>`).join('')}
 ${future?(c.position?act('Absagen','unbook',c.id+'-'+uid()):act(c.booked>=c.capacity?'Auf die Warteliste':'Platz buchen','book',c.id,'primary')):badge('Beendet')}`,badge(c.kind))
 }).join('')||none('Noch keine Termine.')}</div></div>`
}
function facilityNow(){
 if(!s.facility)return '';
 const p=s.facility.profile;
 return `<section class="facilityNow"><div><strong>${E(p.label)}</strong> · ${p.unstaffed?'Ohne Personal':'Besetzter Empfang'}
 <small>${p.unstaffed?'Fernmeldungen und offene Aufgaben prüfen.':'Schichtübergabe und Aufgaben vor Ort prüfen.'}</small></div>
 <div class="row">${p.unstaffed&&s.incidents?route('incidents','Zutrittsfälle'):route('tasks','Aufgaben')}${route('settings','Standort einrichten')}</div></section>`
}
// Die Betreibermarke bleibt vom technischen Produktnamen und der Standortkennung getrennt.
function brandEditor(){
 if(!s.brand||!s.facility)return '';
 const b=s.brand;
 return `<form id="brand-editor" class="card stack">
   <div class="row between"><h2>Betreiber & Marke</h2>${badge('Version '+b.revision)}</div>
   <div class="brand-grid">
    <div class="brand-live">
     <small>Vorschau · ${E(b.label)}</small>
     <div id="brand-visual" aria-hidden="true"></div>
     <strong id="brand-caption"></strong><span id="brand-operator"></span>
    </div>
    <div class="brand-inputs">
     <label>Markenname<input name="displayName" required maxlength="40" value="${E(b.name)}" autocomplete="off"></label>
     <label>Betreiberfirma · optional<input name="company" maxlength="60" value="${E(b.operator)}" placeholder="z. B. Musterbetrieb" autocomplete="off"></label>
     <label>Akzentfarbe<span class="brand-colour"><input type="color" name="accent" value="${E(b.accent)}"><output id="brand-colour"></output></span></label>
     <div class="row"><button type="button" class="sm" id="brand-upload">Logo auswählen</button>
     <button type="button" class="sm" id="brand-remove">Logo entfernen</button></div>
     <span hidden><input type="file" id="brand-logo" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"></span>
     <small>PNG, JPG oder WebP bis 5 MiB. Das Logo wird lokal auf 96 × 96 Pixel eingepasst.</small>
    </div>
   </div>
   <small>Gilt für ${E(b.label)}. Nach dem Speichern ist der Auftritt für das Team und angemeldete Mitglieder sichtbar. Die Spielwelt übernimmt ihn im aktuellen Verbund. ShapeMyGym bleibt die Software. Den Standortnamen oben im Standortprofil ändern.</small>
   <div class="row"><button type="submit" class="primary">Marke speichern</button>
    <button type="button" class="sm" id="brand-load">Marke einlesen</button>
    <button type="button" class="sm" id="brand-export">Gespeicherte Marke exportieren</button>
    <button type="button" class="sm ghost" id="brand-default">ShapeMyGym als Vorlage</button>
    <span hidden><input type="file" id="brand-file" accept=".json,application/json"></span>
   </div>
   <output id="brand-status" aria-live="polite"></output>
 </form>`
}
async function brandRaster(file){
 if(!file.size||file.size>5*1024*1024)throw Error('Eine Bilddatei bis 5 MiB wählen.');
 const bytes=new Uint8Array(await file.slice(0,12).arrayBuffer());
 const has=(at,...expected)=>expected.every((n,i)=>bytes[at+i]===n);
 const kind=has(0,137,80,78,71,13,10,26,10)?'png':has(0,255,216,255)?'jpeg':
    has(0,82,73,70,70)&&has(8,87,69,66,80)?'webp':'';
 if(!kind)throw Error('Logo als PNG, JPG oder WebP auswählen.');
 // Kein Fremd-HTML, Dateiname oder eingebettete Metadaten im Markenprofil.
 const image=await new Promise((ok,fail)=>{
   const reader=new FileReader(),img=new Image();
   img.onload=()=>ok(img);
   reader.onerror=img.onerror=()=>fail(Error('Das Logo konnte nicht gelesen werden.'));
   reader.onload=()=>{img.src=reader.result};
   reader.readAsDataURL(file.slice(0,file.size,'image/'+kind));
 });
 const w=image.naturalWidth,h=image.naturalHeight;
 if(!w||!h||Math.max(w,h)>4096)throw Error('Ein Bild mit höchstens 4096 Pixeln je Seite wählen.');
 const side=96,canvas=document.createElement('canvas'),scale=side/Math.max(w,h);
 canvas.width=canvas.height=side;
 const paint=canvas.getContext('2d');
 paint.imageSmoothingQuality='high';
 paint.drawImage(image,(side-w*scale)/2,(side-h*scale)/2,w*scale,h*scale);
 const rgba=paint.getImageData(0,0,side,side).data;
 let binary='',visible=false;
 for(let i=0;i<rgba.length;i++){binary+=String.fromCharCode(rgba[i]);if(i%4===3&&rgba[i])visible=true}
 if(!visible)throw Error('Das Logo ist vollständig transparent.');
 return btoa(binary)
}
function bindBrand(){
 const f=$('brand-editor');
 if(!f)return;
 const b=s.brand,valid=()=>f.isConnected&&b.site===site(),fields=f.elements;
 const {label,revision,...saved}=b,info=$('brand-status');
 let logo=b.logo,painting=null,sending=false;
 const update=()=>{
    if(!valid())return;
    if(painting!==logo){
      $('brand-visual').innerHTML=window.gymMark(logo);
      painting=logo;
    }
    $('brand-caption').textContent=fields.displayName.value.trim()||'Markenname';
    $('brand-operator').textContent=fields.company.value.trim();
    const colour=fields.accent.value.toUpperCase();
    f.style.setProperty('--studio-accent',colour);
    $('brand-colour').textContent=colour;
    $('brand-remove').disabled=!logo||sending;
 };
 const busy=active=>{
   sending=active;
   for(const el of f.querySelectorAll('button,input'))el.disabled=active;
   update()
 };
 function populate(profile){
   logo=profile.logo;
   fields.displayName.value=profile.name;
   fields.company.value=profile.operator;
   fields.accent.value=profile.accent;
   update();
   info.textContent='Vorschau geladen. Mit „Marke speichern“ übernehmen.'
 }
 f.oninput=update;
 $('brand-default').onclick=()=>populate({logo:'',name:'ShapeMyGym',operator:'',accent:'#18675F'});
 $('brand-remove').onclick=()=>{logo='';update();info.textContent='Logo aus der Vorschau entfernt.'};
 $('brand-export').onclick=()=>download('ShapeMyGym-Marke-'+b.site+'.json',JSON.stringify(saved,null,2),'application/json');
 $('brand-load').onclick=()=>$('brand-file').click();
 $('brand-upload').onclick=()=>$('brand-logo').click();
 for(const id of ['brand-file','brand-logo']){
   const file=$(id);
   file.onchange=async()=>{
      const item=file.files[0];file.value='';
      if(!item||!valid()||sending)return;
      busy(true);
      try{
        if(id==='brand-logo'){
          const raster=await brandRaster(item);
          if(!valid())return;
          logo=raster;info.textContent='Logo vorbereitet. Zum Übernehmen die Marke speichern.';
        }else{
          if(item.size>56*1024)throw Error('Eine Markendatei mit höchstens 56 KiB wählen.');
          const raw=await item.arrayBuffer();
          if(!valid())return;
          let source;
          try{source=new TextDecoder('utf-8',{fatal:true}).decode(raw)}
          catch{throw Error('Die Markendatei muss UTF-8 verwenden.')}
          const {profile}=await call('studio.brandPreview',{source});
          if(valid())populate(profile)
        }
      }catch(err){
        if(valid())info.textContent=err.message||'Die Datei konnte nicht gelesen werden.';
      }finally{if(valid())busy(false)}
   };
 }
 f.onsubmit=async ev=>{
   ev.preventDefault();if(!valid()||sending)return;
   const profile={...saved,logo,name:fields.displayName.value.trim(),operator:fields.company.value.trim(),accent:fields.accent.value.toUpperCase()};
   busy(true);
   try{
      await call('studio.brandSet',{request_id:key(),revision,confirmed:true,profile});
      if(!valid())return;
      await refresh();toast('Marke für '+b.label+' gespeichert.')
   }catch(err){if(valid())ui.caught(err)}finally{if(valid())busy(false)}
 };
 update()
}
function settings(){
 return `<div class="stack">${standort322.view(s,field)}${brandEditor()}${card('Lokale Benutzer',table(['Login','Rolle','Status',''],s.users.map(u=>`<tr><td>${E(u.login)} ${u.demo?badge('Demo'):''}</td><td>${roles[u.role]} · ${u.site==='*'?'Alle Standorte':E(s.siteLabels?.[u.site]||u.site)}</td><td>${badge(u.enabled?'Aktiv':'Gesperrt',u.enabled?'good':'warn')}</td><td>${!u.demo&&u.login!==s.ctx.user?act(u.enabled?'Sperren':'Aktivieren','toggle_user',u.login):''}</td></tr>`)),plus('Benutzer','user'))}
 <div class="grid two">${s.server?card('Datensicherung','<p class="muted">Die Leitung verwaltet die Sicherung beider Studios im Serverstatus.</p>',route('server','Zum Serverstatus')):card('Datensicherung',(s.simulator?'<p class="muted">Spielwelt, Verwaltung und Testpartner beider Standorte zusammen unter daten/Labor3/Sicherungen speichern.</p>':'<p class="muted">Beide Standorte mit Konten und Testbelegen als geprüfte SQLite-Datei unter daten/Sicherungen speichern.</p>')+act('Sicherung erstellen','backup'))}
 ${card('Datenübernahme','<p class="muted">Mitglieder aus einer CSV-Datei mit Semikolon übernehmen. Verträge und Mandate werden dabei nicht übertragen.</p><div class="row">'+act('Beispiel','sample')+act('Import prüfen','import')+act('Export','export')+'</div>')}</div>
 ${card('Technische Diagnose','<p class="muted">Support-ID suchen und technische Ereignisse lokal speichern. Der Bericht enthält keine Mitglieder- oder Zahlungsdaten.</p>',act('Diagnose öffnen','diagnostics','','primary'))}
 ${card('Geschäftsverlauf',table(['Zeit','Konto','Ereignis','Details'],s.log.map(l=>`<tr><td>${day(l.created)} · ${time(l.created)}</td><td>${E(l.actor)}</td><td>${E(l.action)}</td><td>${E(l.detail)}</td></tr>`)))}</div>`
}
function buy(mid='',tid='',previous){
 const many=s.tariffs.filter(t=>t.enabled&&(!previous||['monthly','flex','u18'].includes(t.kind)));
 if(!many.length||!s.members.length)return toast('Zuerst ein Mitglied und einen Tarif anlegen.',true);
 const id=key();
 const html=(previous?'':select('Mitglied','member_id',mopts(mid||uid())))+
   select('Tarif','tariff_id',many.map(t=>`<option value="${t.id}" ${t.id===+tid?'selected':''}>${E(t.name)} · ${price(t)}</option>`).join(''))+
   (previous?'<p class="muted full">Der bisherige Vertrag endet zum frühesten Testtermin. Der Anschlussvertrag beginnt am Folgetag.</p>':field('Vertragsbeginn','start','date',s.today,`min="${s.today}" required`))+
   field('Vertragspartner (optional)','holder','text','','maxlength="100" placeholder="Mitglied oder U18-Vertretung"')+
   field('Zahlende Person (optional)','payer','text','','maxlength="100" placeholder="Wie Vertragspartner"')+
   field('Gutschein für Karte (optional)','coupon','text','','maxlength="32"')+
   '<div class="notice full" id="calc"></div><div id="under" class="full">'+checked('guardian','Der gesetzliche Vertreter bestätigt den Abschluss.',false)+'</div><p class="muted full">'+E(s.terms)+'</p>'+checked('confirm','Ich bestätige die angezeigten Testbedingungen.');
 editor(previous?'Tarifwechsel':'Testvertrag abschließen',html,previous?'Wechsel vormerken':'Verbindlich im Test buchen',async d=>{
  const r=await call(previous?'studio.switch':'studio.contract',{...d,id:previous?.id,request_id:id});close();await refresh();
  dialog('Vertrag angelegt',`<div class="stack"><div class="notice">V-${ref(r.id)} · Der Vertrag wurde gespeichert.</div><p>${r.invoice_id?'Der Erstbeitrag steht zur Zahlung bereit.':'Für diesen Vertrag ist kein Erstbeitrag offen.'}</p><div class="row">${r.invoice_id&&(admin()||own())?route(own()?'portal':'finance','Zum Beitragskonto','primary'):''}${act('Vertragsdetails','details',r.id)}</div></div>`)
 });
 const t=$('edit').elements.tariff_id;
 t.onchange=()=>{const v=many.find(x=>x.id===+t.value);$('under').hidden=v.kind!=='u18';
 $('calc').textContent=`${price(v)} · Startgebühr ${money(v.fee)} · Zunächst ${money(v.price+v.fee)} vor Gutschein. Zutritt ${v.open_from}–${v.open_to} Uhr. ${v.months?v.months+' Monat(e) Laufzeit bzw. Gültigkeit.':v.kind==='week'?'7 Tage ab Beginn.':'Freigabe je Besuch.'}`};t.onchange()
}
async function action(a,id){
 const c=s.contracts.find(x=>x.id===+id),m=s.members.find(x=>x.id===+id);
 const save=(op,add={})=>d=>run(op,{...d,...add});
 const note='<label class="full">Text<textarea name="body" maxlength="2000" required></textarea></label>';
 if(a==='member'&&m)return modules.vertrag.edit(s,m);
 if(a==='vertrag319')return modules.vertrag.open(s,+id);
 if(staff()&&['pause','cancel'].includes(a))return modules.vertrag.schedule(s,c,a);
 switch(a){
 case 'member':return editor(m?'Mitglied bearbeiten':'Mitglied anlegen',
 field('Name','name','text',m?.name)+field('E-Mail','email','email',m?.email)+field('Geburtstag','birth','date',m?.birth,'')+field('Gesetzlicher Vertreter','guardian','text',m?.guardian,''),
 'Speichern',async d=>{let r=await run('member',{...d,id});detail(r.id)});
 case 'pick':return buy('',id);
 case 'altfaelle':return modules.altfaelle.open();
 case 'contract':return buy(id);
 case 'details':return contractDetail(id);
 case 'bill':return modules.finance.invoice(s,+id);
 case 'scan_event':{
 const ev=s.access.events.find(ev=>ev.id===+id);
 if(ev)dialog('Vorgang #'+ev.id,`<div class="stack"><h3>${E(name(ev.member_id))} · V-${ref(ev.contract_id)}</h3><p>${day(ev.day)} · ${time(ev.created)} · ${E(ev.reader)}</p><div class="notice">${E(ev.reason)}</div><p>${ev.decision==='granted'?'Freigabe erteilt':'Keine Freigabe'} · ${ev.door==='opened'?'Öffnung simuliert':'Keine bestätigte Öffnung'}${ev.pending?' · Prüfung ausstehend':''}</p>${route('access','Zum Leser')}</div>`);return}
 case 'switch':return buy('',0,c);
 case 'task':return editor(own()?'Serviceanfrage':'Neue Aufgabe',field('Anliegen','title')+(own()?'':field('Fällig am','due','date',s.today)+select('Mitglied','member_id','<option value="0">Allgemein</option>'+mopts())),own()?'Lokal vormerken':'Anlegen',d=>run('task',{...d,member_id:+d.member_id||null}));
 case 'task_claim':case 'task_toggle':{
  const current=page==='tasks'?modules.aufgaben321.current(+id):s.tasks.find(t=>t.id===+id);
  if(!current?.version319||current.site!==site())return refresh();
  const stamp=seq,session=token();
  await call('studio.'+a,{id,revision:current.version319});
  if(stamp===seq&&session===token()){await refresh();toast('Gespeichert.')}
  return
 }
 case 'toggle_tariff':case 'convert':return run(a,{id});
 case 'toggle_user':return run(a,{login:id});
 case 'note':case 'plan':return editor(a==='note'?'Interne Notiz':'Trainingsplan',note,'Speichern',async d=>{await run(a,{...d,member_id:id});detail(id)});
 case 'lead':return editor('Probetraining',field('Name','name')+field('E-Mail','email','email')+field('Termin','day','date',s.today)+checked('consent','Einwilligung zur Kontaktaufnahme liegt vor',false),'Eintragen',save('lead'));
 case 'tariff':return editor('Neue Tarifversion',field('Bezeichnung','name')+select('Vorlage','kind',options({monthly:'12 Monate',u18:'U18',flex:'Flex',day:'Tageskarte',week:'Wochenkarte',ten:'10er-Karte',epassi:'Epassi',wellpass:'Wellpass'}))+field('Preis in Euro','price','number','','min="0" step="0.01" required')+field('Startgebühr in Euro','fee','number','0','min="0" step="0.01" required')+field('Zutritt ab','open_from','text','06:00')+field('Zutritt bis','open_to','text','22:00')+'<p class="full muted">Bestehende Verträge behalten Preis, Zeitfenster und ursprüngliche Vorlage.</p>','Tarif anlegen',d=>run('tariff',{...d,fee:Math.round(d.fee*100),price:Math.round(d.price*100)}));
 case 'coupon':return editor('Gutschein anlegen',field('Code','code')+field('Wert in Euro','amount','number','','min="0.01" step="0.01" required')+field('Gültig bis','expires','date'),'Erstellen',d=>run('coupon',{...d,cents:Math.round(d.amount*100)}));
 case 'doc':{const v=s.docs.find(x=>x.id===+id);return dialog(v.kind+' · V-'+ref(v.contract_id),`<div class="stack"><p class="small muted">${day(v.created)} · ${time(v.created)} Uhr</p><p class="pre">${E(v.body)}</p>${act('Drucken / PDF','print')}</div>`)}
 case 'print':return window.print();
 case 'pause':return editor(own()?'Ruhezeit anfragen':'Vertrag pausieren',field('Von','from','date')+field('Bis einschließlich','to','date'),own()?'Anfragen':'Bestätigen',d=>own()?run('task',{title:'Ruhezeit V-'+id+' · '+d.from+' bis '+d.to}):run('change',{...d,id,action:a}));
 case 'cancel':return editor('Vertrag kündigen',field('Optionales Enddatum','end','date','','')+'<p class="muted">Ohne Angabe gilt der frühestmögliche Termin der hinterlegten Testregel.</p>'+checked('confirm','Ich bestätige die Testkündigung.'),'Kündigung bestätigen',save('change',{id,action:a}));
 case 'revoke':return editor('Vertrag widerrufen','<p class="notice warn full">Das Testrecht erlischt sofort. Bereits gezahlte Beträge werden zur Erstattungsprüfung markiert.</p>'+checked('confirm','Diesen Testvertrag widerrufen.'),'Widerruf bestätigen',save('change',{id,action:a}));
 case 'course':return editor('Neuer Termin',field('Titel','title')+field('Trainer/in','coach')+field('Beginn','starts','datetime-local')+field('Plätze','capacity','number','8')+select('Format','kind',options({Kurs:'Kurs',Einzeltermin:'Einzeltermin'})),'Eintragen',save('course'));
 case 'book':case 'unbook':return participation(a,id);
 case 'user':return editor('Lokales Konto anlegen',field('Anmeldename','login')+field('Kennwort · mind. 10 Zeichen','password','password')+select('Rolle','role',options(roles))+select('Nur für Mitgliederkonten','member_id','<option value="-1">Kein Mitglied</option>'+mopts())+checked('confirm','Studioleitung erhält Zugriff auf beide Standorte. Alle anderen Rollen gelten nur für '+s.ctx.site+'.'),'Konto anlegen',save('user'));
 case 'password':return editor('Kennwort ändern',field('Aktuell','old','password')+field('Neu · mind. 10 Zeichen','password','password'),'Ändern',async d=>{await call('studio.password',d);await action('logout');toast('Kennwort geändert. Bitte neu anmelden.')});
 case 'diagnostics':return ui.diagnostics();
 case 'backup':{let r=await call('backup');dialog('Sicherung erstellt','<div class="notice">'+(s.simulator?'daten/Labor3/Sicherungen/':'daten/Sicherungen/')+E(r.name)+'</div>');return}
 case 'sample':return download('Beispiel.csv','Name;E-Mail;Geburtstag;Vertreter\r\nToni Test;test@example.invalid;1990-01-02;\r\n');
 case 'export':{
 const val=v=>'"'+(/^[=+@\-\t\r]/.test(v)?"'":'')+String(v).split('"').join('""')+'"';
 return download('Mitglieder-'+s.ctx.site+'.csv','\ufeffName;E-Mail;Geburtstag;Vertreter\r\n'+s.members.map(m=>[m.name,m.email,m.birth,m.guardian].map(val).join(';')).join('\r\n'))}
 case 'import':{
 let commit;editor('Mitglieder übernehmen','<label class="full">CSV-Datei in UTF-8<input id="csvfile" type="file" accept=".csv" required></label><p class="muted full" id="preview">Kopfzeile · Name;E-Mail;Geburtstag;Vertreter</p>','Vorschau',async()=>{
 const source=$('csvfile'), file=source.files[0];
 const csv=await ui.readCSV(source,700000);if(csv===null||!source.isConnected||source.files[0]!==file)return;
 if(commit)return run('import',{csv,commit},'Mitglieder übernommen.');
 const r=await call('studio.import',{csv});if(!source.isConnected||source.files[0]!==file)return;$('preview').textContent=r.count+' neue Mitglieder, '+r.duplicates+' Duplikate. Diese werden übersprungen.';if(r.count){commit=r.checksum;$('edit').querySelector('[type=submit]').textContent='Jetzt übernehmen'}
 });$('csvfile').onchange=()=>{commit=null;$('edit').querySelector('[type=submit]').textContent='Vorschau';$('preview').textContent='Bereit zur Prüfung.'};return}
 case 'devices':if(own())await window.devicePanel();return;
 case 'mobileApp':if(own())location.assign('/mitglied');return;
 case 'logout':++seq;modules.aufgaben321.pause(true);await call('logout');auth('','Nord');close();page='';location.reload();return;
 case 'menu':toggleNav(!$('navigation').classList.contains('show'));return;
 case 'refresh':return refresh();
 }
}
function draw(){
 const r=s.ctx.role,links=nav(r);if(!links.includes(page))page=links[0];s.page=page;
 labels.incidents=own()?'Testpostfach':'Zutrittsfälle';
 const currentCases=modules.incidents.count(s);
 const module=modules[page==='partners'?'access':page];
 const views={home,members:people,contracts:agreementsPage,portal,courses,shop:tariffs,docs:()=>card('Unterlagen',documents(uid())),settings,tasks:()=>card('Aufgabenliste',modules.aufgaben321.render(),plus('Aufgabe','task'))};
 const content=module?module.render(s):views[page]();
 const menuLinks=links.map(p=>{
  const group=p==='access'&&r!=='tech'?'Betrieb':p==='ai'?'Verwaltung':'';
  return `${group?`<div class="label">${group}</div>`:''}
  <button data-go="${p}" ${page===p?'class="active" aria-current="page"':''}>
   ${p==='leitung'?'<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 21V10h7v11 M10 21V3h10v18 M2 21h20 M14 7h2 M14 11h2 M14 15h2 M6 14h1"/></svg>':I(p==='portal'?'home':p==='docs'?'contracts':p==='remote'?'incidents':p==='server'?'settings':p)}${labels[p]}
   ${p==='tasks'?`<span class="counter" ${openTasks()?'':'hidden'}>${openTasks()}</span>`:''}
   ${p==='remote'&&s.remote.open?`<span class="counter">${s.remote.open}</span>`:''}
   ${p==='incidents'&&currentCases?`<span class="counter">${currentCases}</span>`:''}
  </button>`;
 }).join('');
 const barActions=page==='home'?`<button data-go="ai" class="ask">${I('ai')} KI fragen</button>`:'';
 $('root').innerHTML=`<div class="frame"><aside class="rail" id="navigation">
  <div class="row between">${window.gymBrand(s.brand)}<button type="button" class="mobile" data-act="menu" aria-label="Menü schließen">×</button></div>
  <nav aria-label="Hauptmenü">${menuLinks}</nav>
  <footer>${!s.ctx.demo?act('Kennwort ändern','password'):''}${act(I('logout')+' Abmelden','logout')}<small>ShapeMyGym · ${s.server315?'Server 3.27.0 · Manager 0.26.0':buildText(s.simulator)}</small></footer>
 </aside>
 <div class="work"><div class="bar row between">
  <div class="row"><button class="ghost mobile" aria-label="Menü" data-act="menu" aria-controls="navigation" aria-expanded="false">${I('menu')}</button>
   <div class="site-picker">${pin}<select aria-label="Standort" id="location" ${s.sites.length===1?'disabled':''}>${s.sites.map(o=>`<option value="${E(o)}" ${o===s.ctx.site?'selected':''}>${E(s.siteLabels?.[o]||(o===s.ctx.site?s.brand?.label||o:o))}</option>`).join('')}</select>${s.sites.length>1?I('chev'):''}</div>
   ${badge(s.server315?'Server 3.27.0 · Lokaler Test':s.partnerProfile?(s.partnerProfile.mode==='sandbox'?'Anbietertest · HTTPS':'Partner lokal'):linked()?'Verbund · '+connection.slot:s.simulator?'Spielstand':s.mode==='demo'?'Demodaten':'Testbestand','warn')}
  </div>
  <div class="row user"><button class="ghost sm" data-act="refresh" title="Aktualisieren" aria-label="Aktualisieren">${I('refresh')}</button>
   <div class="avatar">${initial(s.ctx.user)}</div><div class="bar-name"><strong>${E(s.ctx.user)}</strong><p class="small muted">${roles[r]}</p></div>
   <button class="ghost sm" title="Abmelden" aria-label="Abmelden" data-act="logout">${I('logout')}</button>
  </div></div>
  <div class="canvas"><div class="page-head row between"><div><h1>${labels[page]}</h1><p>${longDay(s.today)} · ${s.clock} Uhr${s.simClock?.enabled?' · Spieltag '+s.simClock.day+(s.simClock.running?' · läuft':' · pausiert'):''}</p></div>${barActions}</div>
  ${s.server315?`<div class="notice" style="margin-bottom:16px">Lokaler Serverversuch · Nur Testdaten, simulierte Partner und Türen.</div>`:s.partnerProfile?`<div class="notice ${s.partnerProfile.mode==='sandbox'?'warn':''}" style="margin-bottom:16px"><strong>${s.partnerProfile.mode==='sandbox'?'Externe Testsysteme':'Lokale Partnersimulation'}</strong> · ${s.partnerProfile.mollie?'Mollie':'Zahlung deaktiviert'} · ${s.partnerProfile.wellpass?'Wellpass':'Wellpass deaktiviert'}${s.partnerProfile.aggregator?' · Magicline-Testformat':''}<br><small>${s.partnerProfile.mode==='sandbox'?'Nur freigegebene Testdaten. Einzelne Aufträge gehen per HTTPS an die Anbieter.':'Eigener Testbestand und lokale Dienste. Keine externe Verbindung zu Partnern.'} Keine echte Türöffnung.</small></div>`:''}
  <div id="view" data-page="${page}">${content}</div></div>
 </div></div>`;
 window.gymTheme($('root').firstElementChild,s.brand);
 document.title=labels[page]+' · '+(s.brand?.name||'ShapeMyGym');
 if(s.simulator&&admin()){
    const btn=document.createElement('button');btn.className='sm';btn.textContent='Spielwelt';
    const target=linked()?connection.peer:'/spiel#'+sessionStorage.getItem('launch');
    btn.title=linked()?'Simulator '+connection.simulatorVersion+' · Spielstand '+connection.slot:'Spielwelt öffnen';
    btn.onclick=()=>window.open(target+'~'+s.ctx.site,'_blank','noopener');
    $('location').closest('.site-picker').after(btn)
 }
 $('location').onchange=e=>{close();auth(token(),e.target.value);refresh()};
 if($('find'))$('find').oninput=e=>$('matches').innerHTML=memberRows(e.target.value);
 if(page==='settings'&&s.facility){standort322.bind(s,key);bindBrand()}
 if(module)module.bind(s);
 if(page==='tasks')modules.aufgaben321.bind(s,tasks);
 if(page==='portal'){modules.finance.bind(s);modules.access.bind(s)}
}
window.fitRefresh=async(beforeDraw=()=>true)=>{
 const stamp=++seq,session=token(),loc=site();
 const changed=s&&s.ctx.site!==loc;
 modules.aufgaben321.pause(changed||page!=='tasks');
 if(changed&&$('view'))$('view').textContent='Standort wird geladen …';
 if($('aufgaben321'))$('aufgaben321').inert=true;
 const financeView=modules.finance.request(page,loc,session,changed?null:s?.simClock?.invoice);
 const valid=()=>stamp===seq&&session===token()&&loc===site()&&beforeDraw();
 let data;
 try{data=await call('state',{taskView:'summary',financeView},valid)}
 catch(e){if(valid())throw e;return}
 if(!valid()||data.ctx.site!==loc)return;
 s=data;
 if(s.simulator&&sessionStorage.getItem('simView')==='faelle'){
  sessionStorage.removeItem('simView');page='incidents'
 }
 if(s.simulator&&nav(s.ctx.role).includes('operations')&&modules.operations.open(sessionStorage.getItem('simView'))){
  sessionStorage.removeItem('simView');page='operations'
 }
 draw();
 return true
};
window.fitGo=async p=>{if(!nav(s.ctx.role).includes(p))return;close();page=p;window.scrollTo(0,0);await refresh()};
// Auf schmalen Bildschirmen erhält jede Tabellenzelle ihre Spaltenüberschrift.
// Der native Tabellenkopf bleibt für assistive Technik im Dokument.
function labelTables(node){
 for(const table of node.querySelectorAll('.table-wrap table:not([data-responsive])')){
  if(!table.tHead?.rows.length)continue;
  const labels=Array.from(table.tHead.rows[0].cells,cell=>cell.textContent.trim());
  for(const body of table.tBodies)for(const row of body.rows)for(const cell of row.cells){
   cell.dataset.label=labels[cell.cellIndex]||'';
  }
  table.dataset.responsive='';
 }
}
for(const node of [$('root'),$('modal')]){
 new MutationObserver(()=>labelTables(node)).observe(node,{childList:true,subtree:true});
}
function toggleNav(open){
 const panel=$('navigation'),trigger=document.querySelector('.bar [data-act="menu"]');
 if(!panel||!trigger)return;
 panel.classList.toggle('show',open);
 trigger.setAttribute('aria-expanded',String(open));
 if(open)panel.querySelector('[aria-current]')?.focus();
 else trigger.focus({preventScroll:true});
}
window.addEventListener('resize',()=>{
 if(window.innerWidth>860&&$('navigation')?.classList.contains('show'))toggleNav(false);
});
document.addEventListener('keydown',e=>{
 if(!$('navigation')?.classList.contains('show')||$('modal').open)return;
 if(e.key==='Escape')toggleNav(false);
 if(e.key==='Tab'&&matchMedia('(max-width:860px)').matches){
  const buttons=$('navigation').querySelectorAll('button');
  const first=buttons[0],last=buttons[buttons.length-1];
  if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
  if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
 }
});
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');
 if($('navigation')?.classList.contains('show')&&!$('modal').open){
  if(!e.target.closest('.rail')){toggleNav(false);return}
  if(b&&b.dataset.act!=='menu')toggleNav(false);
 }
 if(!b)return;
 if(b.hasAttribute('data-close'))return close();
 if(b.dataset.go)return go(b.dataset.go);
 if(b.dataset.member)return detail(b.dataset.member);
 if(b.dataset.aiMember)return modules.ai.member(+b.dataset.aiMember,s);
 if(b.dataset.act)try{await action(b.dataset.act,b.dataset.id||'')}catch(err){ui.caught(err)}
});
async function start(){
 connection=await call('link.status');
 if(connection.mode==='server'){
  $('root').textContent='Für die Spielwelt die Startadresse des Simulators öffnen. Die Verwaltung hat eine eigene Adresse im Startfenster des Managers.';
  return
 }
 if(linked()){
  const m=typeof connection.peer==='string'&&connection.peer.match(/^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})\/spiel#[-_A-Za-z0-9]{36}$/);
  if(!m||+m[1]>65535||connection.protocol!==1||!connection.online){
   $('root').textContent='Manager nicht verbunden. Startfenster prüfen und mit dem aktiven Simulator koppeln.';
   return
  }
 }
 return token()?refresh():login()
}
start().catch(err=>{document.querySelector('#root .boot')?.remove();ui.caught(err)});
})();
