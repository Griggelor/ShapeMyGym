/* Zeitlinie ist eine Projektion. Keine Befehle an Spiel, Leser, Partner oder Mitglieder. */
(()=>{
'use strict';
const $=id=>document.getElementById(id);
const [key,initial]=location.hash.slice(1).split('~'), secret=key||sessionStorage.getItem('twin-key')||'';
if(key){sessionStorage.setItem('twin-key',key);history.replaceState(null,'',location.pathname)}
$('site').value=initial==='Sued'?'Sued':'Nord';
let site=$('site').value,token='',model={},rows=[],filtered=[],pos=0,follow=true,timer=0,busy=false,more=40,accept;
const eventNames={granted:'Freigabe',pending:'Offen',denied:'Abgelehnt',entry:'Eintritt',exit:'Ausgang',pair:'Doppelzutritt',alarm:'Alarm',uncertain:'Unklar',count:'Personen',ok:'OK',failed:'Fehler',paid:'Bezahlt',returned:'Rückgabe',refunded:'Erstattet',debit:'Lastschrift',notice:'Mitteilung',mandate:'Mandat',draft:'Entwurf',settled:'Ausgeglichen',update:'Aktualisiert',received:'Eingang',reply:'Antwort',closed:'Erledigt',broken:'Defekt',dirty:'Verschmutzt',held:'Gesperrt',released:'Freigegeben',opened:'Gemeldet',reported:'Gemeldet',review:'Prüfung',book:'Gebucht',wait:'Warteliste',cancel:'Storno',message:'Nachricht',workout:'Training',privacy:'Datenanfrage',new:'Neu',arrival:'Ankunft',locker:'Umkleide',cardio:'Ausdauer',weights:'Kraft',course:'Kurs'};
const sources={lab:'Labor',feed:'Eingang',demo:'Beispiel'},profiles={unknown:'Ohne Tarif',monthly:'Monat',flex:'Flex',u18:'U18',ten:'Zehnerkarte',epassi:'Epassi',wellpass:'Wellpass',day:'Tageskarte',week:'Woche'};
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const local=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit'});
const date=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',year:'numeric',month:'2-digit',day:'2-digit'});
const clock=e=>local.format(new Date(e.at)),day=e=>date.format(new Date(e.at));
const alarm=e=>['denied','pair','alarm','broken','failed','returned','uncertain','dirty'].includes(e.event);
const msg=e=>e.channel==='counter'?e.value+' Personen':eventNames[e.event]||e.event;
async function api(op,args){
 const r=await fetch('/api/v1',{method:'POST',redirect:'error',headers:{'X-Start':secret,'X-Session':token,'Content-Type':'application/json'},body:JSON.stringify({op,_site:site,...args})});
 const body=await r.json();if(!r.ok){if(r.status===401)token='';throw Error(body.error||'Bitte den Simulator prüfen.')}return body;
}
const call=(cmd,data={})=>api('sim.twin',{cmd,...data});
const change=(cmd,data={})=>call(cmd,{revision:model.revision,...data});
function tell(message,bad=false){
 const el=document.querySelector('dialog[open] .msg')||$('feedback');
 el.textContent=message;el.classList.toggle('bad',bad);
}
let poll=null,generation=0;
const ready=()=>model.site===site&&!!model.revision;
function reset(){
 generation++;
 pause();model={};rows=[];filtered=[];follow=true;pos=0;more=40;accept=null;
 lastRev=lastFrozen='';
 for(const name of ['history','result','focus','metrics','chart','time','count','progress','lost','key','keyhint','summary','checks']){
  $(name).textContent='';
 }
 $('source').value='all';
 $('channel').innerHTML='<option value="all">Alle Kanäle</option>';
 $('position').value=$('position').max=0;
 $('more').hidden=$('report').hidden=$('start').hidden=true;
 $('power').className='go';$('power').textContent='Spiegelung starten';
 $('status').textContent='Verbinde …';$('status').className='';
 for(const name of ['power','compare','source','channel','speed','options','files','position','home','next','play','live']){
  $(name).disabled=true;
 }
}
async function run(fn){
 const requested=generation;
 if(poll)await poll;
 if(busy||requested!==generation)return;
 busy=true;
 try{tell('');await fn()}catch(err){
  if(!ready())$('status').textContent='Verbindung prüfen';
  tell(err.message,true)
 }finally{busy=false}
}
function bind(name,fn){$(name).onclick=()=>{if(ready()&&!$(name).disabled)return run(fn)}}
function avatar(e){
 const c=$('portrait').getContext('2d'),n=parseInt((e.alias||e.id).slice(0,4),16);
 const dye=['#ffae79','#76eabe','#c2adff','#74c1fc'][n%4],skin=['#ffce99','#9d684e','#edac79'][n%3];
 const p={h:'#372644',s:skin,t:dye,b:'#6582a3',x:'#1c2a42',w:'#faf9eb'};
 const pixels=e.alias?['   hhhh   ','  hhhhhh  ','  hssssh  ','  ssxsxs  ','   ssss   ','  ttsstt  ',' stttttts ',' stttttts ',' ssbbbbss ','   bbbb   ','   b  b   ','  ww  ww  ']:['          ','  tttttt  ',' tttttttt ',' txxxxxxw ',' txwwxxxw ',' txwwxxxw ',' txxxxxxw ',' tttttttw ','   tttt   ','    bb    ','    bb    ','  bbbbbb  '];
 pixels.forEach((s,y)=>[...s].forEach((a,x)=>{if(p[a]){c.fillStyle=p[a];c.fillRect(x,y,1,1)}}));
}
function pause(){
 clearInterval(timer);timer=0;$('play').textContent='▶ Abspielen';
}
function move(n,auto=false){
 if(!auto)pause();follow=false;pos=Math.min(filtered.length,Math.max(0,n));more=40;render();
}
function play(){
 if(timer){pause();return}
 if(pos>=filtered.length)move(0);
 if(!filtered.length)return;
 $('play').textContent='Ⅱ Pause';
 timer=setInterval(()=>{move(pos+1,true);if(pos===filtered.length)pause()},Number($('speed').value));
}
function filter(){
 pause();lastFrozen=model.revision;filtered=rows.filter(e=>['all',e.channel].includes($('channel').value)&&['all',e.source].includes($('source').value));
 pos=filtered.length;follow=true;more=40;render();
}
function render(){
 const a=filtered.slice(0,pos),last=a[a.length-1],d=last||filtered[0],counter=a.slice().reverse().find(e=>e.channel==='counter');
 const sum=(ch,ev)=>a.filter(e=>e.channel===ch&&e.event===ev).length;
 $('start').hidden=!!rows.length;
 $('position').max=filtered.length;$('position').value=pos;
 $('progress').textContent=`${pos} von ${filtered.length} · ${follow?'Folgt neuen Signalen':'Wiedergabe'} · 1× zeigt ein Ereignis alle 1,2 Sekunden.`;
 $('count').textContent=`${rows.length} / ${model.limit} IM ARCHIV`;
 $('time').textContent=d?day(d)+'   '+(last?clock(last):'Start'):'Kein Signal';
 $('metrics').innerHTML=[[sum('access','granted'),'Freigaben'],[sum('access','denied'),'Abgelehnt'],[sum('passage','pair'),'Doppelzutritte'],[counter?.value??'–',counter?'Zähler · '+day(counter)+' '+clock(counter):'Keine Messung']].map(([n,k])=>`<div><b>${n}</b>${k}</div>`).join('');
 const buckets=Array.from({length:24},()=>({count:0}));
 if(d)filtered.forEach((e,i)=>{if(day(e)!==day(d))return;const b=buckets[+clock(e).slice(0,2)];b.count++;b.end=i+1;if(alarm(e))b.alarm=true});
 const max=Math.max(1,...buckets.map(b=>b.count));
 $('chart').innerHTML=buckets.map((b,h)=>`<button ${b.count?'':'disabled'} style="height:${Math.max(4,b.count/max*98)}%" data-pos="${b.end||0}" class="${b.alarm?'incident':last&&+clock(last).slice(0,2)===h?'now':''}" title="${h} Uhr · ${b.count} Signale"></button>`).join('');
 $('focus').innerHTML=last?`<canvas id="portrait" width="10" height="12" aria-hidden="true"></canvas><div><small>${sources[last.source]} · ${last.alias?'Gast '+last.alias.slice(0,6)+' · '+profiles[last.profile]:'Systemsignal'}</small><br><strong>${model.labels[last.channel]} · ${msg(last)}</strong><p>${last.channel==='access'?'Die Entscheidung allein belegt keinen Durchgang.':last.event==='pair'?'Die Meldung ist ein Prüfhinweis. Eine Identität ist damit nicht belegt.':last.channel==='counter'?'Letzte Messung zu diesem Zeitpunkt.':'Signal aus dem ausgewählten Verlauf.'}</p></div>`:'Zeitpunkt wählen oder die Wiedergabe starten.';
 if(last)avatar(last);
 $('history').innerHTML=a.slice(-more).reverse().map((e,i)=>`<button data-pos="${pos-i}" title="${day(e)} · ${e.id}"><time>${clock(e)}</time><span>${model.labels[e.channel]}<br><small>${sources[e.source]}${e.alias?' · '+e.alias.slice(0,6):''}</small></span><em class="${alarm(e)?'warn':e.event==='granted'?'positive':''}">${msg(e)}</em></button>`).join('')||'<p>Für diese Auswahl liegen bis zum gewählten Zeitpunkt keine Ereignisse vor.</p>';
 $('more').hidden=pos<=more;
 for(const id of ['home','play','next','position','live'])$(id).disabled=!filtered.length;
 $('compare').disabled=!a.some(e=>e.channel==='access'&&!['unknown','week'].includes(e.profile))||model.job?.state==='running';
}
function comparison(){
 const job=model.job,out=$('result');$('report').hidden=true;
 if(!job){out.innerHTML='';return}
 if(job.state!=='done'){out.textContent=job.state==='running'?'Zwei Manager testen den gewählten Ausschnitt …':'Vergleich fehlgeschlagen. Paket und Referenzversion prüfen.';return}
 const {results:r,versions:v,different,skipped}=job.result;
 $('report').hidden=false;
 out.innerHTML=`<b>${r.length} geprüft · ${different} Unterschiede zwischen A und B · ${skipped} ausgelassen</b><p>Letzter Prüfauftrag · ${job.until} Signale · ${r.filter(x=>x.first!==x.observed).length} Abweichungen zwischen A und der Aufnahme · ${r.filter(x=>x.second!==x.observed).length} Abweichungen zwischen B und der Aufnahme. Testverträge und Partnerantworten können von der Aufnahme abweichen.${job.revision!==model.revision?' Das Archiv wurde seit dem Start geändert.':''}</p>
 <table><thead><tr><th>Zeit</th><th>Testtarif</th><th>Aufnahme</th><th>A · ${esc(v[0])}</th><th>B · ${esc(v[1])}</th><th>A / B</th></tr></thead><tbody>${r.map(x=>`<tr><td>${day(x)} · ${clock(x)}</td><td>${profiles[x.profile]}</td><td class="${x.observed!==x.second?'warn':''}">${eventNames[x.observed]}</td><td>${eventNames[x.first]}</td><td>${eventNames[x.second]}</td><td class="${x.same?'positive':'bad'}">${x.same?'Gleich':'Abweichung'}</td></tr>`).join('')}</tbody></table>`;
}
async function refresh(){
 const requested=generation;
 if(!token)token=(await api('login',{login:'admin'})).session;
 if(requested!==generation)return;
 const old=model;
 const next=await call('view',{since:model.revision||''});
 if(requested!==generation)return;
 if(next.site!==site||!next.revision||!old.labels&&!Array.isArray(next.events)){
  throw Error('Das Archiv konnte dem gewählten Standort nicht zugeordnet werden.');
 }
 model=next;
 if(!old.labels){
  tell('');
  for(const name of ['source','channel','speed','options','files'])$(name).disabled=false;
  $('channel').innerHTML='<option value="all">Alle Kanäle</option>'+Object.entries(model.labels).map(([v,k])=>`<option value="${v}">${k}</option>`).join('');
 }
 if(model.events){
  rows=model.events.sort((a,b)=>a.at.localeCompare(b.at));
  if(follow)filter();else if(old.events||old.revision!==model.revision){
   // Die Reihenfolge einer laufenden Wiedergabe bis zum manuellen Wechsel einfrieren.
   $('count').textContent=`${rows.length} IM ARCHIV · „ZUM ENDE“ AKTUALISIERT`;
  }
 }
 $('power').disabled=false;
 $('power').textContent=model.active?'Spiegelung stoppen':'Spiegelung starten';
 $('power').className=model.active?'danger':'go';
 $('status').className=model.active?'active':'';
 $('status').textContent=model.active?(model.feed?'Live + Eingang':'Live · Labor'):'Aufnahme aus';
 $('lost').textContent=model.lost?model.lost+' Signale verworfen oder aus dem Archiv verdrängt. Bitte Speicher prüfen und Daten sichern.':'';
 if(!follow&&model.revision!==lastFrozen)$('count').textContent='Neue Daten mit „Zum Ende“ laden';
 if(old.job?.state!==model.job?.state||model.events){
  comparison();
  if(!model.events||!follow)render();
 }
}
let lastRev='';
function dialog(id){$(id).querySelector('.msg').textContent='';$(id).showModal()}
function download(kind,doc){
 const el=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify(doc,null,2)],{type:'application/json'}));
 el.href=url;el.download=`SMG-${site}-${kind}-${new Date().toISOString().replace(/:/g,'-').slice(0,19)}.json`;el.click();
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function options(){
 lastRev=model.revision;
 $('checks').innerHTML=Object.entries(model.labels).map(([v,k])=>`<label><input type="checkbox" value="${v}" ${model.channels.includes(v)?'checked':''}>${k}</label>`).join('');
 $('url').textContent=location.origin+'/twin/v1/events';
 $('issue').disabled=!model.active;$('revoke').disabled=!model.feed;
 $('keyhint').textContent=!model.active?'Erst die Spiegelung starten.':model.feed?'Eingang aktiv. Ein neuer Schlüssel ersetzt den bisherigen.':'Kein Eingang aktiviert.';
 dialog('settings');
}
function ask(title,summary,cmd,data={}){
 const revision=model.revision;
 $('checktitle').textContent=title+' · '+site;
 $('summary').textContent=summary;dialog('check');
 accept=async()=>{
  await call(cmd,{...data,revision});
  $('check').close();$('archive').close();
  pause();follow=true;
  await refresh();filter();tell('Übernommen. Das Archiv enthält jetzt '+rows.length+' Ereignisse.');
 };
}
async function preview(document){
 const r=await change('preview',{document});
 ask(r.backup?'Sicherung wiederherstellen':'Ereignisse ergänzen',r.backup?`${r.count} Signale und die Kanalauswahl ersetzen den bisherigen Stand.`:`${r.inserted} neue Signale hinzufügen. ${r.duplicates} bereits gespeicherte Einträge werden übersprungen.`,r.backup?'restore':'import',{document});
}
document.querySelectorAll('.close').forEach(el=>el.onclick=()=>el.closest('dialog').close());
$('settings').onclose=()=>{$('key').textContent=''};
$('site').onchange=async()=>{
 const next=$('site').value;
 if(busy){$('site').value=site;return}
 site=next;reset();
 await run(refresh);
};
$('position').oninput=e=>move(+e.target.value);
$('play').onclick=play;$('next').onclick=()=>move(pos+1);$('home').onclick=()=>move(0);
$('speed').onchange=()=>{if(timer){pause();play()}};
$('live').onclick=$('channel').onchange=$('source').onchange=filter;
$('history').onclick=$('chart').onclick=e=>{const b=e.target.closest('button[data-pos]');if(b)move(+b.dataset.pos)};
$('more').onclick=()=>{more+=60;render()};
bind('power',async()=>{await change('configure',{active:!model.active,channels:model.channels});await refresh()});
bind('options',options);
for(const id of ['all','none','door'])$(id).onclick=()=>document.querySelectorAll('#checks input').forEach(x=>x.checked=id==='all'||id==='door'&&['access','passage','counter'].includes(x.value));
bind('save',async()=>{
 const channels=Array.from(document.querySelectorAll('#checks input:checked'),x=>x.value);
 await call('configure',{active:model.active,channels,revision:lastRev});$('settings').close();await refresh();
 tell(channels.length+' Kanäle gewählt. Für den externen Eingang bei Bedarf einen neuen Schlüssel erzeugen.');
});
for(const id of ['issue','revoke'])bind(id,async()=>{
 const res=await change('key',{issue:id==='issue'});
 $('key').textContent=res.token||'';$('keyhint').textContent=res.token?'Einmalige Anzeige. Beim Schließen wird der Schlüssel ausgeblendet.':'Zugang entzogen.';
 await refresh();lastRev=model.revision;$('revoke').disabled=!model.feed;
});
bind('files',()=>{$('undo').disabled=!model.undo||model.active;$('clear').disabled=$('purge').disabled=model.active;dialog('archive')});
for(const cmd of ['export','backup'])bind(cmd,async()=>download(cmd,await call(cmd)));
for(const id of ['demo','sample'])bind(id,async()=>preview(await call('example')));
$('manual').onclick=$('open').onclick=()=>{$('file').value='';$('file').click()};
$('file').onchange=()=>run(async()=>{
 const file=$('file').files[0];if(!file)return;
 if(file.size>1100000)throw Error('Die Datei ist größer als 1,1 MB.');
 await preview(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));
});
bind('undo',()=>ask('Zum letzten Stand zurückkehren','Das aktuelle Archiv wird als Rücksprung abgelegt.','undo'));
bind('clear',()=>ask('Archiv leeren','Alle Einträge werden in den Rücksprung verschoben.','clear'));
bind('purge',()=>ask('Archiv und Rücksprung löschen','Dieser Vorgang lässt sich nur mit einer eigenen Sicherung rückgängig machen.','purge'));
bind('confirm',()=>accept());
bind('compare',async()=>{
 pause();
 if(!follow&&lastFrozen!==model.revision)throw Error('Neue Signale eingetroffen. Bitte „Zum Ende“ wählen und Zeitpunkt neu setzen.');
 await change('compare',{source:$('source').value,channel:$('channel').value,until:pos});await refresh();
});
bind('report',()=>{
 if(ready()&&model.job?.state==='done'&&model.job.result)download('Vergleich',{site,...model.job});
});
let lastFrozen='';
reset();
run(refresh);
setInterval(async()=>{
 if(busy||document.querySelector('dialog[open]'))return;
 if(poll)return;
 const requested=generation;
 poll=refresh().catch(e=>{if(requested===generation){$('status').textContent='Verbindung prüfen';tell(e.message,true)}});
 await poll;poll=null;
},1800);
})();
