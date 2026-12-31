/* Private Beitragsverwaltung. Das Konto bleibt serverseitig verbindlich. */
(()=>{
'use strict';
const {esc,money,day,badge,toast,call,refresh,go,form,download,dialog,close}=window.ui;
let tab='Belege', filter='alle', site='', focusBill=null, offset=0, holdOffset=0, session='', snapshot='';
function firstPage(){snapshot='';offset=holdOffset=0}
function validStand(p,previous){
 return typeof p.snapshot==='string'&&/^[a-f0-9]{64}$/.test(p.snapshot)&&typeof p.changed==='boolean'&&
  (p.changed?p.offset===0&&!p.holds?.offset:!previous||p.snapshot===previous)
}
function notice(p){
 return p?.changed?'<p class="notice warn" role="alert" data-fin-changed>Der Finanzstand hat sich geändert. Die Liste beginnt wieder auf Seite 1. Bitte prüfe die aktuellen Einträge und Summen.</p>':''
}
function request(page,loc,token,pilot){
 if(site!==loc||session!==token){
  if(session&&session!==token){tab='Belege';focusBill=null}
  site=loc;session=token;filter='alle';firstPage();
  if(focusBill?.site!==site)focusBill=null;
 }
 const kind=page==='finance'?({Belege:'bills',Zahlungen:'payments',Lastschrift:'mandates',Mahnwesen:'dunning'})[tab]||'summary':'summary';
 const query={kind,version:1};
 if(['payments','bills','dunning'].includes(kind))Object.assign(query,{offset,snapshot});
 else firstPage();
 if(kind==='bills')query.filter=filter;
 if(kind==='dunning'){
   if(focusBill)query.invoice=focusBill.id;else query.holdOffset=holdOffset;
   if(pilot)query.pilot=pilot;
 }
 return query
}
function pager(p,action='page'){
 if(!p||p.total<=p.limit)return '';
 return `<nav class="row between" aria-label="Seiten der Finanzliste">
   <button type="button" class="sm" data-fin="${action}" data-key="${p.offset-p.limit}" ${p.offset?'':'disabled'}>Zurück</button>
   <span aria-live="polite">${p.offset+1}–${Math.min(p.total,p.offset+p.limit)} von ${p.total}</span>
   <button type="button" class="sm" data-fin="${action}" data-key="${p.offset+p.limit}" ${p.offset+p.limit>=p.total?'disabled':''}>Weiter</button></nav>`
}
async function load(s,query,el){
 const token=ui.token(),loc=ui.site(),valid=()=>el.isConnected&&token===ui.token()&&loc===ui.site()&&loc===s.ctx.site;
 if(!valid())return;
 try{
  const result=await call('finanz.page',{version:1,...query},valid);
  if(!valid())return;
  const page=result.finance?.page;
  if(page?.version!==1||page.site!==loc||page.kind!==query.kind||!validStand(page,query.snapshot))throw Error('Finanzansicht prüfen');
  return {...s,...result}
 }catch(e){if(valid()){el.textContent='Abruf fehlgeschlagen. Bitte die Ansicht erneut öffnen.';ui.caught(e)}}
}
async function member(s,id,node,start=0,stand=''){
 node.innerHTML='<small aria-live="polite">Beiträge werden geladen …</small>';
 const data=await load(s,{kind:'member',member:id,offset:start,snapshot:stand},node.firstElementChild);
 if(!data)return;
 const f=data.finance;
 node.innerHTML='<h3>Belege und nächste Beiträge</h3>'+notice(f.page)+table(['Beleg','Fällig','Restbetrag',''],f.invoices.map(i=>
   `<tr><td>${number(i.id)}</td><td>${day(i.due)}</td><td>${money(i.open)}</td><td>${button('Ansehen','invoice',i.id)}</td></tr>`))+
   pager(f.page,'memberPage')+table(['Tarif','Geplant','Beitrag'],f.plan.map(i=>
   `<tr><td>${esc(i.tariff)}</td><td>${day(i.period)}</td><td>${money(i.amount)}</td></tr>`),'Keine künftigen Beiträge im Vorschauzeitraum.');
 connect(data,node);
 node.querySelectorAll('[data-fin=memberPage]').forEach(b=>b.onclick=()=>member(s,id,node,Number(b.dataset.key),f.page.snapshot))
}
const labels={cash:'Bar',transfer:'Überweisung',card:'Kreditkarte',paypal:'PayPal',sepa:'SEPA',pending:'In Bearbeitung',unknown:'Unklar',
  returned:'Zurückgegeben',refunded:'Erstattet',paid:'Bezahlt',failed:'Fehlgeschlagen'};
const berlinDay=new Intl.DateTimeFormat('de-DE',{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'Europe/Berlin'});
const invoices=(s)=>s.finance.invoices||[];
const empty=(msg)=>'<p class="muted">'+esc(msg)+'</p>';
const number=(id)=>'RE-'+String(id).padStart(5,'0');
const mem=(s,id)=>esc((s.members||[]).find(m=>m.id===id)?.name||('Mitglied '+id));
const button=(txt,act,id='',cls='sm')=>`<button type="button" class="${cls}" data-fin="${act}" data-key="${esc(id)}">${esc(txt)}</button>`;
function table(cols,data,no='Noch keine Einträge.'){
 return data.length?`<div class="table-wrap"><table><thead><tr>${cols.map(x=>'<th>'+esc(x)+'</th>').join('')}</tr></thead><tbody>${data.join('')}</tbody></table></div>`:empty(no);
}
const stat=(key,v,note)=>`<div class="stat"><span>${esc(key)}</span><strong>${v}</strong><small>${note}</small></div>`;
const status=i=>badge(i.status,i.review?'warn':i.dispute?'warn':i.status==='Bezahlt'?'good':i.status==='Überfällig'?'bad':'neutral');
const sandbox=s=>s.partnerProfile?.mode==='sandbox';
const partnerPay=s=>s.partnerProfile?.mollie===true&&(s.partnerProfile.mode==='local'||sandbox(s))&&['admin','finance'].includes(s.ctx.role);
function payHint(s){
 if(!s.partnerProfile)return 'Alle Zahlungen und Mahnungen sind lokal simuliert. Bitte keine Bankdaten angeben.';
 if(!partnerPay(s))return 'Testzahlungen sind in dieser Ansicht deaktiviert. Bitte wende dich an die Studioleitung.';
 if(sandbox(s))return 'Externer Anbietertest mit Mollie. Nur Testdaten verwenden. Nach dem Test-Checkout den Status unter Zahlungen abrufen.';
 return 'Lokaler Test mit dem simulierten Zahlungsdienst. Lege eine Zahlung an und wähle unter Zahlungen, wie der Testdienst antwortet.';
}
function bills(s,portal=false){
 const list=invoices(s).filter(i=>portal||filter==='alle'||(filter==='offen'?i.open>0:i.review||i.dispute||i.pending||i.hold));
 return `<section class="card stack"><div class="row between"><h2>${portal?'Meine Beiträge':'Rechnungen'}</h2>${portal?'':'<label>Ansicht <select id="fin-filter">'+['alle','offen','prüfen'].map((x,j)=>'<option value="'+x+'" '+(x===filter?'selected':'')+'>'+['Alle Belege','Offene Beträge','Klärungsfälle'][j]+'</option>').join('')+'</select></label>'}</div>`+
 table(['Beleg / Fälligkeit',portal?'Tarif':'Mitglied / Tarif','Betrag','Offen','Status','Aktion'],list.map(i=>
 `<tr><td><strong>${number(i.id)}</strong><br><span class="muted small">${day(i.due)}</span></td><td>${portal?'':mem(s,i.member_id)+'<br>'}<span class="small">${esc(i.tariff)}</span></td><td class="amount">${money(i.amount)}</td><td class="amount">${money(i.open)}</td><td>${status(i)}${i.hold?'<br>'+badge('Mahnstopp','warn'):''}</td><td>${button(i.open&&!i.dispute&&!i.pending&&!i.review&&(!s.partnerProfile||partnerPay(s))?'Bezahlen':'Details','invoice',i.id)}</td></tr>`),'Hier gibt es keine passenden Belege.')+
 `<p class="muted small">${payHint(s)}</p></section>`;
}
function mandates(s){
 const cards=(s.contracts||[]).filter(c=>['monthly','flex','u18'].includes(c.kind)&&c.status!=='revoked');
 return `<section class="card stack"><h2>SEPA-Mandate</h2>`+
 table(['Vertrag','Status','Mandatsreferenz','Aktion'],cards.map(c=>{
 const m=s.finance.mandates.find(a=>a.contract_id===c.id);
 const on=m&&!m.revoked;
 const eligible=['active','cancelled'].includes(c.status)&&(!c.end||s.finance.today<=c.end);
 const action=on?button('Widerrufen','revoke_mandate',c.id):eligible?button('Testmandat erteilen','mandate',c.id):'Vertrag beendet';
 return `<tr><td>${mem(s,c.member_id)} · #${c.id}<br><span class="muted small">${esc(c.tariff_name)}</span></td><td>${badge(on?'Aktiv':m?'Widerrufen':'Kein Mandat',on?'good':'neutral')}</td><td>${m?'TEST-'+m.id+' · '+berlinDay.format(new Date(m.created)):'—'}</td><td>${action}</td></tr>`
 }),'Keine privaten Abos vorhanden.')+
 '<p class="muted small">Für die Vorankündigung ist ein Testmandat schon vor Vertragsbeginn möglich. Nach Vertragsende bleibt der Widerruf möglich. Nach Rückgabe bleibt der automatische Wiederholungseinzug ausgesetzt.</p></section>';
}
function plan(s){
 return '<section class="card stack"><h2>Beitragsvorschau</h2><p class="muted small">Noch nicht erstellte Monatsbeiträge bis 95 Tage im Voraus. Bestehende Belege erscheinen unter Rechnungen.</p>'+
 table(['Fällig','Vertrag','Tarif','Betrag','SEPA'],s.finance.plan.map(a=>
 `<tr><td>${day(a.period)}</td><td>#${a.contract_id} · ${mem(s,a.member_id)}</td><td>${esc(a.tariff)}</td><td>${money(a.amount)}</td><td>${a.mandate?'Aktiv':'—'}</td></tr>`))+'</section>';
}
function checkoutLink(url){
 if(typeof url!=='string')return '';
 try{
  const u=new URL(url);
  if(u.protocol!=='https:'||u.port||u.username||u.password||!['www.mollie.com','checkout.mollie.com'].includes(u.hostname))return '';
  return `<a href="${esc(u.href)}" target="_blank" rel="noopener noreferrer">Zum Test-Checkout</a>`;
 }catch(_){return ''}
}
const activeAttempt=a=>['card','paypal'].includes(a.method)&&['pending','unknown'].includes(a.status);
function mandateDialog(s){
 const external=sandbox(s);
 const choices={valid:"Gültig",pending:"Noch offen",invalid:"Ungültig",other:"Andere Zahlart",missing:"Nicht gefunden",restricted:"Nur bei Anwesenheit"};
 const modal=dialog('SEPA-Mandat prüfen · '+s.ctx.site,`<form id="fin-mandate-check" class="stack">
  <p>Nur Statusabfrage. Keine Lastschrift, keine Änderung des Mandats.</p>
  ${external?`<div class="notice warn">Mollie-Testkonto. Keine Bankdaten eingeben.</div>
   <label>Testkunde<input name="customer" placeholder="cst_…" maxlength="132" required autocomplete="off"></label>
   <label>Testmandat<input name="mandate" placeholder="mdt_…" maxlength="132" required autocomplete="off"></label>`:
    `<label>Antwort simulieren<select name="scenario">${Object.entries(choices).map(([v,t])=>`<option value="${v}">${t}</option>`).join("")}</select></label>`}
   <button class="primary">Mandat abrufen</button><div aria-live="polite" id="fin-mandate-result"></div></form>`);
 const f=modal.querySelector('#fin-mandate-check'),out=f.querySelector('#fin-mandate-result'),submit=f.querySelector('button');
 f.oninput=()=>out.textContent='';
 f.onsubmit=async ev=>{
   ev.preventDefault();if(submit.disabled)return;
   if(external&&!confirm('Testmandat für '+s.ctx.site+' bei Mollie abrufen? Ausschließlich freigegebene Testkennungen verwenden.'))return;
   const body=Object.fromEntries(new FormData(f));
   if(external){f.elements.customer.value='';f.elements.mandate.value=''}
   submit.disabled=true;out.textContent='';
   try{
      const r=await call('finance.mandateCheck',body);
      out.innerHTML=badge(choices[r.status],r.usable?'good':'warn')+' '+(r.usable?'Testmandat für SEPA bestätigt.':'Keine SEPA-Freigabe.');
   }catch(err){ui.caught(err)}finally{submit.disabled=false}
 };
}
function correctionDialog(s,a,op){
 const reverse=op==='probe-reversed', refund=op==='probe-refunded';
 if(sandbox(s)||!(reverse?a.canReverse:a.canCorrect))return;
 const label=reverse?'Rückbuchung aufheben':refund?'Erstattung simulieren':'Rückbuchung simulieren';
 const remaining=a.amount-(a.correctionCent||0);
 const m=dialog(label,`<form id="fin-correct" class="stack">
   <strong>${esc(s.ctx.site)} · ${number(a.invoice_id)} · ${money(a.amount)}</strong>
   <p class="notice">Der lokale Testdienst meldet eine Korrektur. Der Manager prüft das Ergebnis und gleicht den Beleg ab.</p>
   ${reverse?'':`<label>Betrag in Cent<input name="cent" type="number" step="1" min="1" max="${remaining}" value="${remaining}" required></label>`}
   <button class="primary">${label}</button></form>`);
 const f=m.querySelector('#fin-correct');
 f.onsubmit=ev=>{
   ev.preventDefault();
   const data={attempt_id:a.id,result:op.slice(6)};
   if(!reverse)data.amount=Number(f.elements.cent.value);
   close();return partnerCommit("probe",data);
 };
}
function partnerActions(s,a,pending){
 if(!partnerPay(s))return '';
 if(a.canReconcile){
   const rec=button('Abgleichen','refresh',a.id);
   if(sandbox(s))return rec;
   return rec+(a.canCorrect?(pending?'':button('Erstatten','probe-refunded',a.id))+button('Rückbuchung','probe-returned',a.id):'')+
     (a.canReverse?button('Rückbuchung aufheben','probe-reversed',a.id):'');
 }
 if(!activeAttempt(a))return '';
 const get=button('Status abrufen','refresh',a.id);
 if(sandbox(s))return (a.noId===true?badge('Zahlungs-ID fehlt','warn'):checkoutLink(a.checkout))+get;
 return get+button('Testzahlung auslösen','probe-paid',a.id,'primary sm')+button('Ablehnen','probe-failed',a.id);
}
function payments(s,i=null,staff=true){
 const cols=['Zahlung','Zahlart','Betrag',...(s.partnerProfile?[]:['Gebühr']),'Status','Aktion'];
 const bills=new Map(invoices(s).map(b=>[b.id,b]));
 return table(cols,s.finance.attempts.filter(a=>!i||a.invoice_id===i.id).map(a=>{
 const bill=i||bills.get(a.invoice_id),pending=bill?.pending;
 let buttons='';
 if(staff&&a.reference&&a.status==='paid'){
   if(!pending)buttons=bill?.announced?'SEPA angekündigt':button('Manuell erstatten','manual-refund',a.id);
 }else if(s.partnerProfile){
   if(staff)buttons=partnerActions(s,a,pending);
 }else if(staff){
   if(['pending','unknown'].includes(a.status)) buttons=button('Bestätigt','paid',a.id)+button('Fehler','failed',a.id)+(a.status==='pending'?button('Unklar','unknown',a.id):'');
   if(a.status==='paid') buttons=(pending?'':button('Erstatten','refund',a.id))+(a.method==='sepa'?button('Rückgabe','return',a.id):'');
 }
 if(staff&&pending&&a.status==='paid'&&(!s.partnerProfile||a.canCorrect))buttons+='<span class="muted small">Vor Erstattung offene Zahlung klären</span>';
 return `<tr><td>#${a.id} · ${number(a.invoice_id)}<br><span class="muted small">${berlinDay.format(new Date(a.created))}</span></td><td>${labels[a.method]}${a.reference?'<br><small>'+esc(a.reference)+'</small>':''}</td><td>${money(a.amount)}</td>${s.partnerProfile?'':'<td>'+money(a.fee)+'</td>'}<td>${badge(a.status==='returned'&&a.method!=='sepa'?'Rückbuchung':labels[a.status],a.status==='paid'&&!a.correctionCent?'good':'warn')}${a.correctionCent?'<br><small>Korrigiert '+money(a.correctionCent)+'</small>':''}</td><td><div class="row">${buttons||'—'}</div></td></tr>`;
 }));
}
function messages(s){
 const pilot=s.simClock?.invoice;
 const target=s.ctx.role==='admin'&&focusBill?.site===s.ctx.site?focusBill.id:null;
 const mail=s.finance.messages.filter(m=>!target||m.invoice_id===target).sort((a,b)=>Number(b.invoice_id===pilot)-Number(a.invoice_id===pilot));
 return `<section class="card stack"><h2>Hinweise &amp; Mahnungen</h2>`+
 (target?`<div class="row between"><strong>Zutrittsfall · ${number(target)}</strong><div class="row">${button('Alle Hinweise','tab','Mahnwesen')}<button class="sm" data-go="incidents">Zum Fall</button></div></div>`:'')+
 table(['Art','Rechnung','Datum','Betrag','Status',''],mail.map(m=>`<tr><td>${esc(m.kind)}${pilot===m.invoice_id?' '+badge('Musterfall SEPA','warn'):''}</td><td>${number(m.invoice_id)}</td><td>${day(m.planned)}</td><td>${money(m.amount)}</td><td>${badge(m.status,m.status==='entwurf'?'warn':'neutral')}</td><td>${button('Ansehen','message',m.id)}</td></tr>`),'Noch keine Hinweise vorhanden.')+
 '<p class="muted small">Entwürfe bleiben intern, bis die Finanzrolle sie ins lokale Testpostfach freigibt.</p></section>';
}
function render(s){
 if(!s.finance?.summary)return empty('Keine Finanzrechte.');
 if(s.finance.page){
   if(['payments','bills','dunning'].includes(s.finance.page.kind)&&!validStand(s.finance.page,snapshot)){
     firstPage();return empty('Der Finanzstand ist unklar. Bitte die Liste neu öffnen.')
   }
   snapshot=s.finance.page.snapshot||'';
   offset=s.finance.page.offset||0;holdOffset=s.finance.page.holds?.offset||0
 }
 const z=s.finance.summary, r=s.finance.rules;
 const pages=s.partnerProfile?['Belege','Zahlungen','Mahnwesen']:['Belege','Zahlungen','Lastschrift','Mahnwesen'];
 if(window.finanz319&&['finance','admin'].includes(s.ctx.role))pages.push('Monatsprüfung');
 if(!pages.includes(tab))tab='Belege';
 let content='';
 if(tab==='Belege')content=bills(s);
 if(tab==='Zahlungen')content=`<section class="card stack"><div class="row between"><h2>Zahlungsversuche</h2>${partnerPay(s)?button('SEPA-Mandat prüfen','mandateCheck'):''}</div>${s.partnerProfile?'<p class="notice">'+payHint(s)+'</p>':''}${payments(s)}<p class="muted">Zahlungsdienst ${money(z.provider)} · PayPal ${money(z.paypal)}${s.partnerProfile?'':' · erfasste Gebühren '+money(z.fees)} · Manuell ${money(z.manual)} · Guthaben ${money(z.refund)}</p></section>`;
 if(tab==='Lastschrift')content=mandates(s)+plan(s);
 if(tab==='Mahnwesen')content=(!focusBill&&window.finanz319?finanz319.queue(s)+pager(s.finance.page?.holds,'holdPage'):'')+messages(s);
 if(tab==='Monatsprüfung')content=finanz319.render(s);
 const mode=s.partnerProfile?stat('Zahlungsdienst',partnerPay(s)?'Mollie':'Inaktiv',sandbox(s)?'Externer Anbietertest':'Lokale Simulation'):stat('Testlauf',s.simClock?.enabled?'Je Spieltag':r.automatic?'Täglich':'Manuell',r.last_run?'Zuletzt '+day(r.last_run):'Noch kein Lauf');
 return `<div class="stack">${tab==='Monatsprüfung'?'<strong>Aktueller Stand · '+day(s.finance.today)+'</strong>':''}<div class="grid four">${stat('Offene Beiträge',money(z.open),z.overdue+' überfällige Belege')}${stat('Zahlungseingang',money(z.paid),'nach Rückgaben und Erstattungen')}${stat('Mahnpost',z.drafts,'Entwürfe zur Freigabe')}${mode}</div>
 <div class="row between"><div class="tabs">${pages.map(t=>button(t,'tab',t,t===tab?'active':'')).join('')}</div>
 <div class="row">${!s.partnerProfile&&s.ctx.role==='admin'?button('Regeln','rules'):''}${button('CSV-Export','export')}${s.partnerProfile?'':button('Beitragslauf','run','','primary')}</div></div>
 ${notice(s.finance.page)}${content}${pager(s.finance.page)}`+(s.partnerProfile?'':`<div class="notice">SEPA-Vorlauf ${r.lead} Tage · Mahnentwürfe ab ${r.first_day}, ${r.second_day} und ${r.final_day} Tagen nach Fälligkeit. ${s.simClock?.enabled?'Die Spieluhr startet den Beitragslauf bei jedem Tageswechsel.':r.automatic?'Einmal täglich bei laufendem Studio, auch ohne geöffneten Browser.':'Beitragslauf über die Schaltfläche starten.'}</div>`)+'</div>';
}
function portal(s){
 return s.finance?.summary?`<div class="stack">${bills(s,true)}${s.partnerProfile?'':mandates(s)+plan(s)}${s.finance.messages.length?messages(s):''}</div>`:'';
}
function show(s,title,html){
 const el=dialog(title,`<div class="stack">${html}</div>`);
 connect(s,el);
 return el;
}
async function invoice(s,id,start=0,stand=''){
 if(s.finance.page){
  const node=dialog(number(id),'<p id="fin-loading">Beleg wird geladen …</p>').querySelector('#fin-loading');
  const data=await load(s,{kind:'invoice',invoice:id,offset:start,snapshot:stand},node);
  if(!data)return;
  s=data
 }
 if(!invoices(s).some(i=>i.id===id))return toast('Beleg nicht mehr verfügbar. Bitte aktualisieren.');
 const i=invoices(s).find(b=>b.id===id), staff=['finance','admin'].includes(s.ctx.role);
 const clear=i.open&&!i.pending&&!i.dispute&&!i.review&&(!s.partnerProfile||partnerPay(s));
 const sepa=!s.partnerProfile&&i.announced&&i.announced<=s.finance.today;
 const controls=staff?`<div class="row">
 ${i.open?button(i.dispute?'Widerspruch aufheben':'Widerspruch','dispute',i.id):''}
 ${!s.partnerProfile&&clear&&i.mandate&&!i.announced?button('SEPA ankündigen','sepa_notice',i.id):''}
 ${i.review&&!i.credit&&!i.pending?button('Forderung freigeben','release',i.id):''}
 ${!i.credit&&!i.pending?button('Gutschrift','cancel',i.id):''}</div>`:'';
 const pay=clear?`<form class="stack" id="fin-pay"><div class="fields">
 <label>Betrag in Euro<input name="eur" inputmode="decimal" value="${(i.open/100).toFixed(2).replace('.',',')}" required></label>
 <label>Zahlart<select name="method"><option value="card">Kreditkarte</option><option value="paypal">PayPal</option>${sepa?'<option value="sepa">SEPA</option>':''}</select></label>
 ${staff&&!s.partnerProfile?'<label>Testgebühr in Cent<input name="fee" type="number" value="0" min="0"></label>':''}</div>
 ${s.partnerProfile?'<p class="notice">'+payHint(s)+'</p>':''}
 <div class="row"><button class="primary" type="submit" value="pay">${s.partnerProfile?'Testzahlung anlegen':'Testzahlung bestätigen'}</button>${staff&&!s.partnerProfile?'<button type="submit" value="start">Versuch offen lassen</button>':''}</div></form>`:'';
 const el=show(s,number(i.id),`${notice(s.finance.page)}<div class="row between"><b>${mem(s,i.member_id)} · ${esc(i.tariff)}</b>${status(i)}</div>
 <p class="muted">Vertrag #${i.contract_id} · ${i.initial?'Erstbeitrag inkl. Startgebühr':'Folgebeitrag'} · fällig am ${day(i.due)} · Mahnstufe ${i.stage}</p>
 <div class="grid three">${stat('Betrag',money(i.amount),'Brutto')}${stat('Gezahlt',money(i.paid),'gutgeschrieben '+money(i.credit))}${stat('Offen',money(i.open),'Guthaben '+money(i.refund))}</div>
 ${i.review?'<div class="notice warn">'+esc(i.review)+'</div>':''}${!s.partnerProfile&&i.announced?'<p>SEPA angekündigt für '+day(i.announced)+'.</p>':''}
 ${staff&&window.finanz319?finanz319.controls(s,i,clear):''}
 ${pay}${controls}<h3>Zahlungsprotokoll</h3>${payments(s,i,staff)}${pager(s.finance.page,"attemptPage")}
 <small class="muted">Simulation · kein steuerlicher Rechnungsbeleg</small>`);
 el.querySelectorAll('[data-fin=attemptPage]').forEach(b=>b.onclick=()=>invoice(s,id,Number(b.dataset.key),s.finance.page.snapshot));
 if(staff&&window.finanz319)finanz319.bindControls(el,s,i);
 const key=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
 if(clear)el.querySelector('#fin-pay').onsubmit=async e=>{
   e.preventDefault();
   const d=form(e.target);
   if(!/^\d{1,9}([,.]\d{1,2})?$/.test(d.eur))return ui.browserIssue('FORM_AMOUNT','Bitte einen Eurobetrag mit höchstens zwei Nachkommastellen eingeben, zum Beispiel 34,90.',e.target.elements.eur);
   const cents=Math.round(Number(d.eur.replace(',','.'))*100);
   if(s.partnerProfile){
     if(busy||!partnerPay(s)||!['card','paypal'].includes(d.method))return;
     if(cents<=0||cents>i.open)return ui.browserIssue('FORM_AMOUNT','Der Betrag muss zwischen 0,01 € und '+money(i.open)+' liegen.',e.target.elements.eur);
     if(sandbox(s)&&!confirm(`Externer Anbietertest · ${s.ctx.site}\n${number(id)} · ${money(cents)} über ${labels[d.method]}\nTestzahlung jetzt bei Mollie anlegen? Nur Testdaten verwenden.`))return;
     return partnerCommit('pay',{invoice_id:id,amount:cents,method:d.method,request_id:key});
   }
   await commit(e.submitter?.value||'pay',{invoice_id:id,amount:cents,method:d.method,fee:d.fee||0,request_id:key},'Testzahlung verarbeitet.');
 };
}
function configure(s){
 const r=s.finance.rules;
 const inputs=[['lead','SEPA-Vorlauf',0,60],['first_day','Erinnerung',1,365],['second_day','Erste Mahnung',2,365],['final_day','Letzte Mahnung',3,365]];
 const el=show(s,'Regeln für '+s.ctx.site,`<form class="stack" id="fin-rules"><div class="fields">${inputs.map(([name,t,min,max])=>`<label>${t} in Tagen<input required name="${name}" type="number" min="${min}" max="${max}" value="${r[name]}"></label>`).join('')}</div>
 <label>Tageslauf<select name="automatic"><option value="0">Manuell</option><option value="1" ${r.automatic?'selected':''}>Einmal täglich bei laufendem Studio</option></select></label>
 <p class="muted">Testregeln. Vorlauf 0 simuliert einen vereinbarten Einzug am selben Tag. Bestehende Vorankündigungen bleiben unverändert.</p><button class="primary">Speichern</button></form>`);
 el.querySelector('#fin-rules').onsubmit=e=>{e.preventDefault();commit('rules',form(e.target),'Regeln gespeichert.')};
}
let busy=false;
async function partnerCommit(op,data){
 if(busy)return;
 busy=true;
 try{
   const result=await call('finance.'+op,data);
   tab='Zahlungen';focusBill=null;firstPage();
   await go('finance');
   if(result.ref)return ui.issue({title:'Testzahlung prüfen',error:'Bitte mit dem Anbieterstatus abgleichen, bevor du eine weitere Zahlung anlegst.',...result});
   if(result.status==='unknown')return toast('Zahlung ungeklärt. Status abrufen und vorher keinen neuen Versuch anlegen.',true);
   if(result.status==='pending')return toast('Die Testzahlung ist noch offen.');
   toast('Testzahlung · '+(labels[result.status]||'Status prüfen'),result.status==='failed');
 }catch(e){ui.caught(e)}
 finally{busy=false}
}
function partnerAction(s,id,op){
 if(!partnerPay(s)||busy)return;
 const a=s.finance.attempts.find(a=>a.id===id);
 if(!a)return;
 if(a.canReconcile&&['probe-returned','probe-refunded','probe-reversed'].includes(op))return correctionDialog(s,a,op);
 if(!activeAttempt(a)&&!(a.canReconcile&&op==='refresh'))return;
 const summary=`${s.ctx.site} · ${number(a.invoice_id)} · ${money(a.amount)}`;
 if(op==='refresh'){
   if(sandbox(s)&&a.noId===true){
     const el=show(s,'Zahlung wieder zuordnen',`<form class="stack" id="fin-recover">
       <strong>${esc(summary)}</strong>
       <p>Trage die Zahlungs-ID aus dem Mollie-Testkonto ein. Der externe Abruf prüft die Zuordnung zum offenen Versuch. Es wird keine neue Zahlung angelegt.</p>
       <label>Mollie-Zahlungs-ID<input name="payment_id" required maxlength="131" placeholder="tr_…" autocomplete="off" spellcheck="false"></label>
       <button class="primary">Externen Status abrufen</button></form>`);
     el.querySelector('#fin-recover').onsubmit=e=>{
       e.preventDefault();
       const field=e.target.elements.payment_id,payment_id=field.value.trim();
       if(!/^tr_[a-zA-Z0-9_-]{1,128}$/.test(payment_id))return ui.browserIssue('FORM_FORMAT','Gib eine vollständige Mollie-Zahlungs-ID mit dem Präfix tr_ ein.',field);
       return partnerCommit('refresh',{attempt_id:id,payment_id});
     };
     return;
   }
   if(sandbox(s)&&!confirm(summary+'\nStatus beim externen Mollie-Testkonto abrufen?'))return;
   return partnerCommit('refresh',{attempt_id:id});
 }
 if(sandbox(s)||!['probe-paid','probe-failed'].includes(op))return;
 const paid=op==='probe-paid';
 if(confirm(summary+'\nSoll der lokale Testdienst die Zahlung '+(paid?'bestätigen':'ablehnen')+'?')){
   return partnerCommit('probe',{attempt_id:id,result:paid?'paid':'failed'});
 }
}
async function commit(op,d,success){
 if(busy)return;busy=true;
 try{
  const result=await call('finance.'+op,d);
  close();
  await refresh();
  if(op==='pay'&&result.status==='pending')return toast('Zahlung in Bearbeitung. Bitte unter Zahlungen prüfen.');
  if(result.ref)return ui.issue({title:result.status==='unknown'?'Zahlung noch ungeklärt':'Zahlung fehlgeschlagen',error:'Bitte den Status unter Zahlungen prüfen. Erst nach dem Abgleich einen neuen Versuch starten.',...result});
  toast(op==='run'?`${result.issued} Belege, ${result.notices} Vorankündigungen, ${result.debits} Testeinzüge und ${result.drafts} Mahnentwürfe.`:success);
 }catch(e){ui.caught(e)}
 finally{busy=false}
}
function connect(s,el){
 el.querySelector('[data-fin-changed]')?.scrollIntoView({block:'nearest'});
 el.querySelectorAll('button[data-fin]').forEach(b=>b.onclick=async()=>{
    const op=b.dataset.fin,k=b.dataset.key,id=Number(k);
    if(op==='manual-refund')return finanz319.refund(s,id,b);
    if(op==='mandateCheck'&&partnerPay(s))return mandateDialog(s);
    if(['refresh','probe-paid','probe-failed','probe-returned','probe-refunded','probe-reversed'].includes(op))return partnerAction(s,id,op);
    if(s.partnerProfile&&['rules','run','mandate','revoke_mandate','sepa_notice','paid','failed','unknown','refund','return'].includes(op))return;
    if(op==='page'||op==='holdPage'){
      if(op==='page')offset=id;else holdOffset=id;
      return refresh()
    }
    if(op==='tab'){tab=k;focusBill=null;firstPage();await refresh();return}
    if(op==='invoice')return invoice(s,id);
    if(op==='rules')return configure(s);
    if(op==='export'){
      try{const r=await call('finance.export');download('Beitragsjournal-'+s.ctx.site+'-'+s.finance.today+'.csv',r.csv)}catch(e){ui.caught(e)}
      return;
    }
    if(op==='message'){
      const m=s.finance.messages.find(x=>x.id===id);
      return show(s,m.kind,`<p>Zum Beleg ${number(m.invoice_id)} ist ein Betrag von <b>${money(m.amount)}</b> vermerkt.</p>${m.mandate_id?`<p>Testeinzug am ${day(m.planned)} mit Mandat TEST-${m.mandate_id}.</p>`:'<p>Bitte prüfen Sie den offenen Beitrag in Ihrem Portal. Bei Rückfragen hilft das Studioteam.</p>'}
      <p class="muted">Testpostfach · ${esc(m.status)}</p><div class="row">${m.status==='entwurf'?button('Ins Testpostfach','dispatch',id,'primary'):''}${button('Beleg öffnen','invoice',m.invoice_id)}</div>`);
    }
    const label=b.textContent;
    if(op==='run'&&!confirm('Fällige Beiträge, SEPA-Vorankündigungen, Testeinzüge und Mahnentwürfe für '+s.ctx.site+' verarbeiten?'))return;
    if(!['run','dispatch'].includes(op)&&!confirm(label+' im Testbestand ausführen?'))return;
    const d=['mandate','revoke_mandate'].includes(op)?{contract_id:id}:op==='dispatch'?{message_id:id}:['paid','unknown','failed'].includes(op)?{attempt_id:id,result:op}:['refund','return'].includes(op)?{attempt_id:id}:op==='run'?{}:{invoice_id:id};
    if(['dispute','release','cancel','sepa_notice'].includes(op))d.version=invoices(s).find(i=>i.id===id)?.version;
    await commit(d.result?'finish':op,d,'Gespeichert · '+label);
 });
}
function bind(s){
 if(document.getElementById('fin319'))finanz319.bind(s);
 const f=document.getElementById('fin-filter');
 if(f)f.onchange=()=>{filter=f.value;firstPage();refresh()};
 connect(s,document);
}
window.modules.finance={render,portal,bind,invoice,member,request,openDunning:(id,site)=>{firstPage();tab='Mahnwesen';focusBill=id?{id,site}:null}};
})();
