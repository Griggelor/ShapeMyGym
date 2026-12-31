'use strict';
/* Wartebildschirm für den separat gestarteten Manager. Im Wartemodus bleibt
   ausschließlich der lesende Statusabruf aktiv. Eine neue Kopplung führt zu
   einem frischen Seitenaufbau, ohne angefangene Aufträge zu wiederholen. */
window.createManagerLink=({status,site,freeze})=>{

 let initial,parked=false,checking=false,reloading=false,timer;
 const validPeer=url=>{
  const match=typeof url==='string'&&url.match(/^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})\/#[-_A-Za-z0-9]{36}$/);
  return !!match&&+match[1]<=65535;
 };
 function waitScreen(error,state=initial){
  if(!parked){
   parked=true;
   freeze();
   document.body.classList.add('await-link');
   const slot=String(initial.slot);
   const other=slot==='1'?'':' --slot '+slot;
   const playback=initial.online;
   const paused=state.pausedAt?.[site()]?.match(/^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/);
   const time=paused?`Pause · ${paused[3]}.${paused[2]}.${paused[1]} · ${paused[4]}:${paused[5]}`:'Vorschau';
   const file='daten/Labor3/spiel-'+slot+'/Manager.fitlink';
   $('linkLobby').innerHTML=`
    <div class="linkIntro">
     <div><small class="eyebrow">Simulator ${esc(initial.simulatorVersion)} · API ${esc(initial.protocol)}</small>
     <h1 id="linkTitle">${playback?'Manager getrennt':'Manager verbinden'}</h1></div>
     <div id="linkState" role="status"></div>
    </div>
    <div class="linkLayout">
     <div class="linkStudio frame">
      <canvas id="studioPreview" aria-hidden="true"></canvas>
      <div class="linkCaption"><b>${icon('pin')} ${esc(site())}</b><span>${time} · Spielstand ${esc(slot)}</span></div>
     </div>
     <section class="frame linkSteps">
      <div class="linkStep ready">
       <div class="linkStepIcon">${icon('check')}</div>
       <div><h2>Simulator bereit</h2>
       <p>Dieses Fenster und das Startfenster des Simulators geöffnet lassen.</p></div>
      </div>
      <div class="linkStep active">
       <div class="linkStepIcon">${icon('play')}</div>
       <div><h2>Manager ${playback?'erneut ':''}starten</h2>
       <p>Öffne im Manager-Ordner den Starter für Spielstand ${esc(slot)}.</p>
       <div class="linkCommand"><small>Windows</small><code>09_Manager.cmd${esc(other)}</code></div>
       <div class="linkCommand"><small>Linux</small><code>sh Manager.sh${esc(other)}</code></div></div>
      </div>
      <div class="linkStep">
       <div class="linkStepIcon">${icon('game')}</div>
       <div><h2>Die Spielwelt öffnet sich automatisch</h2>
       <p>${playback?'Prüfe danach das Protokoll. Die letzte Aktion wird nicht automatisch wiederholt.':'Sobald beide Programme verbunden sind, kannst du die Schicht starten.'}</p></div>
      </div>
      <div class="linkStep lost">
       <div class="linkStepIcon">${icon('stop')}</div>
       <div><h2>Startfenster des Simulators prüfen</h2>
       <p>Wir prüfen die Verbindung weiter. Wenn du den Simulator neu gestartet hast, öffne die aktuelle Adresse aus seinem Startfenster.</p>
       <p>Vor einer Wiederholung der letzten Aktion bitte das Protokoll prüfen.</p></div>
      </div>
     </section>
    </div>
    <details class="frame linkHelp">
     <summary>Manager aus einer anderen Paketkopie verbinden</summary>
     <p>Wähle im Simulator-Ordner die Datei <code>${esc(file)}</code> für diesen Spielstand. Ziehe die Datei unter Windows auf <code>09_Manager.cmd</code> der gewünschten Manager-Version.</p>
     <p>Unter Linux im Manager-Ordner <code>sh Manager.sh --link '/Pfad/zu/Manager.fitlink'</code> mit dem tatsächlichen Dateipfad aufrufen.</p>
     <p>Die Verbindungsdatei enthält einen privaten Zugang. Bitte weder kopieren noch weitergeben.</p>
    </details>`;
   $('linkLobby').hidden=false;
   const preview=window.createWorld($('studioPreview'),()=>{});
   preview.update({site:site(),hour:paused?+paused[4]:9,speed:matchMedia('(prefers-reduced-motion: reduce)').matches?0:1});
   window.scrollTo(0,0);
  }
  const label=error?'Simulator nicht erreichbar':'Warte auf Verbindung';
  if($('linkState').dataset.label!==label){
   $('linkLobby').classList.toggle('lost',!!error);
   $('linkTitle').textContent=error?'Verbindung unterbrochen':initial.online?'Manager getrennt':'Manager verbinden';
   document.title=$('linkTitle').textContent+' · ShapeMyGym';
   $('linkState').dataset.label=label;
   $('linkState').className=error?'lost':'';
   $('linkState').innerHTML=error?label:
    '<span class="signal" aria-hidden="true"><i></i><i></i><i></i></span>'+label;
  }
 }
 function watch(){
  clearTimeout(timer);
  if(!reloading)timer=setTimeout(check,parked?1300:2000);
 }
 async function check(){
  if(checking||reloading)return;
  checking=true;
  try{
   const next=await status();
   if(next.mode!=='server'||next.slot!==initial.slot||next.protocol!==initial.protocol)throw Error();
   if(!next.online)waitScreen(false,next);
   else if(!validPeer(next.peer))throw Error();
   else if(parked||next.generation!==initial.generation||next.peer!==initial.peer){
    // Das Fragment wurde beim ersten Aufruf aus der Adresszeile entfernt.
    // Den Standort und den bereits vorhandenen Startschlüssel im Tab behalten.
    sessionStorage.setItem('sim-site',site());reloading=true;location.reload()
   }
  }catch{waitScreen(true)}
  finally{checking=false;watch()}
 }
 async function start(){
  initial=await status();
  if(initial.mode==='classic')return true;
  if(initial.mode!=='server'||!(/^[1-9]$/).test(initial.slot)||initial.protocol!==1)throw Error('Startadresse oder Schnittstellenversion prüfen.');
  if(!initial.online)waitScreen(false);
  else if(!validPeer(initial.peer))throw Error('Adresse für die Verwaltung prüfen.');
  window.addEventListener('focus',check);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)check()});
  watch();
  return !parked
 }
 return {start,waiting:()=>parked,
   version:()=>initial?.mode==='server'?initial.managerVersion:'',
   target:local=>initial?.mode==='server'?initial.peer:local};
};
