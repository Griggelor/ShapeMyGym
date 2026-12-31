/* Das Dashboard zeigt ausschließlich standortbezogene Monatswerte aus der Verwaltung. */
(()=>{
'use strict';
const {esc:E,call,day,money,dialog,close,toast,caught,icon,download}=window.ui;
const week=['Montag','Dienstag','Mittwoch','Donnerstag','Freitag','Samstag','Sonntag'];
const n=x=>x==null?'–':Number(x).toLocaleString('de-DE',{maximumFractionDigits:2});
const pct=x=>x==null?'–':n(x)+' %';
const pad=x=>String(x).padStart(2,'0');
const length=m=>m>=60?Math.floor(m/60)+' h'+(m%60?' '+m%60+' min':''):n(m)+' min';
const month=s=>new Date(s+'-01T12:00Z').toLocaleDateString('de-DE',{month:'long',year:'numeric'});
const short=x=>x?day(x.slice(0,10))+' · '+x.slice(11,16)+' Uhr':'–';
const diff=(a,b,unit='')=>a==null||b==null?'–':(a>b?'+':'')+n(Math.round((a-b)*10)/10)+unit;
const clickable=(k,label,cls='sm')=>`<button type="button" class="${cls}" data-analysis="${k}">${label}</button>`;
const tick=t=>`<span class="ma-marker">${E(t)}</span>`;
function tile(label,value,hint,style=''){
 return `<article class="card ma-tile ${style}"><span>${label}</span><strong>${value}</strong><small>${hint}</small></article>`
}
const paint=x=>x.open===0?'off':x.measured===0?'gap':x.rate>100?'over':'level'+Math.min(4,Math.floor(x.rate/20));
function cellInfo(x,d,h){
 const name=week[d]+' · '+pad(h)+'–'+pad(h+1)+' Uhr';
 return name+' · '+(!x.open?'Keine Öffnungsminuten im Zeitraum':!x.measured?'Keine Messung':pct(x.rate)+' Belegung')+
   (x.open?' · '+n(x.measured)+' von '+n(x.open)+' min erfasst':'')
}
function heat(m){
 let max=-1,spot='',chosen='';
 const cells=m.heat.map((row,d)=>`<div class="ma-row"><span>${week[d].slice(0,2)}</span>`+row.map((x,h)=>{
  if(x.measured&&x.rate>max){spot=cellInfo(x,d,h);max=x.rate;chosen=d+'-'+h}
  const info=cellInfo(x,d,h);
  return `<button type="button" class="ma-dot ${paint(x)} ${x.measured&&x.measured<x.open?'ma-some':''}" data-point="${d}-${h}" aria-label="${E(info)}" title="${E(info)}"></button>`
 }).join('')+'</div>').join('');
 const axis=Array.from({length:24},(_,i)=>`<span>${i%4?'':pad(i)}</span>`).join('');
 return `<article class="card ma-heat">
  <div class="row between"><h2>Belegung im Wochenverlauf</h2>${tick('Berliner Zeit')}</div>
  <div class="ma-field" data-default="${chosen}"><div class="ma-row ma-axis"><span></span>${axis}</div>${cells}</div>
  <div id="ma-info" role="status">${spot||'Keine Messung während der bisherigen Öffnungszeit.'}</div>
  <div class="ma-legend">${[['level0','0–19 %'],['level1','20–39'],['level2','40–59'],['level3','60–79'],['level4','80–100'],['over','über 100'],['gap','ohne Messung'],['off','keine Öffnungszeit im Zeitraum']].map(([k,v])=>`<span><i class="ma-dot ${k}"></i>${v}</span>`).join('')}</div>
  <small>Jedes Feld fasst alle gleichen Wochentage im Zeitraum zusammen. Ein Punkt markiert teilweise erfasste Stunden. Feld wählen, um die Messdauer zu sehen.</small></article>`
}
function line(title,value){
 return `<div class="ma-read"><span>${E(title)}</span><strong>${value}</strong></div>`
}
function quality(r){
 const x=r.meter,share=x.coverage||0;
 return `<article class="card ma-coverage">
   <div class="row between"><h2>Messabdeckung</h2>${tick(r.hours.source?'Eigener Plan':'Standard · 24/7')}</div>
   <div class="ma-track"><div style="width:${share}%"></div></div>
   <div>${line('Geöffnet',length(x.open))}${line('Gemessen',length(x.measured))}${line('Ohne Messung',length(x.missing))}${line('Außerhalb gemessen',length(x.outside))}</div>
   <small>${x.measured? n(x.peopleMinutes)+' Personenminuten von '+n(x.slotMinutes)+' gemessenen Platzminuten.':'Für fehlende Daten wird kein Leerstand angenommen.'} ${x.missing?'Messlücken bleiben bei der Belegung unberücksichtigt.':''}</small>
   ${clickable('days','Tageswerte ansehen')}</article>`
}
function compare(r,b){
 const row=(title,f,format=n)=>`<div class="ma-data"><span>${title}</span><b>${format(f(r))}</b><span>${b?format(f(b)):'–'}</span></div>`;
 return `<article class="card ma-block"><h2>Monatsvergleich</h2>
  <div class="ma-data ma-head"><span>Zeitraum</span><b>${r.month.split('-').reverse().join('/')}</b><span>${b?b.month.split('-').reverse().join('/'):'–'}</span></div>
  ${row('Bestätigte Zutritte',x=>x.entries)}
  ${row('Verschiedene Mitglieder',x=>x.visitors)}
  ${row('Messabdeckung',x=>x.meter.coverage,pct)}
  ${row('Belegung',x=>x.meter.rate,pct)}
  ${row('Ø Personen',x=>x.meter.average)}
  ${row('In der Spitze',x=>x.meter.peak)}
  ${row('Überbelegung',x=>x.meter.over,length)}
  ${row('Neue Sperren',x=>x.downtime.blocks)}
  ${row('Sperrzeit im Betrieb',x=>x.downtime.openMinutes,length)}
  ${row('Abgeschlossene Termine',x=>x.maintenance.count)}
  ${row('Davon pünktlich',x=>x.maintenance.rate,pct)}
  ${row('Prüfergebnis negativ',x=>x.maintenance.failed)}
  <small>${!b?'Kein Vergleichszeitraum verfügbar.':r.partial?'Vergleich bis '+short(b.until)+'. Bei einem kürzeren Vormonat höchstens bis zu dessen Ende.':'Zwei abgeschlossene Kalendermonate.'} Pünktlichkeit bezieht sich auf dokumentierte Abschlüsse. Offene Fristen stehen im Kalender.</small></article>`
}
function inbox(r,b){
 if(!r.mail)return '';
 const row=(label,k,fmt=n)=>`<div class="ma-data"><span>${label}</span><b>${fmt(r.mail[k])}</b><span>${b?fmt(b.mail[k]):'–'}</span></div>`;
 const duration=x=>x==null?'–':length(x);
 return `<article class="card ma-block"><h2>Bearbeitung der Kundenpost</h2>
  <div class="ma-data ma-head"><span>Posteingang</span><b>${r.month.split('-').reverse().join('/')}</b><span>${b?b.month.split('-').reverse().join('/'):'–'}</span></div>
  ${row('Eingegangen','incoming')}${row('Ohne Zuordnung','unassigned')}${row('Abgeschlossen','closed')}
  ${row('Ø bis zur Aufgabe','toAssignment',duration)}${row('Ø bis zum Abschluss','toClose',duration)}
  <small>Nur Nachrichten mit Eingang im angezeigten Zeitraum. Der jeweilige Durchschnitt beruht auf den bis zum Stichtag angelegten Aufgaben bzw. Abschlüssen. Die Zeiten umfassen auch Schließzeiten.</small></article>`
}
function finance(r,b){
 const f=r.finance;
 if(!f)return '';
 const row=(label,k)=>`<div class="ma-data"><span>${label}</span><b>${money(f[k])}</b><span>${b?money(b.finance[k]):'–'}</span></div>`;
 return `<article class="card ma-block"><h2>Zahlungsjournal</h2>
   <div class="ma-data ma-head"><span>Buchungen</span><b>${r.month.split('-').reverse().join('/')}</b><span>${b?b.month.split('-').reverse().join('/'):'–'}</span></div>
   ${row('Rechnungen','charged')}${row('Gutschriften','credited')}${row('Berechnet nach Gutschriften','billed')}
   ${row('Zahlungseingänge','paid')}${row('Erstattungen','refunded')}${row('Rückbuchungen','returned')}${row('Aufhebungen','recovered')}
   <div class="ma-sum">${row('Zahlungssaldo','net')}</div>
   <small>Zahlungen abzüglich Erstattungen und Rückbuchungen, zuzüglich Aufhebungen. Nach Buchungstag, vor Gebühren. Offene Forderungen und Gewinn sind daraus allein nicht ablesbar.</small>
   ${f.unclassified?`<div class="notice">${n(f.unclassified)} unbekannte Buchungen im Zeitraum prüfen.</div>`:''}
   ${line('Erfasste Wartungs- und Prüfkosten',f.priced?money(f.costCent):'–')}
   <small>${n(f.priced)} von ${r.maintenance.count} Abschlüssen mit Kostenangabe. Separat aus dem Prüfbericht, ohne automatische Zahlung.</small>
   </article>`
}
function failures(r){
 const items=r.downtime.devices;
 return `<article class="card ma-block"><h2>Sperrzeiten je Gerät</h2>
  ${items.length?`<div class="ma-data ma-head"><span>Kennung</span><b>Geöffnet</b><span>Gesamt</span></div>`+
    items.map(x=>`<div class="ma-data"><span>${E(x.code)}</span><b>${length(x.openMinutes)}</b><span>${length(x.minutes)}</span></div>`).join(''):'<p>Keine Sperrzeit im ausgewählten Zeitraum dokumentiert.</p>'}
  <small>Gezählt wird die Dauer vom Sperren bis zur Freigabe, auch bei einer positiven Zwischenmeldung. Gleichzeitige Sperren mehrerer Geräte werden je Gerät gezählt.</small></article>`
}
// Der Monatsbericht bleibt beim Öffnen, Vergleichen und Ablegen im Manager.
const archiveMonth=r=>!r.partial?r.month:
 new Date(Date.UTC(+r.month.slice(0,4),+r.month.slice(-2)-2,1)).toISOString().slice(0,7);
const reportSections={repairs:'Reparaturaufträge',meter:'Besuchsmessung',hours:'Öffnungszeiten',entries:'Zutritte',visitors:'Mitglieder',
 downtime:'Geräte',maintenance:'Termine',mail:'Posteingang',finance:'Journal und Kosten'};
const hasRepairs=x=>x?.repairs&&Object.values(x.repairs).some(Boolean);
function repairs(current,previous){
 if(!hasRepairs(current)&&!hasRepairs(previous))return '';
 const row=(title,key,fmt=n)=>`<div class="ma-data"><span>${title}</span><b>${fmt(current.repairs[key])}</b><span>${previous?fmt(previous.repairs[key]):'–'}</span></div>`;
 return `<article class="card ma-block"><h2>Reparaturaufträge</h2>
  <div class="ma-data ma-head"><span>Zeitraum</span><b>${current.month.split('-').reverse().join('/')}</b><span>${previous?previous.month.split('-').reverse().join('/'):'–'}</span></div>
  ${row('Beauftragt','assigned')}${row('Abgenommen','accepted')}${row('Davon pünktlich','timely')}
  ${row('Ø bis zur Abnahme','toAcceptance',x=>x==null?'–':length(x))}
  ${row('Nacharbeit verlangt','rework')}${row('Erneute Störung','recurring')}${row('Storniert','cancelled')}
  ${row('Am Stichtag offen','open')}${row('Davon überfällig','late')}
  <small>Offene Aufträge schließen frühere Monate ein. Die Dauer zählt ab Beauftragung bis zur Abnahme einschließlich Schließzeiten.</small></article>`
}
function reportRows(x,includeRepairs){
 const minutes=v=>v==null?'–':length(v);
 const f=x.finance,r=x.repairs||{};
 return [
   ['Betrieb',[
     ['Bestätigte Zutritte',x.entries,n],['Mitglieder mit Zutritt',x.visitors,n],
     ['Öffnungszeit',x.meter.open,minutes],['Ohne Messung',x.meter.missing,minutes],
     ['Messabdeckung',x.meter.coverage,pct],['Belegung',x.meter.rate,pct],
     ['Höchste Personenzahl',x.meter.peak,n],['Überbelegung',x.meter.over,minutes],
     ['Neue Sperren',x.downtime.blocks,n],['Sperrzeit im Betrieb',x.downtime.openMinutes,minutes],
     ['Abgeschlossene Termine',x.maintenance.count,n],['Davon pünktlich',x.maintenance.rate,pct],
     ['Negative Prüfungen',x.maintenance.failed,n],
     ...(includeRepairs?[['Reparatur beauftragt',r.assigned,n],['Abgenommen',r.accepted,n],
        ['Ø bis zur Abnahme',r.toAcceptance,minutes],['Nacharbeit verlangt',r.rework,n],['Noch offen',r.open,n]]:[])]],
   ['Geld und Kundenpost',[
     ['Rechnungen',f.charged,money],['Gutschriften',f.credited,money],
     ['Berechnet',f.billed,money],['Zahlungseingänge',f.paid,money],['Erstattungen',f.refunded,money],
     ['Rückbuchungen',f.returned,money],['Aufhebungen',f.recovered,money],['Zahlungssaldo',f.net,money],
     ['Prüfung und Wartung',f.priced?f.costCent:null,v=>v==null?'–':money(v)],
     ['Eingegangene Nachrichten',x.mail.incoming,n],['Abgeschlossen',x.mail.closed,n],
     ['Ø bis zur Zuordnung',x.mail.toAssignment,minutes],['Ø bis Abschluss',x.mail.toClose,minutes]]]
 ]
}
function reportGrid(view,print=false){
 const saved=view.saved,include=hasRepairs(view.current)||hasRepairs(saved?.data);
 const live=reportRows(view.current,include),then=saved&&reportRows(saved.data,include);
 return '<div class="ma-report-grid">'+live.map(([label,rows],i)=>{
    const col=print?'':('<b>Aktuell</b>');
    const old=saved?'<b>V'+saved.revision+'</b>':'';
    return `<section class="ma-report-table ${!saved||print?'single':''}">
     <div class="ma-report-line ma-report-head"><strong>${label}</strong>${old}${col}</div>
     ${rows.map(([name,value,format],j)=>{
       const prior=saved&&then[i][1][j][1];
       const changed=saved&&!print&&value!==prior;
       return `<div class="ma-report-line${changed?' ma-revised':''}"><span>${name}</span>${saved?'<span>'+format(prior)+'</span>':''}${print?'':'<b>'+format(value)+'</b>'}</div>`
     }).join('')}
     </section>`
 }).join('')+'</div>'
}
function qualityFlags(warnings,heading='Hinweise'){
 return warnings.length?`<div class="ma-flags"><b>${E(heading)}</b><ul>${warnings.map(t=>'<li>'+E(t)+'</li>').join('')}</ul></div>`:''
}
function printReport(view,brand){
 // Aus dem ausgewählten Dokument eine eigene Druckfläche ohne Live-Zahlen aufbauen.
 const doc=view.saved;
 // Der Druckkopf zeigt den Auftritt der aktiven Niederlassung. Archivdaten bleiben unverändert.
 const profile=brand?.site===doc.site?brand:null;
 const loc=profile?.label&&profile.label!==doc.site?profile.label+' ('+doc.site+')':doc.site;
 const node=document.createElement('article');
 node.id='ma-paper';
 node.innerHTML=`<div class="ma-paper-head">${window.gymBrand(profile)}
   <div><strong>Monatsbericht · Version ${doc.revision}</strong><br>${E(loc)}</div></div>
   <h1>${month(doc.month)}</h1>
   <p>${short(doc.at)} · ${E(doc.actor)} · ${E(doc.note)}</p>
   ${reportGrid({saved:doc,current:doc.data},true)}
   ${qualityFlags(doc.warnings,'Hinweise bei Ablage')}
   <p>Die Belegung umfasst die gemessene Öffnungszeit. Der Zahlungssaldo folgt dem Journal. Prüfkosten und Zahlungen werden getrennt erfasst. Ein Strich steht für einen fehlenden Bezugswert.</p>
   <small>Prüfsumme des archivierten Berichts (SHA-256) · ${E(doc.checksum)}</small>
   <small>Der Druckkopf verwendet den aktuellen Studioauftritt.</small>`;
 document.body.append(node);
 document.body.classList.add('ma-printing');
 try{window.print()}finally{node.remove();document.body.classList.remove('ma-printing')}
}
function reportPane(v){
 const doc=v.saved,seq=doc?.revision||0;
 const nav=(code,label,enabled)=>`<button type="button" class="sm" data-analysis="${code}" ${enabled?'':'disabled'}>${label}</button>`;
 const state=!doc?'Erste Ablage':v.differences.length?'Änderungen seit V'+seq:'Stand unverändert';
 const areas=v.differences.map(x=>reportSections[x]).join(' · ');
 const summary=areas?'Geänderte Bereiche · '+areas+'. Die betroffenen Werte sind markiert.':
   doc?'Die aktuellen Werte stimmen mit der gewählten Version überein.':'Prüfe die aktuellen Werte vor der ersten Ablage.';
 return `<div class="ma-report-banner">
   <div><small>${E(v.site)} · ${month(v.month)}</small><h3>${state}</h3>
   <p>${E(summary)}</p></div>
   <div class="ma-report-badge"><strong>${pct(v.current.meter.coverage)}</strong><small>Abdeckung aktuell</small></div>
   </div>
   <div class="row between">
    <div class="row">${doc?nav('older','‹ Älter',seq>1)+'<b>Version '+seq+' von '+v.revision+'</b>'+nav('newer','Neuer ›',seq<v.revision):'<b>Vorschau</b>'}</div>
    <div class="row">${clickable('reload','Aktualisieren')+ (doc?clickable('archive-json','JSON · V'+seq)+clickable('print','Drucken · V'+seq):'')}</div>
   </div>
   ${doc?`<div class="ma-report-meta"><b>${E(doc.note)}</b><small>Abgelegt am ${short(doc.at)} · ${E(doc.actor)} · Prüfsumme ${E(doc.checksum.slice(0,12))}…</small></div>`:''}
   ${doc&&doc.warnings.length?`<details><summary>Hinweise bei Ablage von V${seq} (${doc.warnings.length})</summary>${qualityFlags(doc.warnings,'Archiv')}</details>`:''}
   ${v.canSave?qualityFlags(v.warnings,'Vor dem Ablegen prüfen'):''}
   ${reportGrid(v)}
   <small>Abgleich am ${short(v.comparedAt)}. Ein Strich bedeutet, dass ein Bezugswert fehlt. Die Belegung berücksichtigt gemessene Öffnungsminuten. Der Zahlungssaldo ist kein Gewinn.</small>
   ${v.canSave?`<form id="ma-file-report">
    <label>Vermerk zur ${doc?'Änderung':'ersten Ablage'}
     <input name="note" type="text" maxlength="240" required placeholder="${doc?'z. B. Zählerdaten nachgereicht':'z. B. Monatswerte geprüft'}"></label>
    ${v.warnings.length?'<label class="check"><input name="ack" type="checkbox" required>Ich habe die Hinweise zu den aktuellen Werten geprüft.</label>':''}
    <div class="row between"><small>Ältere Versionen bleiben erhalten.</small><button type="submit" class="primary">Version ${v.revision+1} ablegen</button></div>
   </form>`:seq<v.revision?clickable('latest','Zur neuesten Version'):''}`
}
function showReport(data,active,brand){
 const key=archiveMonth(data.current);
 const modal=dialog('Monatsbericht · '+month(key),'<div id="ma-report" role="region" aria-label="Berichtsvergleich" data-ready="false">Die Verwaltung prüft die Zahlen …</div>');
 const box=modal.querySelector('#ma-report');
 const valid=()=>active()&&modal.open&&box.isConnected;
 modal.classList.add('ma-wide');
 modal.addEventListener('close',()=>{if(!modal.querySelector('#ma-report')||!modal.open)modal.classList.remove('ma-wide')},{once:true});
 let busy=false;
 const setBusy=flag=>{
   busy=flag;box.dataset.ready=String(!flag);box.setAttribute('aria-busy',String(flag));
   for(const node of box.querySelectorAll('button,input')){
     if(flag&&!node.disabled){node.disabled=true;node.dataset.busy='1'}
     if(!flag&&node.dataset.busy){node.disabled=false;delete node.dataset.busy}
   }
 };
 async function read(revision){
   if(busy||!valid())return;
   setBusy(true);
   try{
     const v=await call('ops.report',{month:key,...(revision?{revision}:{})});
     if(!valid()||v.site!==data.site||v.month!==key)return;
     box.innerHTML=reportPane(v);box.dataset.revision=String(v.saved?.revision||0);
     modal.scrollTop=0;
     const on=(id,fn)=>{
       const btn=box.querySelector('[data-analysis="'+id+'"]');
       if(btn)btn.onclick=()=>{if(valid()&&!busy)fn()}
     };
     on('reload',()=>read());
     on('latest',()=>read());
     if(v.saved){
       const doc=v.saved;
       on('older',()=>read(doc.revision-1));
       on('newer',()=>read(doc.revision+1));
       on('print',()=>printReport(v,brand));
       on('archive-json',()=>download('Monatsbericht-'+doc.site+'-'+doc.month+'-V'+doc.revision+'.json',
            JSON.stringify(doc,null,2),'application/json;charset=utf-8'))
     }
     const form=box.querySelector('#ma-file-report');
     if(form){
       let rid='',last='';
       form.onsubmit=async e=>{
         e.preventDefault();
         if(!valid()||busy)return;
         const payload={month:key,revision:v.revision,preview:v.preview,note:form.elements.note.value.trim(),
                        acknowledged:form.elements.ack?.checked||false};
         const signature=JSON.stringify(payload);
         if(signature!==last){rid=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');last=signature}
         setBusy(true);
         try{
           const result=await call('ops.publishReport',{...payload,request_id:rid});
           if(!valid()||result.site!==data.site||result.month!==key)return;
           setBusy(false);toast('Version '+result.revision+' abgelegt.');
           await read(result.revision);
         }catch(err){if(valid())caught(err)}
         finally{if(valid())setBusy(false)}
       }
     }
   }catch(err){
     if(valid()){
       if(!box.querySelector('button'))box.textContent='Bericht konnte nicht geladen werden.';
       caught(err)
     }
   }finally{if(valid())setBusy(false)}
 }
 read()
}

function render(data,picker,brand){
 const {current:r,previous:b}=data;
 const m=r.meter;
 const archive=archiveMonth(r);
 const filing=data.canEdit&&archive>='1900-01'&&archive<data.at.slice(0,7)
   ?clickable('report',r.partial?'Bericht · '+month(archive):'Monatsbericht','primary sm'):'';
 const actions=filing+clickable('hours',icon('settings')+'<span>Öffnungszeiten</span>')+clickable('export','JSON exportieren');
 const delta=b&&m.rate!=null&&b.meter.rate!=null?diff(m.rate,b.meter.rate,' Prozentpunkte zum Vormonat'):'Nur gemessene Betriebszeiten';
 return `<div class="ma-root" id="ma-root" data-month="${r.month}">
   <div class="card ma-top"><div class="row between">${picker}<div class="row">${actions}</div></div>
   <small>${E(brand?.site===data.site?brand.label||data.site:data.site)} · ${r.month>data.at.slice(0,7)?'Zukünftiger Monat · Öffnungszeiten planen':r.partial?'Seit Monatsbeginn bis '+short(r.until):'Abgeschlossener Monat · '+month(r.month)} · ${r.hours.source?'Öffnungsplan ab '+month(r.hours.source):'Standardzeiten für die Auswertung'}</small></div>
   <div class="ma-stats">
    ${tile('Belegung',pct(m.rate),delta,'ma-main')}
    ${tile('Abdeckung',pct(m.coverage),length(m.missing)+' ohne Messung')}
    ${tile('Gleichzeitig im Studio',n(m.peak),m.peakAt?'Spitze am '+short(m.peakAt):'Keine Messung')}
    ${tile('Gerätesperren',length(r.downtime.openMinutes),'In der Öffnungszeit · '+n(r.downtime.devices.length)+(r.downtime.devices.length===1?' Gerät':' Geräte'))}
   </div>
   <div class="ma-charts">${heat(m)}${quality(r)}</div>
   <div class="ma-columns"><div class="ma-rail">${compare(r,b)}${inbox(r,b)}${repairs(r,b)}</div><div class="ma-rail">${finance(r,b)}${failures(r)}</div></div>
   </div>`
}

function hours(data,active,load){
 const r=data.current,s=r.hours,lock=!data.canEdit;
 const days=new Date(Date.UTC(+s.month.slice(0,4),+s.month.slice(-2),0)).getUTCDate();
 const presets=lock?'':`<div class="row"><button type="button" class="sm" data-preset="always">24 Stunden</button>
    <button type="button" class="sm" data-preset="daily">Täglich 06–22</button><button type="button" class="sm" data-preset="weekday">Mo–Fr 08–20</button></div>`;
 const fields=week.map((label,i)=>`<label class="ma-time"><span>${label}</span>
   <input type="text" name="w${i}" maxlength="64" placeholder="Geschlossen" value="${E(s.week[i])}" ${lock?'readonly':''}></label>`).join('');
 const modal=dialog('Öffnungszeiten ab '+month(r.month),`<form id="ma-hours" class="stack">
  <p>Der Wochenplan gilt für die Analyse ab diesem Monat bis zum nächsten hinterlegten Plan. Tarifzeiten und Zutrittsregeln bleiben unverändert.</p>
  ${presets}<div class="ma-fields">${fields}</div>
  <small>Leer bedeutet geschlossen. Bis zu drei Zeitfenster pro Tag, z. B. 06:00-11:00, 13:00-22:00. An Mitternacht aufteilen.</small>
  <div class="row between"><b>Ausnahmen in ${month(r.month)}</b>${lock?'':'<button type="button" class="sm" data-add-day>+ Tag</button>'}</div>
  <div id="ma-special"></div><p id="ma-error" role="alert" hidden></p>
  <div class="row between"><button data-close type="button">${lock?'Schließen':'Abbrechen'}</button>
  ${lock?'':'<button class="primary" type="submit">Plan speichern</button>'}</div></form>`);
 const form=modal.querySelector('#ma-hours'),box=form.querySelector('#ma-special');
 function append(date='',value=''){
   const row=document.createElement('div');row.className='ma-exception';
   row.innerHTML=`<input type="date" aria-label="Datum der Ausnahme" min="${r.month}-01" max="${r.month}-${days}" value="${E(date)}" required ${lock?'readonly':''}>
    <input type="text" aria-label="Öffnungszeit der Ausnahme" value="${E(value)}" placeholder="Geschlossen" maxlength="64" ${lock?'readonly':''}>
    ${lock?'':'<button class="sm" type="button" aria-label="Ausnahme entfernen">×</button>'}`;
   if(!lock)row.querySelector('button').onclick=()=>row.remove();
   box.append(row);
 }
 Object.keys(s.exceptions).sort().forEach(date=>append(date,s.exceptions[date]));
 if(lock){form.onsubmit=e=>e.preventDefault();return}
 form.querySelector('[data-add-day]').onclick=()=>{if(box.children.length<days)append()};
 form.querySelectorAll('[data-preset]').forEach(btn=>btn.onclick=()=>{
  const p=btn.dataset.preset;
  for(let i=0;i<7;i++)form.elements['w'+i].value=p==='always'?'00:00-24:00':p==='daily'?'06:00-22:00':i<5?'08:00-20:00':''
 });
 let pending=false,signature='',rid='';
 form.onsubmit=async e=>{
  e.preventDefault();if(!active()||pending)return;
  const error=form.querySelector('#ma-error');error.hidden=true;
  const periods=week.map((_,i)=>form.elements['w'+i].value.trim()),exceptions={};
  for(const item of box.children){
   const [key,val]=item.querySelectorAll('input');
   if(Object.prototype.hasOwnProperty.call(exceptions,key.value)){
     error.textContent='Pro Datum nur eine Ausnahme hinterlegen.';error.hidden=false;key.focus();return
   }
   exceptions[key.value]=val.value.trim()
  }
  const body={month:r.month,week:periods,exceptions,revision:s.revision},value=JSON.stringify(body);
  if(signature!==value){rid=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');signature=value}
  const submit=form.querySelector('[type=submit]');
  pending=true;submit.disabled=true;
  try{
   await call('ops.hours',{...body,request_id:rid});
   if(!active())return;
   if(form.isConnected)close();
   await load();if(active())toast('Öffnungszeiten für die Analyse gespeichert.')
  }catch(err){if(active())caught(err)}
  finally{pending=false;submit.disabled=false}
 }
}
function bind(mount,data,active,load,brand){
 const root=mount.querySelector('#ma-root');
 const m=data.current.meter;
 const dot=node=>{
  if(!node||!active())return;
  const [d,h]=node.dataset.point.split('-').map(Number);
  root.querySelectorAll('[data-point][aria-pressed=true]').forEach(x=>x.setAttribute('aria-pressed','false'));
  node.setAttribute('aria-pressed','true');
  root.querySelector('#ma-info').textContent=cellInfo(m.heat[d][h],d,h)
 };
 root.querySelectorAll('[data-point]').forEach(b=>{
  b.onclick=()=>dot(b);b.onfocus=()=>dot(b);
  b.tabIndex=-1;
  b.onkeydown=e=>{
    const jump={ArrowRight:1,ArrowLeft:-1,ArrowDown:24,ArrowUp:-24}[e.key];if(!jump)return;
    const dots=[...root.querySelectorAll('[data-point]')],target=dots[dots.indexOf(b)+jump];
    if(target){e.preventDefault();b.tabIndex=-1;target.tabIndex=0;target.focus()}
  }
 });
 const id=root.querySelector('.ma-field').dataset.default||'0-0',first=root.querySelector('[data-point="'+id+'"]');
 first.tabIndex=0;if(m.measured)dot(first);
 const report=root.querySelector('[data-analysis=report]');
 if(report)report.onclick=()=>{if(active()&&root.isConnected)showReport(data,active,brand)};
 root.querySelector('[data-analysis=hours]').onclick=()=>hours(data,active,load);
 root.querySelector('[data-analysis=days]').onclick=()=>dialog('Tageswerte · '+month(data.current.month),
   `<div class="ma-block"><div class="ma-data ma-head"><span>Tag</span><b>Messung / offen</b><span>Belegung</span></div>
    ${m.days.map(d=>`<div class="ma-data"><span>${day(d.day)}</span><b>${n(d.measured)} / ${n(d.open)} min</b><span>${pct(d.rate)}</span></div>`).join('')||'<p>Für diese Auswahl gibt es noch keine vergangenen Tage.</p>'}
    <button type="button" data-close>Schließen</button></div>`);
 root.querySelector('[data-analysis=export]').onclick=()=>download('Monatsanalyse-'+data.site+'-'+data.current.month+'.json',
  JSON.stringify({format:'studio.analysis/1',...data},null,2),'application/json;charset=utf-8');
}
window.monthAnalysis={render,bind};
})();
