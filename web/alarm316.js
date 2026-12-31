(()=>{
'use strict';
const $=id=>document.getElementById(id);
const secret=location.hash.slice(1)||sessionStorage.getItem('alarm')||'';
if(location.hash){sessionStorage.setItem('alarm',secret);history.replaceState(null,'','/')}
const situation={checking:'Verbindung wird geprüft',ready:'Server verbunden',offline:'Server nicht erreichbar',
 unready:'Server meldet eine Störung',channel:'Signal vom Server fehlt',storage:'Empfangsspeicher prüfen'};
const kinds={help:'Hilfe am Eingang',contact:'Türkontakt fehlt',reader:'Leser nicht erreichbar',
 passage:'Zusätzlicher Durchgang',equipment:'Gerät gestört',...situation};
const format=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',
 minute:'2-digit',second:'2-digit',day:'2-digit',month:'2-digit'});
const stamp=v=>v?format.format(new Date(v*1000)):'ausstehend';
let context,sound=false,busy=false,lastBeep=0,signature='',signal='';
const waiting=c=>(c.state==='waiting'||c.state==='handover')&&!c.ack;
function beep(){
 if(!sound||!context)return;
 const t=context.currentTime,g=context.createGain(),o=context.createOscillator();
 o.frequency.value=790;g.gain.setValueAtTime(0,t);
 g.gain.linearRampToValueAtTime(.055,t+.025);g.gain.linearRampToValueAtTime(0,t+.38);
 o.connect(g);g.connect(context.destination);o.start();o.stop(t+.4)
}
$('sound').onclick=async()=>{
 try{
  if(!sound){
   if(!context)context=new AudioContext();
   await context.resume()
  }
  sound=!sound;
  $('sound').setAttribute('aria-pressed',String(sound));
  $('sound').textContent=sound?'Ton ausschalten':'Ton einschalten';
  if(sound)beep()
 }catch{
  sound=false;$('sound').textContent='Ton nicht verfügbar';$('sound').disabled=true
 }
};
function alertSignal(key){
 const t=performance.now();
 if(key&&(key!==signal||t-lastBeep>=10000)){lastBeep=t;beep()}
 signal=key;
 document.title=(key?'Achtung · ':'')+'Alarmempfang · ShapeMyGym'
}
function el(tag,text,css=''){
 const e=document.createElement(tag);e.className=css;e.textContent=text;return e
}
function showCase(c){
 const closed=c.state==='closed',system=c.site==='Server',active=waiting(c);
 const label=closed?(system?'Behoben':'Abgeschlossen'):c.state==='accepted'?'Übernommen':
  c.ack?'Empfang bestätigt':c.level===2?'Leitung erforderlich':c.level===1?'Ersatzkontakt':
  c.state==='handover'?'Übergabe offen':system?'Dienst prüfen':'Neu';
 const row=el('article','',active?'urgent':'');
 const meta=el('div','');
 meta.append(el('strong',c.site),el('span',label,'badge'));
 const text=el('div','');
 text.append(el('h3',kinds[c.kind]),el('small',c.id+' · Stand '+c.revision));
 const when=el('div','');
 const date=c.ack||c.at;
 when.append(el('span',c.ack?'Quittiert':closed?'Erledigt':'Meldung'),el('strong',stamp(date)));
 if(!closed&&!c.ack&&c.received>c.at+5)when.append(el('small','Empfang '+stamp(c.received)));
 row.append(meta,text,when);
 if(active){
  const button=el('button','Empfang bestätigen','primary');
  button.dataset.ack=c.id;
  button.onclick=()=>load({site:c.site,id:c.id,revision:c.revision});
  row.append(button)
 }else if(c.ack)row.append(el('small',system?'Störung bleibt sichtbar.':'Übernahme im Ferndienst offen.'))
 return row
}
function draw(d){
 const open=d.cases.filter(waiting), connection=d.status==='ready';
 const status=$('status');status.className=connection?'':'warn';
 const info=el('div','');
 info.append(el('h2',situation[d.status]),el('span','Zuletzt geprüft · '+stamp(d.checked)));
 const number=el('div','');
 number.append(el('strong',String(open.length)),el('span','Ohne Empfangsquittung'));
 status.textContent='';status.append(info,number);
 alertSignal(open.map(c=>c.id+c.revision).join('|'));
 const signatureNow=JSON.stringify(d.cases);
 if(signatureNow===signature)return;
 signature=signatureNow;
 const focus=document.activeElement?.dataset.ack;
 const area=$('items');area.textContent='';
 const group=(title,rows)=>{
  if(!rows.length)return;
  area.append(el('h2',title));
  for(const row of rows)area.append(showCase(row))
 };
 if(!open.length)area.append(el('p','Keine ausstehenden Empfangsquittungen.','quiet'));
 group('Empfang bestätigen',open);
 group('Weiter in Bearbeitung',d.cases.filter(c=>!waiting(c)&&c.state!=='closed'));
 group('Zuletzt erledigt',d.cases.filter(c=>c.state==='closed'));
 if(focus)Array.from(area.querySelectorAll('button')).find(b=>b.dataset.ack===focus)?.focus({preventScroll:true})
}
async function load(ack){
 if(busy)return;
 busy=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),4500);
 try{
  const response=await fetch(ack?'/ack':'/board',{method:'POST',signal:controller.signal,
   headers:{'Content-Type':'application/json','X-Alarm-Start':secret},
   body:JSON.stringify(ack||{}),redirect:'error',cache:'no-store'});
  if(!response.ok)throw response.status;
  const d=await response.json();
  if(d.status==='storage'||(d.checked&&Math.abs(Date.now()/1000-d.checked)>15))throw 503;
  draw(d);$('problem').hidden=true
 }catch(code){
  const text=code===403?'Zugang abgelaufen. Das Alarmfenster über den Starter erneut öffnen.':
   code===409?'Die Meldung wurde geändert. Den aktuellen Stand neu laden.':
   'Kein aktueller Empfang. Prozess und Speicher prüfen. Die Anzeige kann veraltet sein.';
  $('problem').textContent=text;$('problem').hidden=false;
  $('status').className='warn';$('status').textContent='Verbindung prüfen';
  alertSignal('error')
 }finally{busy=false;clearTimeout(timer)}
}
$('refresh').onclick=()=>load();
load();setInterval(()=>load(),2000)
})();
