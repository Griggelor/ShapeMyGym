'use strict';
const $=id=>document.getElementById(id);
const secret=location.hash.slice(1);
history.replaceState(null,'',location.pathname);
const form=$('settings'), f=form.elements;
let state,dirty=false,preview=null,objectURL='',busy=false;
function message(text,error=false){
 const el=$('banner');
 el.hidden=!text;el.textContent=text;el.classList.toggle('error',error);
 if(text)el.scrollIntoView({block:'nearest'});
}
async function request(op,data={}){
 const response=await fetch('/setup',{method:'POST',headers:{'X-Start':secret,'Content-Type':'application/json'},
 body:JSON.stringify({op,...data}),cache:'no-store',credentials:'omit'});
 const answer=await response.json();
 if(!response.ok)throw Error(answer.error||'Auftrag fehlgeschlagen.');
 return answer;
}
async function action(callback){
 if(busy)return;
 busy=true;message('');
 for(const el of document.querySelectorAll('button'))el.disabled=true;
 try{await callback()}catch(err){
 message(err instanceof TypeError?'Einrichtung nicht erreichbar. Starter 49 erneut öffnen.':err.message,true);
 }finally{
 busy=false;
 for(const el of document.querySelectorAll('button'))el.disabled=false;
 update();
 }
}
function update(){
 const network=f.mode.value==='net';
 $('network').hidden=!network;
 for(const field of document.querySelectorAll('.mode'))field.classList.toggle('chosen',field.querySelector('input').checked);
 $('mode').textContent=network?'Privates Netz':'Lokal';
 const ready=!!state?.config.revision;
 const running=!!state?.running;
 $('launch').disabled=!ready||dirty||running;
 $('export').disabled=!ready||dirty;
 $('install').disabled=!preview||!$('accept').checked;
 $('saved').textContent=dirty?'Geändert':ready?'Gespeichert':'Noch offen';
 if(!state)return;
 const cert=state.cert;
 const change=state.change,prepared=change.state==='prepared';
 $('exportKind').hidden=!prepared;
 $('preparation').hidden=change.state!=='none';
 $('prepare').disabled=!ready||dirty||!['ready','due'].includes(cert.state);
 $('decision').hidden=!change.id||['recovery','committed'].includes(change.state);
 const commit=$('choice').value==='commit';
 $('choice').options[0].disabled=!prepared;
 $('confirmChange').disabled=commit&&(!prepared||running);
 $('decide').disabled=!$('confirmChange').checked||$('confirmChange').disabled;
 $('decide').textContent=commit?'Folgeprofile einsetzen':'Vormerkung verwerfen';
 $('consequence').textContent=commit?
   'Die Zentrale ist gestoppt. Ich habe die Folgeprofile verteilt. Alte Zugänge werden gesperrt.':
   'Ich verwerfe die vorbereiteten Profile. Bereits übertragene Vormerkungen muss ich auch auf den Geräten verwerfen.';
 $('phase').textContent=prepared?'Stand '+change.generation+' · Übernehmen bis '+stamp(change.until)+
    (running?'. Vor dem Wechsel die Zentrale stoppen und den Stand aktualisieren.':'. Danach die Zentrale neu starten.'):
   ({none:'Folgeprofile für beide Teamplätze und die Kontrollstelle vorab verteilen.',expired:'Die Frist ist abgelaufen. Vormerkung verwerfen und neu planen.',
    committed:'Wechsel abgeschlossen. Zentrale starten.',recovery:'Begonnenen Wechsel mit Starter 50 abschließen.',
    unfinished:'Vorbereitung unterbrochen. Vormerkung verwerfen.',changed:'Zertifikate oder Einstellungen geändert. Vormerkung prüfen.',
    invalid:'Vormerkung prüfen. Originale geschützt verwahren.'})[change.state]||'Aktuellen Stand prüfen.';
 for(const b of document.querySelectorAll('[data-finish]'))b.disabled=!b.parentElement.querySelector('input').checked;
 $('live').textContent=running?'Läuft':'Gestoppt';
 $('cert').textContent=cert.state==='ready'?new Date(cert.expiresAt).toLocaleDateString('de-DE',{timeZone:'Europe/Berlin'}):
 ({due:'Wechsel fällig',new:'Ausstehend',invalid:'Fehler',recovery:'Wechsel offen'})[cert.state]||'Prüfen';
 $('issueHelp').textContent=!ready||dirty?'Zuerst die Einstellungen der Zentrale speichern.':state.config.value.bind==='127.0.0.1'?
 'Lokales Profil für einen Test auf diesem Rechner. Für ein anderes Gerät zuerst das private Netz einrichten.':
 'Nur dem vorgesehenen Gerät das passende Profil übergeben. Die Adresse dieses Geräts muss freigegeben sein.';
 if(prepared&&$('generation').value==='next')$('issueHelp').textContent='Nur für ein bereits verbundenes Gerät. Der bisherige Zugang gilt bis zum Wechsel an der Zentrale. Frist bis '+stamp(change.until)+'.';
 $('advice').textContent=running?'Für Änderungen die Zentrale zuerst geordnet beenden. Profile kannst du auch im Betrieb ausgeben.':
 dirty?'Vor dem Start die Änderungen speichern.':
 ready?'Beim Start öffnen sich die Verwaltung und der Alarmempfänger. Das Konsolenfenster geöffnet lassen.':
 'Für den ersten Test die Einstellungen speichern. Nur erfundene Daten verwenden.';
 for(const el of form.elements)el.disabled=running;
}
function stamp(t){
 return new Date(t*1000).toLocaleString('de-DE',{timeZone:'Europe/Berlin'})+' Uhr (Berlin)'
}
function apply(data){
 $('confirmChange').checked=false;
 $('choice').value=data.change.state==='prepared'?'commit':'cancel';
 $('generation').value=data.change.state==='prepared'?'next':'active';
 state=data;
 const v=data.config.value;
 f.mode.value=v.bind==='127.0.0.1'?'local':'net';
 f.bind.value=v.bind==='127.0.0.1'?'':v.bind;
 f.peers.value=v.peers.join(', ');f.agree.checked=v.bind!=='127.0.0.1';
 f.team.value=v.team;f.monitor.value=v.monitor;f.maintenance.checked=v.maintenance;
 dirty=false;renderDevices();update();
}
function renderDevices(){
 const el=$('devices');
 el.textContent='';
 if(!state.devices.length)el.textContent='Noch kein Profil übernommen.';
 for(const item of state.devices){
 const p=document.createElement('p');
 p.textContent=item.device+(item.invalid?' · Profil prüfen':' · '+item.host+' · gültig bis '+new Date(item.expiresAt).toLocaleDateString('de-DE',{timeZone:'Europe/Berlin'}));
 el.append(p);
 }
 const drafts=$('drafts');drafts.textContent='';
 for(const item of state.pending){
  const area=document.createElement('section');
  drafts.append(area);
  if(item.invalid){area.textContent=item.device+' · Vormerkung prüfen.';continue}
  area.innerHTML='<strong></strong><p></p><small></small><label>Vormerkung<select><option value="activate">Übernehmen</option><option value="discard">Verwerfen</option></select></label>'+
    '<label class="line"><input type="checkbox"><span></span></label><button data-finish disabled></button>';
  area.querySelector('strong').textContent=item.device+' · '+item.generation;
  area.querySelector('p').textContent=item.expired?'Frist abgelaufen.':'Vorgemerkt bis '+stamp(item.until);
  area.querySelector('small').textContent='Neue Gerätekennung '+item.fingerprint;
  const sel=area.querySelector('select'),box=area.querySelector('input'),b=area.querySelector('button');
  if(item.expired){sel.value='discard';sel.options[0].disabled=true}
  sel.onchange=()=>{
   box.checked=false;b.disabled=true;
   const use=sel.value==='activate';
   area.querySelector('span').textContent=use?'Kennung verglichen, bisheriges Gerät beendet und Zentrale mit neuem Profil gestartet.':'Ich verwerfe die Vormerkung auf diesem Gerät.';
   b.textContent=use?'Verbindung prüfen und übernehmen':'Vormerkung verwerfen'
  };
  sel.onchange();
  box.onchange=()=>b.disabled=!box.checked;
  b.onclick=()=>action(async()=>{
   if(!box.checked)return;
   const op=sel.value;
   await request(op,{device:item.device,id:item.id,confirmed:true});
   await reload();
   message(op==='activate'?item.device+' verbunden. Starter 51 neu öffnen und Teamfreigabe prüfen.':'Vormerkung auf diesem Gerät verworfen.')
  })
 }
}
function settings(){
 const local=f.mode.value==='local';
 return {bind:local?'127.0.0.1':f.bind.value.trim(),peers:local?[]:f.peers.value.trim().split(/[,;\s]+/).filter(Boolean),
 team:f.team.valueAsNumber,monitor:f.monitor.valueAsNumber,maintenance:f.maintenance.checked};
}
function conceal(){
 if(objectURL)URL.revokeObjectURL(objectURL);
 objectURL='';$('download').removeAttribute('href');$('key').value='';$('pass').hidden=true;
}
function dismiss(){
 preview=null;$('accept').checked=false;$('review').hidden=true;$('install').disabled=true;
}
function tab(name){
 for(const el of document.querySelectorAll('nav button')){
 const here=el.dataset.go===name;
 if(here)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
 $(el.dataset.go).hidden=!here;
 }
 message('');conceal();dismiss();$('receiveForm').reset();
 $('confirmChange').checked=false;
 for(const box of document.querySelectorAll('#drafts input'))box.checked=false;
 update();
}
document.querySelectorAll('nav button').forEach(el=>el.onclick=()=>tab(el.dataset.go));
form.oninput=event=>{if(['bind','peers','mode'].includes(event.target.name))f.agree.checked=false;dirty=true;update()};
$('check').onclick=()=>action(async()=>{
 if(!form.reportValidity())return;
 const result=await request('check',{settings:settings()});
 message('Lokale Adresse und Ports verfügbar. Verschlüsselung bereit. '+Math.floor(result.freeMiB).toLocaleString('de-DE')+' MiB frei. Die Verbindung zum zweiten Rechner separat testen.');
});
form.onsubmit=event=>{
 event.preventDefault();
 return action(async()=>{
 if(f.mode.value==='net'&&(!f.bind.value.trim()||f.bind.value.trim()==='127.0.0.1'||!f.agree.checked))throw Error('Adresse eingeben und Freigabe bestätigen.');
 apply(await request('save',{settings:settings(),confirm:f.agree.checked,revision:state.config.revision}));
 message('Die Zentrale ist eingerichtet. Du kannst sie jetzt starten oder ein Geräteprofil ausgeben.');
 });
};
$('launch').onclick=()=>action(async()=>{
 await request('launch',{revision:state.config.revision});
 state.running=true;
 message('Die Zentrale startet. Dieses Fenster kannst du schließen. Zum erneuten Öffnen der Verwaltung Starter 50a verwenden.');
});
async function reload(){
 conceal();dismiss();apply(await request('state'))
}
$('refreshChange').onclick=()=>action(async()=>{
 if(dirty)throw Error('Zuerst die Änderungen in der Einrichtung speichern.');
 await reload();
});
$('prepare').onclick=()=>action(async()=>{
 conceal();
 const result=await request('prepare',{hours:Number($('hours').value),revision:state.config.revision});
 await reload();
 message('Wechsel vorbereitet. Folgeprofile einzeln ausgeben und bis '+stamp(result.until)+' auf den Geräten übernehmen.')
});
$('choice').onchange=()=>{$('confirmChange').checked=false;update()};
$('confirmChange').onchange=update;
$('decide').onclick=()=>action(async()=>{
 if(!$('confirmChange').checked)return;
 const op=$('choice').value;
 conceal();
 await request(op,{id:state.change.id,confirmed:true});
 await reload();
 message(op==='commit'?'Profile eingesetzt. Zentrale neu starten, Folgeprofile auf den Geräten übernehmen und die benötigten Teamfreigaben neu erteilen.':
  'Vormerkung verworfen. Auch auf den Geräten die vorbereiteten Profile verwerfen.')
});
$('generation').onchange=()=>{conceal();update()};
$('export').onclick=()=>action(async()=>{
 conceal();
 const next=state.change.state==='prepared'&&$('generation').value==='next';
 const r=await request(next?'next':'export',{device:$('device').value,revision:state.config.revision,...(next?{id:state.change.id}:{})});
 objectURL=URL.createObjectURL(new Blob([r.file],{type:'application/octet-stream'}));
 $('download').download='ShapeMyGym-'+r.info.device+(next?'-Folgeprofil':'')+'.studioprofil';
 $('download').href=objectURL;
 $('key').value=r.code;
 $('issuedFingerprint').textContent=(next?'Folgeprofil bis '+stamp(r.info.change.until)+' · ':'')+'Gerätekennung '+r.info.fingerprint;
 $('pass').hidden=false;
});
$('clear').onclick=conceal;$('device').onchange=conceal;
window.addEventListener('pagehide',conceal);
$('accept').onchange=update;
$('code').oninput=dismiss;
$('upload').onchange=dismiss;
$('receiveForm').onsubmit=event=>{
 event.preventDefault();
 action(async()=>{
 dismiss();
 const file=$('upload').files[0];
 if(!file||file.size<32||file.size>98304)throw Error('Die Übergabedatei hat eine ungültige Größe.');
 const payload={file:await file.text(),code:$('code').value.trim()};
 const {info}=await request('preview',payload);
 const replace=state.devices.some(v=>v.device===info.device);
 preview={...payload,device:info.device,replace};
 $('recipient').textContent=info.device+' · '+info.host+' · Port '+info.port;
 $('details').textContent='Gerätekennung '+info.fingerprint;
 $('acceptText').textContent=replace?'Ich habe die Kennung verglichen, den bisherigen Client beendet und bestätige den Profilwechsel.':'Ich habe die Kennung und den vorgesehenen Rechner geprüft.';
 $('install').textContent=info.change?'Folgeprofil vormerken':'Profil übernehmen';
 if(info.change){
  $('details').textContent+=' · Stand '+info.change.generation+' · Frist bis '+stamp(info.change.until);
  $('acceptText').textContent='Ich habe die zukünftige Kennung geprüft. Das bisherige Profil bleibt aktiv.';
 }
 $('review').hidden=false;
 });
};
$('install').onclick=()=>action(async()=>{
 if(!preview||!$('accept').checked)return;
 const answer=await request('install',preview);
 dismiss();$('receiveForm').reset();
 state=await request('state');renderDevices();
 if(answer.prepared)return message(answer.info.device+' vorgemerkt. Nach dem Wechsel der Zentrale hier die Übernahme abschließen.');
 message(answer.info.device+' übernommen. Mit Starter 51 öffnen.'+(answer.info.device==='Kontrolle'?'':' Die Leitung muss das Gerät im Serverstatus freigeben.'));
});
action(async()=>apply(await request('state')));
