/* Lokale Prüfansicht für Leitung und Finanzen. Keine Speicherung der Eingabedatei. */
(()=>{
'use strict';
const {esc,money,day,badge,toast,call,refresh,download,dialog,close,form,readCSV,caught}=window.ui;
const bill=id=>'RE-'+String(id).padStart(5,'0');
const fullDate=new Intl.DateTimeFormat('de-DE',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Berlin'});
const when=t=>esc(fullDate.format(new Date(t)));
const small=(txt,act)=>`<button class="sm" type="button" data-f319="${act}">${txt}</button>`;
const lines=pairs=>`<dl class="f319-lines">${pairs.map(([label,amount])=>`<div><dt>${label}</dt><dd>${money(amount)}</dd></div>`).join('')}</dl>`;
const reasons={pending:'In Bearbeitung',unknown:'Unklare Zahlung',amount:'Korrektur prüfen',balance:'Saldo prüfen',review:'Prüfung offen',dispute:'Widerspruch',
 chronology:'Zeitfolge von Zahlung und Korrektur prüfen'};
const fields={buchungstag:'Tag',beleg:'Beleg',vorgang:'Vorgang',betrag_cent:'Betrag',gebuehr_cent:'Gebühr'};
const diffLabels={fehlt_shapemygym:'Fehlt in ShapeMyGym',fehlt_virtuagym:'Fehlt im Gegenjournal',unterschiedlich:'Abweichung'};
let selected='',owner='';
function render(s){
 const latest=s.finance.today.slice(0,7),key=s.ctx.site+'/'+s.ctx.user;
 if(owner!==key||!selected||selected>latest){selected=latest;owner=key}
 return `<section class="card stack f319" id="fin319">
  <div class="row between"><div><h2>Monatsprüfung</h2><p class="small muted">${esc(s.ctx.site)} · Privates Nebenbuch · Buchungstag in Berlin</p></div>
  <form class="row" id="f319-select"><input type="month" name="month" aria-label="Buchungsmonat" required min="1900-01" max="${latest}" value="${selected}"><button type="submit" class="sm">Anzeigen</button></form></div>
  <div class="stack" id="f319-detail" aria-live="polite"></div></section>`
}
function details(r){
 const z=r.sums;
 const maxRows=r.limits?.rows||100000,tooMany=r.count>maxRows;
 const maxBytes=(r.limits?.bytes||1000000).toLocaleString('de-DE');
 const state=r.state==='closed'?badge('Prüfstand '+r.revision,'good'):r.state==='changed'?badge('Seit Prüfung geändert','warn'):r.complete?badge('Noch ungeprüft'):badge('Laufender Monat');
 const title=new Intl.DateTimeFormat('de-DE',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(r.month+'-01T00:00:00Z'));
 return `<div class="f319-totals">
  <div><div class="row"><strong>${esc(title)}</strong> ${state}</div>
  <small>${r.count} Buchungen · ${z.invoices} offene Belege am Monatsstand</small></div>
  <div><small>Offene Forderungen</small><strong>${money(z.unpaid)}</strong></div>
  <div><small>Guthaben</small><strong>${money(z.credit)}</strong></div></div>
  <div class="f319-cols">
    <div><h3>Forderungssaldo</h3>${lines([['Übertrag',z.opening],['Beiträge',z.beitrag],['Gutschriften',-z.gutschrift||0],['Zahlungsfluss',-z.net||0],['Endsaldo',z.closing]])}</div>
    <div><h3>Zahlungsfluss</h3>${lines([['Eingänge',z.zahlung],['Erstattungen',-z.erstattung||0],['Rückgaben',-z.rueckbuchung||0],['Aufhebungen',z.aufhebung],['Netto',z.net]])}
    <p class="small muted">Davon manuell ${money(z.manual)} · Gebühren ${money(z.fees)} · Nach Gebühren ${money(z.afterFees)}</p></div>
  </div>
  ${r.issueCount?`<details class="notice warn"><summary>${r.issueCount===1?'1 aktueller Klärfall':r.issueCount+' aktuelle Klärfälle'} · Freigabe gesperrt</summary>
    <p class="small">Vorgänge bis zum Monatsende, geprüft mit aktuellem Status. Bis zu 50 Hinweise.</p>
    ${r.issues.map(i=>`<div class="row"><button class="link" data-bill319="${i.invoice}">${bill(i.invoice)}</button>${i.attempt?' · Vorgang #'+i.attempt:''} · ${reasons[i.reason]}</div>`).join('')}</details>`:''}
  <hr>
  <div class="row between"><h3>Journal abgleichen</h3>${r.count?small('Monats-CSV','csv'):''}</div>
  <p class="small muted">Für den Vergleich eine unabhängige Testdatei im Format der Monats-CSV wählen. Gleiche Buchungen müssen dieselbe Referenz tragen. Der Abgleich ändert keine Belege. Die Datei wird nur für die Prüfung verarbeitet.</p>
  ${!r.count?'<p class="notice">Keine Buchung in diesem Monat. Ein Prüfstand braucht Buchungen.</p>':''}
  <p class="small ${tooMany?'notice warn':'muted'}">${tooMany?'Monatsprüfung gesperrt. ':''}Höchstens ${maxBytes} Byte und ${maxRows.toLocaleString('de-DE')} Buchungen pro Datei. ${r.limits?'Große Dateien werden für Vergleich und Freigabe jeweils in Abschnitten übertragen.':''}</p>
  <form id="f319-compare" class="row"><label>Gegenjournal · CSV in UTF-8<input type="file" name="journal" accept=".csv,text/csv" required ${tooMany?'disabled':''}></label><button type="submit" class="primary" ${tooMany?'disabled':''}>Abgleichen</button></form>
  <small id="f319-progress" aria-live="polite"></small>
  <div class="stack" id="f319-match" aria-live="polite"></div>
  ${r.history.length?`<hr><div class="row between"><h3>Prüfverlauf</h3>${small('Protokoll als JSON','protocol')}</div>
  ${r.history.map(h=>`<details><summary>Stand ${h.revision} · ${when(h.created)} · ${esc(h.actor)}</summary>
  <p>${h.count} Buchungen · Endsaldo ${money(h.sums.closing)} · Nach Gebühren ${money(h.sums.afterFees)}</p>
  <p class="small muted">Prüfsumme Nebenbuch · ${esc(h.digest)}<br>Prüfsumme Gegenjournal · ${esc(h.source)}</p></details>`).join('')}`:''}
  <small class="muted">Lokale Testprüfung · keine Bankschnittstelle und kein steuerlicher Abschluss.</small>`
}
function comparison(s,r,diff){
 const delta=diff.differenz;
 if(diff.abweichungen)return `<div class="notice warn"><b>${diff.abweichungen} Abweichungen</b><p>ShapeMyGym minus Gegenjournal · ${delta.anzahl} Buchungen · Saldo ${money(delta.saldo_cent)} · Gebühren ${money(delta.gebuehr_cent)}</p></div>
 <div class="table-wrap"><table><thead><tr><th>Gegenjournal</th><th>ShapeMyGym</th><th>Befund</th></tr></thead><tbody>
 ${diff.details.map(row=>`<tr><td>${row.zeile_virtuagym||'—'}</td><td>${row.zeile_shapemygym||'—'}</td><td>${diffLabels[row.grund]} ${row.felder.map(k=>fields[k]).join(', ')}</td></tr>`).join('')}</tbody></table></div>
 <p class="small muted">Zeilennummern inklusive Kopfzeile · bis zu 50 Hinweise. Abweichungen vor einer Freigabe einzeln prüfen.</p>`;
 const message=r.state==='closed'?'Dieser Stand ist bereits geprüft.':!r.complete?'Ein Prüfstand ist ab dem Folgemonat möglich.':r.issueCount?'Bitte die Klärfälle zuerst bearbeiten.':s.ctx.role!=='admin'?'Die Leitung kann den Prüfstand festhalten.':'';
 return `<div class="f319-success"><strong>Alle ${r.count} Buchungen stimmen überein.</strong> ${message}</div>
 ${message?'':`<form class="stack" id="f319-close">
 <label class="row"><input type="checkbox" required name="confirmed">Ich habe Herkunft und Vollständigkeit des unabhängigen Gegenjournals geprüft.</label>
 <button type="submit" class="primary">Prüfstand ${r.revision+1} festhalten</button></form>`}`
}
// Die Übertragung erzeugt keinen Prüfstand. Jeder Vergleich braucht eine vollständige Datei.
async function submitJournal(input,request,limits,current,progress,op,extra={}){
 const file=input.files?.[0],size=file?.size;
 if(!limits||!size||size<=limits.direct||size>limits.bytes){
   const csv=await readCSV(input,limits?.bytes||1000000);
   if(csv&&current())return call(op,{...request,...extra,csv});
   return
 }
 const part=limits.part;
 let upload='',sent=false;
 try{
   for(let offset=0;offset<size;offset+=part){
     if(!current())return;
     const end=Math.min(size,offset+part);
     progress.textContent='Gegenjournal · Abschnitt '+(1+offset/part)+' von '+Math.ceil(size/part);
     let bytes;
     try{bytes=new Uint8Array(await file.slice(offset,end).arrayBuffer())}
     catch{window.ui.browserIssue('FILE_READ','Datei nicht mehr lesbar. Gegenjournal erneut auswählen.',input);return}
     if(!current())return;
     let binary='';
     for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
     const reply=await call('finanz.chunk',{...request,upload,size,offset,chunk:btoa(binary)});
     if(!reply.upload||reply.received!==end||(upload&&upload!==reply.upload)){
       window.ui.browserIssue('UI_REPLY','Übertragung unvollständig. Gegenjournal erneut abgleichen.');return
     }
     upload=reply.upload
   }
   if(!current())return;
   progress.textContent='Alle Buchungen werden abgeglichen …';
   sent=true;
   return await call(op,{...request,...extra,csv:{upload}})
 }finally{
   progress.textContent='';
   if(upload&&!sent)try{await call('finanz.abort',{...request,upload})}catch{}
 }
}
function bind(s){
 const root=document.getElementById('fin319'),output=root.querySelector('#f319-detail'),picker=root.querySelector('form');
 let seq=0;
 const site=s.ctx.site;
 async function load(){
   const month=picker.elements.month.value, current=++seq;
   output.textContent='Buchungen werden geprüft …';
   try{
     const r=await call('finanz.summary',{site,month});
     if(!root.isConnected||current!==seq)return;
     selected=month;
     const request={site,month,digest:r.digest}, name=site+'-'+month;
     output.innerHTML=details(r);
     const save=output.querySelector('[data-f319=csv]'),protocol=output.querySelector('[data-f319=protocol]');
     if(save)save.onclick=async()=>{
       save.disabled=true;
       try{
         const answer=await call('finanz.export',request);
         if(save.isConnected)download('Nebenbuch-'+name+'.csv',answer.csv)
       }catch(e){caught(e)}finally{save.disabled=false}
     };
     if(protocol)protocol.onclick=()=>download('Pruefverlauf-'+name+'.json',JSON.stringify({site,month,history:r.history},null,2),'application/json');
     output.querySelectorAll('[data-bill319]').forEach(b=>b.onclick=()=>{
       const id=Number(b.dataset.bill319);
       if(s.finance.page||s.finance.invoices.some(i=>i.id===id))window.modules.finance.invoice(s,id);
       else refresh()
     });
     const check=output.querySelector('#f319-compare'),file=check.elements.journal,result=output.querySelector('#f319-match'),button=check.querySelector('button');
     file.onchange=()=>result.textContent='';
     const submit=(op,extra)=>submitJournal(file,request,r.limits,()=>result.isConnected&&seq===current,
                                            output.querySelector('#f319-progress'),op,extra);
     check.onsubmit=async e=>{
       e.preventDefault();if(button.disabled)return;
       result.textContent='';button.disabled=file.disabled=true;
       try{
         const diff=await submit('finanz.compare');
         if(!diff||!result.isConnected)return;
         result.innerHTML=comparison(s,r,diff.report);
         const lock=result.querySelector('form');
         if(lock)lock.onsubmit=async ev=>{
            ev.preventDefault();if(button.disabled||!lock.isConnected||!lock.elements.confirmed.checked)return;
            lock.querySelector('button').disabled=button.disabled=file.disabled=true;
            try{
              const saved=await submit('finanz.close',{source:diff.source,revision:r.revision,confirmed:true});
              if(saved&&lock.isConnected){toast('Prüfstand festgehalten.');await load()}
            }catch(err){caught(err)}
            finally{lock.querySelector('button').disabled=button.disabled=file.disabled=false}
         }
       }catch(err){caught(err)}finally{button.disabled=file.disabled=false}
     }
   }catch(e){
     if(root.isConnected&&current===seq){output.textContent='Monat prüfen und erneut anzeigen.';caught(e)}
   }
 }
 picker.onsubmit=e=>{e.preventDefault();load()};
 picker.elements.month.oninput=()=>{seq++;output.textContent='Mit „Anzeigen“ das gewählte Journal öffnen.'};
 load()
}
function queue(s){
 const holds=s.finance.invoices.filter(i=>i.open&&i.hold).sort((a,b)=>a.hold.until.localeCompare(b.hold.until));
 if(!holds.length)return '';
 const due=s.finance.page?.holds?.due??holds.filter(i=>i.hold.until<=s.finance.today).length;
 return `<section class="card stack f319"><div class="row between"><h2>Wiedervorlagen</h2>${badge(due+' fällig',due?'warn':'neutral')}</div>
 ${holds.map(i=>`<div class="row between"><span><strong>${bill(i.id)}</strong> · ${money(i.open)} · ${esc(i.hold.reason)}</span><div class="row">${badge(day(i.hold.until),i.hold.until<=s.finance.today?'warn':'neutral')}<button class="sm" data-fin="invoice" data-key="${i.id}">Prüfen</button></div></div>`).join('')}
 <p class="small muted">Die Mahnsperre bleibt bis zur persönlichen Freigabe oder zum Ausgleich bestehen. SEPA läuft getrennt.</p></section>`
}
function controls(s,i,clear){
 if(!i.open)return '';
 const local=!i.announced&&!s.simulator&&(s.server315?!i.pending&&!i.dispute&&!i.review:clear&&!s.partnerProfile);
 return `<div class="row">${local?small('Manueller Eingang','manual'):''}
 ${i.hold?badge('Mahnstopp · '+i.hold.reason+' · '+day(i.hold.until),'warn'):''}
 ${small(i.hold?'Mahnstopp prüfen':'Mahnstopp setzen','hold')}</div>`
}
function bindControls(el,s,i){
 el.querySelectorAll('[data-f319]').forEach(b=>b.onclick=()=>{
   const manual=b.dataset.f319==='manual';
   const site=s.ctx.site,request={site,invoice_id:i.id,version:i.version};
   const title=manual?'Manueller Testeingang':i.hold?'Mahnstopp aufheben':'Mahnstopp setzen';
   const modal=dialog(title,`<form class="stack" id="f319-action">
   <strong>${esc(site)} · ${bill(i.id)} · ${money(i.open)} offen</strong>
   ${manual?`<div class="fields"><label>Testeingang<select name="method"><option value="cash">Bar</option><option value="transfer">Überweisung</option></select></label>
   <label>Betrag in Euro<input name="eur" inputmode="decimal" maxlength="12" value="${(i.open/100).toFixed(2).replace('.',',')}" required></label></div>
   <label>Eindeutige Testreferenz<input name="reference" minlength="6" maxlength="40" pattern="[A-Za-z0-9][A-Za-z0-9_\\-]{5,39}" required autocomplete="off" placeholder="KASSE-0001"></label>
   <p class="small muted">Nur Testdaten verwenden. Keine Namen oder Kontodaten. Bei fehlender Bestätigung genau dieselbe Referenz erneut verwenden.</p>
   <label class="row"><input type="checkbox" name="confirmed" required>Ich habe den Eingang und den Betrag geprüft.</label>`:
   (i.hold?`<p>${esc(i.hold.reason)} · Wiedervorlage am ${day(i.hold.until)}</p><p>Der nächste Beitragslauf darf wieder Mahnentwürfe erstellen. Es wird keine Nachricht versendet.</p>`:
   `<label>Grund<select name="reason"><option>Zahlungszusage</option><option>Rücksprache</option><option>Kulanz</option></select></label>
   <label>Wiedervorlage innerhalb eines Jahres<input type="date" name="until" required min="${s.finance.today}"></label>
   <p class="notice">Offene Mahnentwürfe werden verworfen. Die Wiedervorlage beendet die Sperre nicht automatisch. SEPA und Zahlungen bleiben möglich.</p>`)}
   <div class="row"><button type="submit" class="primary">${manual?'Testeingang buchen':title}</button><button type="button" data-back>Zurück zum Beleg</button></div></form>`);
   const f=modal.querySelector('#f319-action'),submit=f.querySelector('[type=submit]');
   f.querySelector('[data-back]').onclick=()=>window.modules.finance.invoice(s,i.id);
   f.onsubmit=async ev=>{
      ev.preventDefault();if(submit.disabled)return;
      const d=form(f);
      if(manual){
        if(!/^\d{1,9}([,.]\d{1,2})?$/.test(d.eur))return ui.browserIssue('FORM_AMOUNT','Bitte einen Eurobetrag mit höchstens zwei Nachkommastellen eingeben.',f.elements.eur);
        const [euros,cents='']=d.eur.split(/[,.]/);
        const amount=Number(euros)*100+Number(cents.padEnd(2,'0'));
        if(amount<1||amount>i.open)return ui.browserIssue('FORM_AMOUNT','Betrag zwischen 0,01 € und '+money(i.open)+' eingeben.',f.elements.eur);
        Object.assign(request,{amount,reference:d.reference,method:d.method,confirmed:f.elements.confirmed.checked})
      }else Object.assign(request,i.hold?{reason:'Freigabe',until:''}:d);
      submit.disabled=true;
      try{
        const answer=await call(manual?'finanz.manual':'finanz.hold',request);
        if(f.isConnected){close();await refresh();toast(manual?(answer.duplicate?'Eingang bereits erfasst.':'Testeingang gebucht.'):i.hold?'Mahnstopp aufgehoben.':'Mahnstopp gespeichert.')}
      }catch(err){caught(err)}finally{submit.disabled=false}
   }
 })
}
async function refund(s,id,button){
 const a=s.finance.attempts.find(entry=>entry.id===id);
 const i=s.finance.invoices.find(invoice=>invoice.id===a.invoice_id);
 if(!a.reference||button.disabled||!confirm(`${s.ctx.site} · ${bill(i.id)} · ${a.reference}\nDen manuellen Testeingang über ${money(a.amount)} vollständig erstatten? Es erfolgt keine echte Zahlung.`))return;
 button.disabled=true;
 try{
   const answer=await call('finanz.refund',{site:s.ctx.site,invoice_id:i.id,attempt_id:a.id,version:i.version,confirmed:true});
   if(button.isConnected){close();await refresh();toast(answer.duplicate?'Bereits erstattet.':'Rückzahlung im Testjournal gebucht.')}
 }catch(err){caught(err)}finally{button.disabled=false}
}
window.finanz319={render,bind,controls,bindControls,queue,refund};
})();
