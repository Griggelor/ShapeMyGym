/* Freier Intervalltimer. Die Uhr und bestätigte Runden bleiben in diesem Fenster.
   Eine Übernahme ist eine einzelne, quittierte Ausdauereingabe der Mitglieder-API. */
(()=>{
'use strict';
const {icon,dialog,close,toast}=window.ui;
const names=['Ergometer','Laufband','Rudergerät'];
const defaults=()=>({index:0,rounds:4,work:45,rest:15});
const stamp=n=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
const button=(act,body,cls='',attrs='')=>`<button type="button" class="${cls}" data-ti="${act}" ${attrs}>${body}</button>`;
const mini=p=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" aria-hidden="true"><path d="${p}"/></svg>`;
const play=mini('M7 4v16l13-8z'),pause=mini('M8 5v14M16 5v14');
const watch=mini('M9 2h6m-3 0v3M5 7 3 5m16 2 2-2M12 9v4l3 2M21 13a9 9 0 1 1-18 0 9 9 0 0 1 18 0');
const route=`<svg class="ti-trail" viewBox="0 0 364 130" preserveAspectRatio="none" aria-hidden="true">
 <circle cx="305" cy="68" r="32" fill="#ffbc69"/>
 <path fill="#3ba08e" d="M0 64L28 35 65 65 100 48 164 83 234 43 272 66 302 57 350 82 364 66V130H0Z"/>
 <path fill="#18796b" d="M0 51L34 82 57 66 138 101 217 75 250 89 323 63 364 83V130H0Z"/>
 <path fill="#0c564e" d="M0 88Q126 133 208 97T364 86V130H0Z"/>
 <path fill="#07423e" d="M0 126Q99 82 191 112T364 102V130H0Z"/>
 <g fill="#093b38">${[[18,82],[40,97],[59,109],[302,103],[334,93],[350,68]].map(([x,y])=>`<path d="M${x} ${y}l-9 22h4l-7 12h10v12h4v-12h10l-7-12h4z"/>`).join('')}</g>
 <path d="M278 27h25m-13-5h10M43 32h22M19 48h14" fill="none" stroke="#abd7be" stroke-width="2"/>
 </svg>`;
const activity=[
 'M4 23a6 6 0 1 0 12 0 6 6 0 1 0-12 0M26 23a6 6 0 1 0 12 0 6 6 0 1 0-12 0M10 23l7-12 5 12H10l6-10h12l-6 10m10 0L26 7h5M14 9h6',
 'M27 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M10 18l4-7h9l5 6h7M22 11l-5 8 8 4 1 7M17 19l-4 6H5',
 'M4 21l5 6h24l5-6H4M21 6a2 2 0 1 0-4 0 2 2 0 1 0 4 0M19 11l1 5 8 5M19 11l8 3 3-4m-3 4L13 28'
];
const device=i=>`<svg viewBox="0 0 42 36" aria-hidden="true"><path d="${activity[i]}" stroke="currentColor" fill="none" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
const runtime=()=>performance.now();
let config=defaults(),record=null,preferred=false,timer=null,focused=null;
function elapsed(x){
 return Math.min(x.limit,x.past+(x.since===null?0:Math.max(0,runtime()-x.since)))
}
const total=x=>x.rounds.reduce((sum,n)=>sum+n,0);
function phase(x,name,seconds=0,run=false){
 x.phase=name;x.limit=seconds*1000;x.past=0;x.since=run?runtime():null
}
function stage(x,accept=true){
 x.rounds.push(accept?Math.floor(x.past/1000):0);
 if(x.rounds.length>=config.rounds)return phase(x,'done');
 if(accept&&config.rest)return phase(x,'rest',config.rest,true);
 phase(x,'ready')
}
function freeze(){
 if(!record||record.since===null)return;
 record.past=elapsed(record);record.since=null;
 if(focused)focused()
}
function detach(){clearInterval(timer);timer=null;focused=null;freeze()}
function hide(){detach();preferred=false}
function clear(){hide();record=null;config=defaults()}
function shortcut(){
 const done=record?.phase==='done';
 const headline=!record?'Intervalltraining':done?'Deine Auswertung':'Timer fortsetzen';
 const note=!record?'Runden und Pausen selbst einstellen':
   names[config.index]+' · '+(done?stamp(total(record))+' aktiv':'Runde '+(record.rounds.length+1)+' von '+config.rounds);
 return `<button type="button" class="ti-short" data-move="interval"><i>${watch}</i>
  <span><b>${headline}</b><small>${note}</small></span>${icon('chev')}</button>`
}
function preparation(page){
 const choice=(k,label,options)=>`<label>${label}<select data-option="${k}">${options.map(n=>
   `<option value="${n}" ${config[k]===n?'selected':''}>${n}${k==='rounds'?'':' s'}</option>`).join('')}</select></label>`;
 const full=stamp(config.rounds*config.work+(config.rounds-1)*config.rest);
 const bound=page.active&&!page.active.paused;
 return `<div class="ti-banner">${route}<small>${watch} Intervalltraining</small><h2>${full}</h2><p>Geplante Dauer mit Pausen</p></div>
  <section class="club-box ti-setup">
   <h2>Dein Gerät</h2>
   <div class="ti-sports">${names.map((s,i)=>button('sport',device(i)+s,'',`data-index="${i}" aria-pressed="${i===config.index}"`)).join('')}</div>
   <div class="ti-choices">
    ${choice('rounds','Runden',[1,2,3,4,5,6,7,8])}
    ${choice('work','Aktiv',[10,15,20,30,45,60,90,120,180])}
    ${choice('rest','Pause',[0,5,10,15,20,30,45,60,90])}
   </div>
   ${button('start',play+'Timer starten','primary club-wide')}
   <small>${window.clubDemo?'Offline-Demo · Deine Runden bleiben in diesem Fenster. Beim Neuladen oder Schließen gehen sie verloren.':
     bound?'Nach dem Timer kannst du die bestätigte Aktivzeit in dein laufendes Training übernehmen.':
     'Der Timer läuft lokal. Für eine spätere Übernahme zuerst das Training im Tagebuch starten oder fortsetzen.'}</small>
   ${!window.clubDemo&&!bound?button('connect',page.active?'Training im Tagebuch fortsetzen':'Training im Tagebuch starten','wk-repeat'):''}
  </section>`
}
function steps(x){
 return `<div class="ti-steps" aria-hidden="true">${Array.from({length:config.rounds},(_,i)=>
   `<i class="${i===x.rounds.length?'at':x.rounds[i]?'yes':x.rounds[i]===0?'no':''}"></i>`).join('')}</div>`
}
function running(x){
 const rest=x.phase==='rest',ready=x.phase==='ready',review=x.phase==='review',active=x.since!==null;
 const label=review?'Runde prüfen':ready?'Bereit?':!active?'Angehalten':rest?'Erholung':'Aktiv';
 const num=x.rounds.length+(rest?0:1);
 const remain=x.limit-elapsed(x);
 const note=review?'Aktivzeit bestätigen':ready?'Nächste Runde':rest?'Bis zur nächsten Runde':'Verbleibend';
 const secs=ready?config.work:review?Math.floor(x.past/1000):Math.ceil(remain/1000);
 return `<section class="ti-stage ${rest?'rest':''}">
  <div class="club-line"><b>${device(config.index)}${names[config.index]}</b><span>Runde ${num} / ${config.rounds}</span></div>
  ${steps(x)}
  <div class="ti-sky">${route}
   <div class="ti-dial">
    <svg viewBox="0 0 204 204" aria-hidden="true"><circle cx="102" cy="102" r="92" stroke="#387368"/>
     <circle cx="102" cy="102" r="80" stroke="#448878" stroke-width="3" stroke-dasharray="1.5 6.87758"/>
     <circle cx="102" cy="102" r="92" class="ti-arc" stroke-linecap="round" stroke-dasharray="578.05"
      stroke-dashoffset="${review||ready?0:578.05*(1-remain/x.limit)}" transform="rotate(-90 102 102)"/></svg>
    <div><small role="status">${label}</small><strong id="ti-clock" role="timer">${stamp(secs)}</strong><small>${note}</small></div>
   </div>
  </div>
  <div class="ti-controls">
   ${review?button('accept',icon('check')+'Runde bestätigen','club-key')+button('repeat','Neu starten'):
     ready?button('next',play+'Runde starten','club-key'):
     button('toggle',active?pause+'Anhalten':play+'Fortsetzen','club-key')+
     (rest?button('skip','Pause beenden'):button('stop','Runde beenden','',remain>x.limit-1000?'disabled':''))}
  </div>
 </section>
 <div class="club-box ti-progress">
  <div class="club-line"><h2>Deine Runden</h2><span class="club-tag">${stamp(total(x))} bestätigt</span></div>
  <div class="ti-list">${trail(x)}</div>
  <small>${review?'Eine bestätigte Runde zählt mit vollen Aktivsekunden.':
    'Beim Verlassen des Timers hält die Uhr an. Dein Tagebuch bleibt unverändert.'}</small>
  <div class="club-line">${button('reset','Verwerfen','club-link')}${!rest?button('skip','Runde auslassen','club-link'):''}</div>
 </div>`
}
function trail(x){
 return Array.from({length:config.rounds},(_,i)=>{
   const n=x.rounds[i],here=i===x.rounds.length&&x.phase!=='rest';
   const measured=here?elapsed(x)/1000:0;
   return `<div><b>${i+1}</b><span><i ${here?'class="ti-current"':''} style="width:${100*(n||measured)/config.work}%"></i></span>
    <small>${n===0?'Ausgelassen':n?stamp(n):here?'Aktuell':stamp(config.work)+' geplant'}</small></div>`
 }).join('')
}
function summary(x,page){
 const done=x.rounds.filter(Boolean).length;
 const status=window.clubDemo?'Offline-Demo · Die Zeiten bleiben bis zum Neuladen in dieser Ansicht.':
  !total(x)?'Keine Aktivzeit bestätigt.':x.saved?'Im Tagebuch gespeichert. Den Abschluss bestätigst du dort.':
  x.sent?'Übernahme noch offen. Prüfe den Beleg, bevor du weitermachst.':
  !x.bound?'Lokaler Timer. Bei der nächsten Runde zuerst im Tagebuch ein Training starten.':
  !page.active||page.active.id!==x.bound?'Das ursprüngliche Training ist nicht mehr offen.':
  page.active.paused?'Für die Übernahme das Training im Tagebuch fortsetzen.':
  'Nur deine bestätigte Aktivzeit wird als ein Ausdauerabschnitt übernommen.';
 const offer=!window.clubDemo&&x.bound&&!x.saved&&total(x)>0&&x.bound===page.active?.id&&!page.active.paused;
 return `<div class="ti-banner">${route}<small>${icon('check')} ${names[config.index]}</small><h2>${stamp(total(x))}</h2>
   <p>${done} von ${config.rounds} Runden bestätigt</p></div>
  <section class="club-box ti-progress">
   <h2>Deine Aktivzeit</h2>
   <div class="ti-list">${trail(x)}</div>
   <small>${status}</small>
   ${x.sent&&!x.saved?button('receipt','Beleg prüfen','primary club-wide'):offer?button('review','Übernahme prüfen','primary club-wide'):''}
   ${button('reset','Neu planen','wk-repeat')}
  </section>`
}
function mount({panel,page,api,run,refresh,tabs,send}){
 detach();preferred=true;
 const draw=()=>{
   clearInterval(timer);timer=null;
   if(!panel.isConnected)return;
   panel.innerHTML=tabs(false,true)+'<div class="ti-wrap">'+(!record?preparation(page):
     record.phase==='done'?summary(record,page):running(record))+'</div>';
   panel.setAttribute('aria-busy','false');
   const scope=panel.querySelector('.ti-wrap');
   scope.onchange=e=>{
     const select=e.target.closest('select[data-option]');
     if(!select||record)return;
     const key=select.dataset.option;
     config[key]=Number(select.value);draw();
     panel.querySelector('[data-option="'+key+'"]').focus({preventScroll:true})
   };
   scope.onclick=e=>{
     const b=e.target.closest('button[data-ti]');
     if(b&&!b.disabled&&scope.isConnected&&panel.closest('[aria-busy=true]')===null)act(b.dataset.ti,b.dataset.index)
   };
   if(record?.since!=null)timer=setInterval(tick,100)
 };
 function tick(){
   if(!panel.isConnected||document.hidden){freeze();return}
   const x=record;
   if(!x||x.since===null)return;
   const passed=elapsed(x),remaining=x.limit-passed;
   if(remaining<=0){
     x.since=null;x.past=x.limit;
     if(x.phase==='rest')phase(x,'ready');else x.phase='review';
     draw();return
   }
   const display=panel.querySelector('#ti-clock');
   const next=stamp(Math.ceil(remaining/1000));
   if(display.textContent!==next)display.textContent=next;
   panel.querySelector('.ti-arc').setAttribute('stroke-dashoffset',578.05*passed/x.limit);
   const current=panel.querySelector('.ti-current');
   if(current)current.style.width=100*passed/x.limit+'%';
   const stop=panel.querySelector('[data-ti=stop]');
   if(stop)stop.disabled=passed<1000
 }
 function review(x){
   run(async()=>{
     const fresh=await api('workout');
     if(!panel.isConnected||record!==x)return;
     if(fresh.active?.id!==x.bound||fresh.active.paused||fresh.active.entries.length>=60){
       toast('Training geändert oder voll. Bitte im Tagebuch prüfen.',true);
       await refresh();return
     }
     const m=dialog('Eintrag bestätigen',`<div class="wk-form">
       <p>Ein Ausdauerabschnitt am ${names[config.index]} mit ${total(x)} Aktivsekunden. Die Pausen zählen nicht mit.</p>
       <small>Im offenen Training ab ${ui.day(fresh.active.started)} · ${fresh.active.started.slice(11,16)} Uhr speichern. Nur Testdaten verwenden.</small>
       <button id="ti-save" class="primary">Im Tagebuch speichern</button><button data-close>Zurück</button></div>`);
     const save=m.querySelector('#ti-save');
     save.onclick=()=>run(async()=>{
       if(record!==x||x.sent||x.saved||!save.isConnected||!m.open)return;
       const request_id=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
       x.sent=request_id;
       try{
         await api('logWorkout',{step:'add',id:x.bound,revision:fresh.revision,kind:'cardio',
             name:names[config.index],seconds:total(x),meters:0,request_id});
         x.saved=true;close();await refresh()
       }catch(error){
         if(!error.uncertain)x.sent=null;
         if(record===x&&panel.isConnected)draw();
         throw error
       }
     })
   })
 }
 function act(action,index){
   const x=record;
   if(!x){
     if(action==='sport'){config.index=Number(index);draw();return}
     if(action==='connect'&&!window.clubDemo)return send(page.active?'resume':'start');
     if(action==='start'){
       record={rounds:[],bound:!window.clubDemo&&page.active&&!page.active.paused?page.active.id:null};
       phase(record,'work',config.work,true);draw();
       const stage=panel.querySelector('.ti-stage');
       const box=stage.getBoundingClientRect();
       if(box.top<0||box.bottom>innerHeight-80)stage.scrollIntoView({block:'start'})
     }
     return
   }
   if(action==='reset'){
     const m=dialog('Zurück zur Auswahl?',`<div class="wk-form"><p>Die lokale Auswertung und alle laufenden Zeiten gehen verloren. Bereits gespeicherte Tagebucheinträge bleiben erhalten.</p><button class="danger" id="ti-reset">Auswertung verwerfen</button><button data-close>Abbrechen</button></div>`);
     m.querySelector('#ti-reset').onclick=()=>{detach();record=null;close();focused=draw;draw()};
     freeze();return
   }
   if(x.phase==='done'){
     if(window.clubDemo||x.saved||!x.bound||!total(x))return;
     if(action==='review'&&!x.sent)return review(x);
     if(action==='receipt'&&x.sent)return run(async()=>{
       const r=await api('receipt',{request_id:x.sent});
       if(r.status==='confirmed')x.saved=true;
       else toast('Noch kein Beleg. Bitte die offene Bestätigung oder das Tagebuch prüfen.',true);
       if(panel.isConnected)draw()
     });
     return
   }
   if(action==='toggle'&&['work','rest'].includes(x.phase)){
     if(x.since!==null)return freeze();
     x.since=runtime()
   }else if(action==='stop'&&x.phase==='work'&&elapsed(x)>=1000){
     x.past=elapsed(x);x.since=null;x.phase='review'
   }else if(action==='skip'){
     if(x.phase==='rest')phase(x,'ready');else stage(x,false)
   }else if(action==='accept'&&x.phase==='review')stage(x);
   else if((action==='next'&&x.phase==='ready')||(action==='repeat'&&x.phase==='review'))phase(x,'work',config.work,true);
   else return;
   draw()
 }
 focused=draw;draw()
}
window.clubInterval=Object.freeze({mount,detach,clear,hide,freeze,shortcut,prefer:()=>{preferred=true},preferred:()=>preferred})
})();
