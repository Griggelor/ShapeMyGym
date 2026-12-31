/* Reine Anzeige am angemeldeten Teamplatz. Keine Quittung oder Übernahme. */
(()=>{
'use strict';
let detach;
function attach(me,node){
 if(detach)detach();
 const ui=window.ui,session=ui.token(),site=me.site,title=document.title;
 const valid=()=>!stopped&&node.isConnected&&session&&session===ui.token()&&site===ui.site();
 let stopped=false,active=false,audio,busy=false,key='',last=0,timer,watchdog;
 node.classList.add('team-alarm');
 node.innerHTML='<div><strong data-team-message role="status" aria-live="polite">Verbindung wird geprüft …</strong>'+
  '<small>Signal nur im geöffneten Teamfenster. Übernahme im Ferndienst bestätigen.</small></div>'+
  '<button class="sm" type="button" data-team-tone aria-pressed="false">Ton einschalten</button>';
 const label=node.querySelector('[data-team-message]'),button=node.querySelector('[data-team-tone]');
 function beep(){
  if(!active||!valid()||audio?.state!=='running')return;
  const note=audio.createOscillator(),gain=audio.createGain(),t=audio.currentTime;
  note.frequency.value=790;gain.gain.setValueAtTime(0,t);
  gain.gain.linearRampToValueAtTime(.055,t+.025);gain.gain.linearRampToValueAtTime(0,t+.38);
  note.connect(gain);gain.connect(audio.destination);note.start();note.stop(t+.4)
 }
 button.onclick=async()=>{
  if(!valid())return stop();
  try{
   if(!active){
    if(!audio)audio=new AudioContext();
    await audio.resume();
    if(!valid())return stop()
   }
   active=!active;
   button.textContent=active?'Ton ausschalten':'Ton einschalten';
   button.setAttribute('aria-pressed',String(active));beep()
  }catch{
   active=false;button.textContent='Ton nicht verfügbar';button.disabled=true
  }
 };
 function show(state,text,next){
  if(!valid())return stop();
  node.dataset.signal=state;
  if(label.textContent!==text)label.textContent=text;
  document.title=next?'Achtung · ShapeMyGym':title;
  const t=performance.now();
  if(next&&(next!==key||t-last>=15000)){beep();last=t}
  key=next
 }
 const offline=()=>show('offline','Verbindung unterbrochen · Dienststand prüfen','offline');
 async function check(){
  if(!valid())return stop();
  if(busy)return;
  busy=true;
  watchdog=setTimeout(offline,10000);
  try{
   const board=await ui.call('remote.board');
   if(!valid())return stop();
   if(board.site!==site)return offline();
   const open=board.cases.filter(c=>c.state==='waiting'||c.state==='handover');
   const urgent=open.filter(c=>c.level>0).length;
   if(!open.length)show('ready','Verbunden · Keine ausstehende Übernahme','');
   else show(urgent?'escalated':'pending',
    (open.length===1?'1 Übernahme offen':open.length+' Übernahmen offen')+(urgent?' · '+urgent+' eskaliert':''),
    open.map(c=>c.id+'.'+c.revision).sort().join('|'))
  }catch{offline()}
  finally{clearTimeout(watchdog);busy=false}
 }
 function stop(){
  if(stopped)return;
  stopped=true;clearInterval(timer);clearTimeout(watchdog);observer.disconnect();
  document.removeEventListener('visibilitychange',check);
  window.removeEventListener('pagehide',stop);
  if(audio)audio.close().catch(()=>{});
  if(detach===stop){document.title=title;detach=null}
  button.onclick=null;node.textContent=''
 }
 const observer=new MutationObserver(()=>{if(!valid())stop()});
 observer.observe(document.body,{childList:true,subtree:true});
 detach=stop;timer=setInterval(check,5000);
 window.addEventListener('pagehide',stop);
 document.addEventListener('visibilitychange',check);
 check();
 return stop
}
window.teamAlarm={attach}
})();
