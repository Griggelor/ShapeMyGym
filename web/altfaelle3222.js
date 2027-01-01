/* Die Daten gelten für genau diesen Dialog und Standort im Manager. */
(()=>{
'use strict';
const {esc:E,day,money,dialog,call,caught,site,token,toast}=window.ui;
const labels={open:'Offen',due:'Heute fällig oder ohne Termin',done:'Geprüft',all:'Alle'};
const actions={assign:'Zugewiesen',defer:'Wiedervorgelegt',close:'Geprüft',reopen:'Erneut geöffnet'};
const request=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
const when=v=>new Date(v).toLocaleString('de-DE',{timeZone:'Europe/Berlin'});
function open(){
 const loc=site(),session=token();
 const modal=dialog('Altfälle · '+loc,'<section class="alt322 stack" aria-live="polite">Lade Vorgänge …</section>');
 const panel=modal.querySelector('.alt322');
 let page=1,status='open',seq=0;
 const valid=()=>panel.isConnected&&modal.open&&site()===loc&&token()===session;
 async function run(op,args,render){
  if(!valid())return;
  const n=++seq,current=()=>valid()&&n===seq;
  panel.setAttribute('aria-busy','true');
  try{
   const data=await call('vertrag.legacy'+op,args,current);
   if(current()){modal.scrollTop=0;render(data)}
  }catch(err){
   if(current()){
    caught(err);
    panel.innerHTML='<p>Bitte den aktuellen Stand prüfen.</p><button class="sm">Liste neu laden</button>';
    panel.querySelector('button').onclick=()=>{page=1;list()};
   }
  }finally{if(current())panel.removeAttribute('aria-busy')}
 }
 function list(snapshot){
  run('List',{page,status,...(snapshot?{snapshot}:{})},data=>{
   page=data.page;
   panel.innerHTML=`<p>Bei diesen Verträgen fehlt der technische Abschlussnachweis. Den ursprünglichen Auftrag nicht wiederholen.</p>
    <div class="row">${Object.entries(labels).map(([k,label])=>`<button type="button" class="sm ${status===k?'primary':''}" aria-pressed="${status===k}" data-filter="${k}">${label} · ${data.counts[k]}</button>`).join('')}</div>
    <div class="alt-list">${data.items.map(i=>`<button type="button" data-alt="${i.contract}">
     <strong>V-${i.contract}</strong><span>${E(i.owner||'Nicht zugewiesen')}</span>
     <span>${i.done?'Geprüft':i.due?day(i.due):'Ohne Termin'}${i.changed?' · Geändert':''}${i.blocked?' · Prüfhindernis':''}</span></button>`).join('')||'<p>Keine Fälle in dieser Auswahl.</p>'}</div>
    <div class="row between"><button data-next="-1" ${page<=1?'disabled':''}>Zurück</button>
     <span>Seite ${page} von ${data.pages}</span><button data-next="1" ${page>=data.pages?'disabled':''}>Weiter</button></div>`;
   panel.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{status=b.dataset.filter;page=1;list()});
   panel.querySelectorAll('[data-next]').forEach(b=>b.onclick=()=>{page+=+b.dataset.next;list(data.snapshot)});
   panel.querySelectorAll('[data-alt]').forEach(b=>b.onclick=()=>detail(+b.dataset.alt));
  });
 }
 function detail(contract){
  run('Detail',{contract},d=>{
   const e=d.evidence,mine=d.owner===d.user;
   const owner=d.owners.includes(d.owner)?d.owner:d.user;
   const due=d.due>=d.today&&d.due<=d.limit?d.due:d.today;
   panel.innerHTML=`<div class="row between"><button class="sm" data-back>Zur Fallliste</button><strong>V-${contract} · ${d.done?'Geprüft':'Offen'} · Stand ${d.version}</strong></div>
    ${d.changed?'<div class="notice warn">Die Unterlagen haben sich geändert. Erneut prüfen.</div>':''}
    <section class="card stack"><h3>${E(e.name)} · ${E(e.tariff_name)}</h3>
    <p>Beginn ${E(day(e.start))} · Beitrag ${money(e.price)} · Startgebühr ${money(e.fee)}</p>
    <p>Vertragspartner · ${E(e.holder)}<br>Zahlende Person · ${E(e.payer)}</p>
    <p>${e.invoice?`Erstbeleg #${e.invoice} vom ${E(day(e.period))} · ${money(e.amount)}<br>Bezahlt ${money(e.paid)} · Gutgeschrieben ${money(e.credit)}`:'Kein Erstbeleg'}</p>
    ${e.document?`<details open><summary>Abschlussdokument #${e.document} · ${E(day(e.issued))}</summary><p class="alt-body">${E(e.body)}</p></details>`:''}
    </section>
    ${d.errors.map(msg=>`<div class="notice warn">${E(msg)}</div>`).join('')}
    <p>${E(d.owner||'Noch nicht zugewiesen')}${d.due?' · Wiedervorlage '+day(d.due):''}</p>
    <form class="stack" id="alt-owner">
     <div class="alt-fields"><label>Studioleitung<select name="owner">${d.owners.map(o=>`<option ${o===owner?'selected':''}>${E(o)}</option>`).join('')}</select></label>
     <label>Wiedervorlage<input name="due" type="date" required min="${d.today}" max="${d.limit}" value="${due}"></label></div>
     <button type="submit">${d.done?'Erneut öffnen':mine?'Termin oder Zuständigkeit speichern':'Zuweisen'}</button>
    </form>
    ${mine&&!d.done&&!d.errors.length?`<form class="stack" id="alt-close"><label class="row"><input type="checkbox" name="check" required> Ich habe Vertrag, Parteien, Dokument und gegebenenfalls den Erstbeleg abgeglichen. Die Zuordnung stimmt.</label>
     <button type="submit" class="primary">Prüfung abschließen</button></form>`:''}
    <p class="small muted">Die fachliche Prüfung ersetzt den fehlenden technischen Nachweis nicht.</p>
    ${d.history.length?'<h3>Klärverlauf</h3>':''}${d.history.map(h=>`<p class="small">${E(when(h.at))} · ${E(h.actor)} · ${actions[h.action]} · ${E(h.owner)} ${h.due?day(h.due):''}</p>`).join('')}`;
   panel.querySelector('[data-back]').onclick=()=>list();
   let submitting=false;
   function save(fields){
    if(submitting)return;
    submitting=true;
    panel.querySelectorAll('button').forEach(b=>b.disabled=true);
    run('Save',{...fields,contract,revision:d.revision,request_id:request()},ack=>{
     toast(actions[ack.action]);detail(contract)
    });
   }
   panel.querySelector('#alt-owner').onsubmit=ev=>{
    ev.preventDefault();
    const f=ev.currentTarget.elements,owner=f.owner.value;
    save({action:d.done?'reopen':mine&&owner===d.user?'defer':'assign',owner,due:f.due.value});
   };
   const end=panel.querySelector('#alt-close');
   if(end)end.onsubmit=ev=>{
    ev.preventDefault();
    save({action:'close',document:e.document,invoice:e.invoice,confirmed:end.elements.check.checked});
   };
  });
 }
 list();
}
window.modules.altfaelle={open};
})();
