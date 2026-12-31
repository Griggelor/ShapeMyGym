(()=>{
'use strict';
const $=id=>document.getElementById(id);
const token=location.hash.slice(1);
history.replaceState(null,'','/');
const element=(tag,text='',cls='')=>{
 const n=document.createElement(tag);if(cls)n.className=cls;n.textContent=text;return n
};
const stamp=s=>new Date(s).toLocaleString('de-DE',{timeZone:'Europe/Berlin',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'});
const amount=(key,n,diff=false)=>{
 const sign=n<0?'−':diff&&n>0?'+':'',v=Math.abs(n);
 if(!key.endsWith('Cent'))return sign+v.toLocaleString('de-DE');
 return sign+Math.floor(v/100).toLocaleString('de-DE')+','+String(v%100).padStart(2,'0')+' €'
};
const descriptions={
 RESTORE:['Rückspiel','ShapeMyGym stellt die gewählte Sicherung in einer temporären Kopie wieder her und vergleicht die Fachdaten beider Studios.'],
 PAIR:['Zwei Archivstände','Die linke Spalte zeigt die Quelle. Die rechte Spalte zeigt die temporäre Rückspielkopie des Vergleichsarchivs.'],
 DEMO:['Übungsdaten','Diese Übung erzeugt zwei Teststände. Dazwischen gehen eine Teilzahlung, eine Pause, ein Mahnstopp und eine unbestätigte Zahlung ein.']
};
const actions={
 LEDGER:'Die einzelnen Belege mit dem Buchungsjournal abgleichen. Auch bei gleichem Gesamtsaldo prüfen.',
 PAYMENT:'Den Verlauf von Zahlung und Gegenbuchung bis zum letzten bestätigten Stand vergleichen.',
 PENDING:'Den Status beim Testanbieter klären. Bis dahin keinen weiteren Auftrag auslösen.',
 UNKNOWN:'Keine erneute Zahlung starten. Die Rückmeldung zum bisherigen Auftrag abwarten oder prüfen.',
 UNASSIGNED:'Den Vorgang anhand des Zahlungsnachweises eindeutig zuordnen.',
 LEGACY:'Unter Verträge → Altfälle die Unterlagen prüfen und danach eine neue Sicherung vergleichen. Keinen Abschluss wiederholen.',
 PARTNERS:'Die Zuordnung von Vertragspartner und zahlender Person anhand der Unterlagen prüfen.',
 PARTNER_CHECK:'Offene Partnerprüfung im betroffenen Studio abschließen.',
 INCOMPLETE:'Fehlende Angaben im Quellbestand prüfen und eine neue Sicherung erstellen.',
 ORPHAN:'Fehlende und standortfremde Zuordnungen einzeln aufklären.',
 DISPUTE:'Offene Widersprüche vor weiteren Mahnungen klären.',
 REVIEW:'Belegprüfung in der Finanzansicht abschließen.'
};
let labels,report,site='Nord',tab='numbers',only=true,rev=0,task=false,timer,closed=false;
function status(title,message,cls=''){
 $('title').textContent=title;$('subtitle').textContent=message;$('status').className='summary '+cls
}
function sub(label,value){
 const e=element('span',label,'metric');e.append(element('strong',value,'num'));return e
}
function tile(name){
 const d=report.sites[name],r=element('button','','site');
 r.setAttribute('aria-pressed',String(site===name));r.dataset.site=name;
 const top=element('span','','line');
 top.append(element('span',name,'name'),element('span',d.unchanged?'Daten stimmen überein':'Abweichungen','pill'+(d.unchanged?'':' warn')));
 const line=element('span','','balance');
 line.append(sub('Offen · Quelle',amount('openCent',d.before.openCent)),element('span','→','arrow'),
             sub('Offen · Rückspiel',amount('openCent',d.after.openCent)));
 const issues=d.blockers.filter(k=>k!=='CHANGED').map(k=>labels.blocked[k]);
 const count=Object.keys(d.records).length;
 r.append(top,line,element('span',issues.length?issues.join(' · '):d.unchanged?'Keine offenen Prüfpunkte in den kontrollierten Feldern.':'Änderungen mit den erwarteten Vorgängen abgleichen.','hint'+(issues.length?' warn':'')),
          element('span',(site===name?'Ausgewählt':'Details anzeigen')+' · '+count+(count===1?' Bereich geändert':' Bereiche geändert'),'link'));
 r.onclick=()=>{site=name;only=Object.keys(d.delta).length>0;draw();document.querySelector('.site[aria-pressed=true]').focus({preventScroll:true})};
 return r
}
function row(tbl,headers,name,values,changed,fields){
 const r=element('tr','',changed?'changed':'');
 const label=element('th',name);label.scope='row';r.append(label);
 values.forEach((value,k)=>{
  const cell=element('td',value,k===1?'emphasis':'');cell.dataset.label=headers[k+1];r.append(cell)
 });
 tbl.append(r);
 if(fields&&fields.length){
  const rr=element('tr','','field'),cell=element('td','Geänderte Felder · '+fields.join(', '));cell.colSpan=4;rr.append(cell);tbl.append(rr)
 }
}
function table(focus=false){
 const d=report.sites[site],metrics=tab==='numbers',area=$('table');
 $('where').textContent=site+' im Vergleich';
 for(const key of ['numbers','rows'])$(key).setAttribute('aria-pressed',String(tab===key));
 area.textContent='';
 const opts=element('div','','line controls');
 const headers=metrics?['Kennzahl','Quelle','Rückspiel','Differenz']:['Bereich','Neu','Entfallen','Geändert'];
 const keys=metrics?Object.keys(labels.metrics).filter(k=>!only||d.delta[k]):Object.keys(d.records);
 opts.append(element('span',metrics?keys.length+' von '+Object.keys(labels.metrics).length+' Kennzahlen':'Anzahl unterschiedlicher Einträge je Bereich'));
 if(metrics){
  const label=element('label'),check=element('input');check.type='checkbox';check.id='filter';check.checked=only;
  check.onchange=()=>{only=check.checked;table(true)};label.append(check,element('span','Nur Unterschiede'));opts.append(label)
 }
 area.append(opts);
 if(focus)$('filter').focus({preventScroll:true});
 if(!keys.length){area.append(element('p',metrics?'Keine Unterschiede in den Summen. Einzelvergleich und offene Vorgänge zusätzlich prüfen.':'In den geprüften Bereichen wurden keine abweichenden Einträge gefunden.','none'));return}
 const t=element('table'),head=element('thead'),titles=element('tr'),body=element('tbody');
 for(const title of headers){const th=element('th',title);th.scope='col';titles.append(th)}
 head.append(titles);t.append(head,body);
 for(const key of keys){
  if(metrics)row(body,headers,labels.metrics[key],[amount(key,d.before[key]),amount(key,d.after[key]),amount(key,d.delta[key]||0,true)],Boolean(d.delta[key]));
  else{
   const v=d.records[key];
   const fields=Object.entries(d.fields[key]||{}).map(([field,n])=>(labels.fields[field]||'Weiteres Feld')+' ('+n+')');
   row(body,headers,labels.groups[key],[v.added,v.removed,v.changed],v.changed>0,fields)
  }
 }
 area.append(t)
}
function draw(){
 $('sites').textContent='';
 for(const name of ['Nord','Sued'])$('sites').append(tile(name));
 table();
 const todo=element('ul'),add=s=>todo.append(element('li',s));
 if(report.afterAt<report.beforeAt)add('Die Rückspielkopie ist älter als die Quelle. Auswahl und zwischenzeitliche Änderungen prüfen.');
 if(!report.partnerJournal)add('Das Journal des Partnersimulators weicht ab. Die ausstehenden Meldungen beider Studios getrennt prüfen.');
 if(report.excludedPhotos.some(Boolean))add('Ausgeschlossene Fotos · Quelle '+report.excludedPhotos[0]+' · Rückspiel '+report.excludedPhotos[1]+'.');
 for(const name of ['Nord','Sued']){
  const d=report.sites[name];
  if(!d.unchanged)add(name+' · Die Abweichungen im Einzelvergleich prüfen und mit den erwarteten Änderungen abgleichen.');
  for(const k of d.blockers)if(actions[k])add(name+' · '+actions[k])
 }
 add('Den letzten erwarteten Vorgang pro Studio mit unabhängigen Unterlagen abgleichen. Den Start beider Studios mit der Archivvorschau prüfen.');
 $('actions').textContent='';$('actions').append(todo)
}
function display(d){
 rev=d.revision;closed=d.state==='closed';
 const busy=['running','stopping'].includes(d.state);
 $('run').hidden=busy||closed;
 $('run').textContent=d.state==='idle'?'Prüfung starten':'Erneut prüfen';
 $('cancel').hidden=d.state!=='running';
 $('result').hidden=$('save').hidden=true;report=null;
 if(d.state==='done'&&d.report){
  const r=d.report;
  if(labels.errors[r.code]){status('Prüfung unterbrochen',labels.errors[r.code],'warn');return}
  report=r;site='Nord';tab='numbers';only=Object.keys(r.sites[site].delta).length>0;
  if(r.code==='DIFFERENT')status('Abweichungen gefunden','Den Einzelvergleich beider Studios prüfen. Offene Vorgänge bleiben auch bei gleichen Summen bestehen.','warn');
  else if(r.code==='REVIEW')status('Daten stimmen überein · Prüfung offen','Die Rückspielkopie enthält dieselben Fachdaten. Vor der Übernahme sind weitere Punkte zu klären.','warn');
  else status('Geprüfte Daten stimmen überein','Die Prüfung ersetzt keine fachliche Abnahme durch die Studioleitung.','good');
  const times=$('times');times.textContent='';
  for(const msg of ['Quelle · '+stamp(r.beforeAt),'Rückspiel · '+stamp(r.afterAt),'Partnerjournal · '+(r.partnerJournal?'gleich':'abweichend')])times.append(element('span',msg));
  draw();$('result').hidden=$('save').hidden=false
 }else if(d.state==='idle')status('Bereit zur Prüfung','Die Originale bleiben unverändert. Die Dauer hängt von Größe und Anzahl der Archive ab.');
 else if(busy)status(d.state==='running'?'Sicherungen werden geprüft …':'Prüfung wird beendet …','Temporäre Daten werden nach dem Vergleich entfernt.');
 else if(closed)status('Prüfung beendet','Du kannst diesen Tab jetzt schließen.');
 else status('Kein Ergebnis',d.state==='cancelled'?labels.errors.CANCELLED:labels.errors.INTERNAL,'warn');
 if(busy)timer=setTimeout(()=>send('state'),500)
}
function failed(){
 closed=true;report=null;$('result').hidden=$('save').hidden=true;
 status('Verbindung beendet','Das lokale Fenster über Starter 62 oder 63 erneut öffnen.','warn')
}
async function send(op){
 if(task||closed)return;
 clearTimeout(timer);task=true;
 const buttons=[$('run'),$('cancel'),$('close'),$('save')];buttons.forEach(b=>b.disabled=true);
 try{
  const req=await fetch('/review',{method:'POST',headers:{'Content-Type':'application/json','X-Start':token},body:JSON.stringify(op==='state'?{op}:{op,revision:rev})});
  if(req.status===409){timer=setTimeout(()=>send('state'),25);return}
  if(!req.ok)throw Error();
  display(await req.json())
 }catch(_){failed()}finally{task=false;buttons.forEach(b=>b.disabled=closed)}
}
$('numbers').onclick=()=>{tab='numbers';table()};
$('rows').onclick=()=>{tab='rows';table()};
$('run').onclick=()=>send('run');
$('cancel').onclick=()=>send('stop');
$('close').onclick=()=>send('close');
$('save').onclick=()=>{
 if(!report)return;
 const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download='ShapeMyGym-Uebernahme-'+report.code+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),4000)
};
fetch('/texte.json').then(r=>r.json()).then(data=>{
 labels=data;const [mode,desc]=descriptions[labels.mode];
 $('mode').textContent='Studioleitung · 3.26.0 · '+mode;$('intro').textContent=desc;send('state')
}).catch(failed)
})();
