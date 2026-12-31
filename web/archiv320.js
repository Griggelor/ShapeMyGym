(()=>{
'use strict';
const $=id=>document.getElementById(id);
const token=location.hash.slice(1);
history.replaceState(null,'','/');
const text={
 OK:['Beide Ablagen geprüft','Vergleiche die jüngsten bestätigten Starts und den freien Platz am Zweitziel.'],
 LOCAL:['Lokale Prüfung abgeschlossen','Das Zweitziel ist in dieser Prüfung nicht enthalten.'],
 LIMITED:['Eingeschränkte Rückfallmöglichkeiten','Nicht alle benötigten Rückspielpunkte sind nachgewiesen. Bestehende Stände aufbewahren.'],
 REJECTED:['Sicherungen benötigen Aufmerksamkeit','Einige Dateien sind unbrauchbar oder konnten nicht gestartet werden. Keine Bestände bereinigen.'],
 EMPTY:['Noch kein bestätigter Stand','Leitungskonto, Sicherungszeit und die ausgewählten Ordner prüfen.'],
 TARGET:['Zweitziel prüfen','Die Zuordnung oder Erreichbarkeit stimmt nicht. Bitte das richtige Medium anschließen.'],
 SPACE:['Freien Speicher prüfen','Platz für die temporäre Startprobe und am Zweitziel prüfen. Keine ungeprüfte Sicherung entfernen.'],
 CHANGED:['Bestand hat sich geändert','Einen ruhigen Zeitpunkt abwarten und die Vorschau erneut starten.'],
 CANCELLED:['Prüfung abgebrochen','Es liegt kein vollständiges Ergebnis vor.'],
 LIMIT:['Zu viele Dateien','Der Bestand überschreitet die Prüfgrenze. Einzeldaten vor jeder Aufteilung sichern.'],
 KEY:['Sicherungsschlüssel prüfen','Den zum Bestand gehörenden Schlüssel und die Berechtigungen prüfen.'],
 IO:['Prüfung nicht möglich','Bitte die eingerichtete Zentrale und die Zugriffsrechte prüfen.']
};
const size=n=>{
 if(!Number.isFinite(n))return 'Unbekannt';
 const i=n>0?Math.min(4,Math.floor(Math.log(n)/Math.log(1024))):0;
 return (n/1024**i).toLocaleString('de-DE',{maximumFractionDigits:2})+' '+['B','KiB','MiB','GiB','TiB'][i]
};
const stamp=s=>s?new Date(s).toLocaleString('de-DE',{timeZone:'Europe/Berlin',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'}):'Nicht bestätigt';
const element=(name,value='',cls='')=>{
 const n=document.createElement(name);if(cls)n.className=cls;n.textContent=value;return n
};
function stats(entries,cls=''){
 const list=element('dl','',cls);
 for(const [label,value] of entries){
  const pair=element('div');
  pair.append(element('dt',label),element('dd',value));
  list.append(pair)
 }
 return list
}
function panel(name,d){
 const box=element('section','','panel');
 box.append(element('p',name,'over'),element('h2',d.files+(d.files===1?' Archiv':' Archive')+' · '+size(d.bytes)));
 box.append(stats([['Letzter bestätigter Start',stamp(d.latest)],['Vorheriger Stand',stamp(d.older)]],'restore'));
 box.append(stats([['Geschützt',d.protected],['Zur Prüfung',d.review],['Umfang dieser Auswahl',size(d.reviewBytes)],
  ['Nur hier vorhanden',d.standalone],['Gleiche Inhalte',d.duplicates],['Abgewiesen',d.rejected],
  ['Ohne Leitungskonto',d.empty],['Fehlgeschlagene Starts',d.failedStarts],['Freier Speicher',size(d.freeBytes)]]));
 return box
}
function render(r){
 const root=$('report');
 if(r.sameDevice===true)root.append(element('p','Beide Ablagen liegen auf demselben Laufwerk. Bei Ausfall können beide Kopien verloren gehen.','warn'));
 if(r.target){
  const summary=element('section','','space');
  summary.append(element('h2','Platz für die Zweitkopie'),stats([
   ['Fehlende Archive',size(r.missingBytes)],['Bedarf mit Reserve',size(r.requiredBytes)],['Fehlender Speicher',size(r.shortfallBytes)]
  ],'sizes'));root.append(summary)
 }
 const grid=element('div','',r.target?'grid':'single');
 if(r.source)grid.append(panel('Zentrale',r.source));
 if(r.target)grid.append(panel('Zweitkopie',r.target));
 root.append(grid);
 const footer=element('div','','bar bottom');
 footer.append(element('p','Stand '+stamp(r.at)+' · '+(r.durationMs/1000).toLocaleString('de-DE')+' s · '+r.code));
 const save=element('button','Bericht speichern');
 save.id='save';
 save.onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)+'\n'],{type:'application/json'}));
  const link=document.createElement('a');link.download='ShapeMyGym-Archivpruefung.json';link.href=url;link.click();setTimeout(()=>URL.revokeObjectURL(url),4000)
 };
 footer.append(save);root.append(footer)
}
let rev=0,task=false,timer,finished=false;
function status(title,note,kind){
 $('status').className='box '+kind;$('title').textContent=title;$('note').textContent=note
}
function display(d){
 rev=d.revision;
 $('scope').textContent=d.mirror?'Zentrale und Zweitkopie':'Zentrale · Nur lokal';
 const running=['running','stopping'].includes(d.state);
 finished=d.state==='closed';
 $('run').hidden=running||finished;
 $('run').textContent=d.state==='idle'?'Prüfung starten':'Erneut prüfen';
 $('stop').hidden=d.state!=='running';
 $('report').textContent='';
 if(d.state==='done'&&d.report){
  status(...(text[d.report.code]||text.IO),d.report.ok?'ok':'attention');
  if(!['TARGET','KEY','IO','CHANGED','LIMIT','CANCELLED'].includes(d.report.code)&&(d.report.code!=='SPACE'||d.report.target))render(d.report)
 }else if(d.state==='idle')status('Bereit zur Prüfung','Der Test startet isolierte Kopien. Die Dauer hängt von Größe und Anzahl der Archive ab.','');
 else if(running)status(d.state==='running'?'Sicherungen werden geprüft …':'Prüfung wird beendet …','Die Zentrale kann weiterarbeiten. Dieses Fenster geöffnet lassen.','busy');
 else if(finished)status('Vorschau beendet','Du kannst diesen Tab jetzt schließen.','');
 else status(...(d.state==='cancelled'?text.CANCELLED:text.IO),'attention');
 if(running)timer=setTimeout(()=>send('state'),500)
}
async function send(op){
 if(task||finished)return;
 clearTimeout(timer);
 task=true;
 const buttons=[$('run'),$('stop'),$('leave')];
 for(const b of buttons)b.disabled=true;
 try{
  const result=await fetch('/review',{method:'POST',headers:{'Content-Type':'application/json','X-Start':token},body:JSON.stringify(op==='state'?{op}:{op,revision:rev})});
  if(result.status===409){timer=setTimeout(()=>send('state'),25);return}
  if(!result.ok)throw Error();
  display(await result.json())
 }catch(_){
  finished=true;$('report').textContent='';
  status('Vorschau nicht erreichbar','Die Startadresse gilt nur für dieses Fenster. Bitte Starter 58 erneut öffnen.','attention')
 }finally{
  task=false;for(const b of buttons)b.disabled=finished
 }
}
$('run').onclick=()=>send('run');
$('stop').onclick=()=>send('stop');
$('leave').onclick=()=>send('close');
send('state')
})();
