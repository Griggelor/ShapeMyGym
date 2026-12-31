(()=>{
'use strict';
const $=n=>document.getElementById(n);
const secret=location.hash.slice(1)||sessionStorage.getItem('kontrollstelle')||'';
if(location.hash){sessionStorage.setItem('kontrollstelle',secret);history.replaceState(null,'','/')}
const title={ready:'Verbund bereit',checking:'Verbindung wird geprüft',server:'Manager nicht erreichbar',
 unready:'Testverbund meldet eine Störung',channel:'Signal vom Alarmempfänger fehlt',
 offline:'Prüfdienst nicht erreichbar',tls:'Zertifikat oder Freigabe prüfen',
 invalid:'Unerwartete Antwort',storage:'Kontrollstelle prüfen'};
const tips={ready:'Manager und lokaler Alarmempfänger melden sich ordnungsgemäß.',
 checking:'Die erste Probe steht noch aus.',server:'Managerprozess und Dienststatus am Server prüfen.',
 unready:'Im Serverstatus Aufsicht, Leser, Sicherung und Alarmempfang kontrollieren.',
 channel:'Das Alarmfenster am Server und dessen letzten Kontakt prüfen.',
 offline:'Serverrechner, Prüfdienst und Verbindung prüfen.',
 tls:'Die Gültigkeit und Zuordnung der beiden Prüfprofile kontrollieren.',
 invalid:'Port, Prüfdienst und Verbindung zum richtigen Ziel kontrollieren.',
 storage:'Prüfprozess und privaten Speicher an diesem Rechner prüfen.'};
const fmt=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit'});
const day=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',day:'2-digit',month:'2-digit'});
const when=(t,full=true)=>t?(full?day.format(t*1000)+' · ':'')+fmt.format(t*1000):'Ausstehend';
let busy=false,signature='',sound=false,audio,lastTone=-Infinity,key='';
function beep(){
 if(!sound)return;
 const t=audio.currentTime,osc=audio.createOscillator(),gain=audio.createGain();
 osc.frequency.value=740;gain.gain.setValueAtTime(0,t);
 gain.gain.linearRampToValueAtTime(.055,t+.025);gain.gain.linearRampToValueAtTime(0,t+.38);
 osc.connect(gain);gain.connect(audio.destination);osc.start(t);osc.stop(t+.4)
}
$('tone').onclick=async()=>{
 try{
  if(!sound){if(!audio)audio=new AudioContext();await audio.resume()}
  sound=!sound;
  $('tone').setAttribute('aria-pressed',String(sound));
  $('tone').textContent=sound?'Ton ausschalten':'Ton einschalten';
  if(sound)beep()
 }catch{sound=false;$('tone').textContent='Ton nicht verfügbar';$('tone').disabled=true}
};
function signal(id){
 const t=performance.now();
 if(id&&(id!==key||t-lastTone>=10000)){lastTone=t;beep()}
 key=id;document.title=(id?'Achtung · ':'')+'Kontrollstelle · ShapeMyGym'
}
function el(tag,text,css=''){
 const e=document.createElement(tag);e.className=css;e.textContent=text;return e
}
function show(data){
 const c=data.current,s=data.status,ok=s==='ready'&&!c;
 $('live').className=c||s==='storage'?'danger':ok?'':'watch';
 $('summary').textContent=s==='ready'&&c?'Verbindung kehrt zurück':title[s];
 $('reason').textContent=s==='ready'&&c?'Eine zweite erfolgreiche Probe steht noch aus.':tips[s];
 $('checked').textContent=when(data.checked,false);
 $('good').textContent=when(data.good);
 $('bad').textContent=data.down===3?'Mindestens 3':String(data.down);
 signal(s==='storage'?'storage':c&&!c.ack?c.id+c.revision:'');
 const sig=JSON.stringify([c,data.history,ok,s]);
 if(sig===signature)return;
 signature=sig;
 $('action').textContent=c?'Erste Störung dieser Unterbrechung':ok?'Die Kontrollstelle überwacht den Testverbund. Bei einem Ausfall erscheint hier eine eigene Meldung.':'Die Verbindung wird erneut geprüft.';
 const box=$('current');box.textContent='';
 if(c){
  box.append(el('strong',title[c.kind]),el('p',when(c.at)));
  const row=el('div','','ackrow');
  if(c.ack)row.append(el('span','Bestätigt · '+when(c.ack,false),'flag'));
  else{
   const btn=el('button','Empfang bestätigen','primary');btn.id='ack';
   btn.onclick=()=>load({id:c.id,revision:c.revision});
   row.append(el('strong',c.level?'Leitung informieren':'Prüfung erforderlich'),btn)
  }
  box.append(row)
 }else if(ok)box.append(el('span','Keine offene Störung','flag'));
 const history=$('history');history.textContent='';
 if(!data.history.length)history.append(el('p','Noch keine abgeschlossene Meldung.','quiet'));
 for(const item of data.history){
  const row=el('div','','item');row.append(el('strong',title[item.kind]));
  for(const [label,value] of [['Erkannt',item.at],['Bestätigt',item.ack],['Behoben',item.ended]]){
   const f=el('div','');f.append(el('span',label),document.createTextNode(value?when(value):'Keine Quittung'));row.append(f)
  }
  history.append(row)
 }
}
async function load(ack){
 if(busy)return;
 busy=true;
 const ctl=new AbortController(),timeout=setTimeout(()=>ctl.abort(),4000);
 try{
  const res=await fetch(ack?'/ack':'/board',{method:'POST',headers:{'Content-Type':'application/json','X-Alarm-Start':secret},
                        body:JSON.stringify(ack||{}),signal:ctl.signal,cache:'no-store'});
  if(!res.ok)throw Error(String(res.status));
  show(await res.json());$('banner').hidden=true
 }catch(e){
  signal('lost');signature='';
  $('live').className='danger';$('summary').textContent='Kein aktueller Prüfstand';
  $('reason').textContent='Die letzte Anzeige kann veraltet sein.';
  $('banner').textContent=e.message==='409'?'Der Stand hat sich geändert. Erneut prüfen.':'Kontrollstelle prüfen und das Fenster bei Bedarf neu öffnen.';
  $('banner').hidden=false;
  $('action').textContent='Die Kontrollstelle ist über dieses Fenster nicht erreichbar.';
  $('current').textContent=''
 }finally{clearTimeout(timeout);busy=false}
}
$('reload').onclick=()=>load();
load();setInterval(()=>load(),1000);
})();
