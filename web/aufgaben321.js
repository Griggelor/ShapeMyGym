(()=>{
'use strict';
const {esc:E,token,site,icon}=ui;
const filters=[['all','Alle Aufgaben'],['open','Offen'],['late','Überfällig'],['urgent','Dringend'],
               ['free','Ohne Zuständigkeit'],['mine','Meine offenen'],['closed','Erledigt']];
const fresh=()=>({filter:'all',page:0,query:''});
let selected=fresh(),pending=null,visible=[];
function pause(reset=false){
 pending?.abort();
 pending=null;
 visible=[];
 if(reset)selected=fresh();
}
function render(){
 return `<div id="aufgaben321" class="stack">
  <form class="a321-filter">
   <label>Ansicht<select name="filter">${filters.map(([v,n])=>`<option value="${v}" ${v===selected.filter?'selected':''}>${n}</option>`).join('')}</select></label>
   <label>Suche<input name="query" type="search" autocomplete="off" maxlength="100" placeholder="Titel oder Zuständigkeit" value="${E(selected.query)}"></label>
   <button type="submit">Suchen</button><button type="reset" class="ghost">Zurücksetzen</button>
  </form>
  <div class="a321-result stack" aria-busy="true"><p class="muted" role="status">Aufgaben werden geladen …</p></div>
 </div>`
}
function pager(b,top){
 const last=Math.max(1,Math.ceil(b.count/b.pageSize));
 const start=b.page*b.pageSize+1,end=start+b.tasks.length-1;
 const range=b.count?`${start}–${end} von ${b.count}`:'Keine Treffer';
 return `<div class="row between a321-pages">
 <span class="small" ${top?'role="status"':''}><strong>${range}</strong>${top?` · ${b.summary.open} offen am Standort`:''}</span>
 ${last>1?`<div class="row">
   <button class="sm" type="button" data-turn="-1" ${b.page?'':'disabled'}>Zurück</button>
   <span class="small">Seite ${b.page+1} von ${last}</span>
   <button class="sm" type="button" data-turn="1" ${b.page+1>=last?'disabled':''}>Weiter</button>
 </div>`:''}</div>`
}
function bind(s,renderRows){
 const host=document.getElementById('aufgaben321');
 const form=host.querySelector('form'),out=host.querySelector('.a321-result');
 const loc=s.ctx.site,session=token();
 const active=()=>host.isConnected&&loc===site()&&session===token();
 async function load(q){
  if(!active()||host.inert)return;
  pause();
  selected=q;
  const controller=pending=new AbortController();
  const valid=()=>active()&&pending===controller;
  out.setAttribute('aria-busy','true');
  out.innerHTML='<p class="muted" role="status">Aufgaben werden geladen …</p>';
  const timer=setTimeout(()=>controller.abort(),15000);
  try{
   // Erst nach der Prüfung des aktuellen Aufrufs darf auch ein Sitzungsfehler
   // das Konto wechseln. Frühere Filter und Standorte haben hier keine Wirkung.
   const response=await fetch('/api/v1',{method:'POST',signal:controller.signal,redirect:'error',
    headers:{'X-Start':sessionStorage.getItem('launch'),'X-Session':session,'Content-Type':'application/json'},
    body:JSON.stringify({op:'studio.task_page',_site:loc,...q})});
   if(!valid())return;
   if(response.status===401){
    ui.auth('','Nord');ui.close();document.getElementById('root').textContent='';
    await window.fitLogin();
    if(!token())ui.issue({code:'SESSION',error:'Die Sitzung ist beendet. Bitte erneut anmelden.'});
    return;
   }
   const b=await response.json();
   if(!valid())return;
   if(!response.ok){
    out.innerHTML='<button data-retry type="button">Erneut laden</button>';
    ui.issue(b,'studio.task_page');return
   }
   if(controller.signal.aborted||b.site!==loc||b.filter!==q.filter||b.query!==q.query||
      !Array.isArray(b.tasks)||b.tasks.some(t=>t.site!==loc)||!Number.isSafeInteger(b.count)||
      !Number.isSafeInteger(b.page)||!Number.isSafeInteger(b.pageSize)||!Number.isSafeInteger(b.summary.open))throw Error();
   selected={filter:q.filter,query:q.query,page:b.page};
   out.innerHTML=pager(b,true)+(b.tasks.length?renderRows(b.tasks,b.today):'<p class="muted">Keine Aufgaben für diese Auswahl.</p>')+
                 (b.count>b.pageSize?pager(b,false):'');
   visible=b.tasks;
   const badge=document.querySelector('nav [data-go="tasks"] .counter');
   if(badge){badge.hidden=!b.summary.open;badge.textContent=b.summary.open}
   if(q.focusId){
    const target=out.querySelector('[data-task="'+q.focusId+'"]');
    if(!target){ui.toast('Eintrag nicht mehr verfügbar.');return}
    target.classList.add('op-selected');
    target.tabIndex=-1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'center'})
   }
  }catch{
   if(valid())out.innerHTML=`<div class="row between"><p role="alert">Die Aufgaben konnten nicht geladen werden. Bitte die Verbindung prüfen.</p>
    <button data-retry type="button">Erneut laden ${icon('refresh')}</button></div>`;
  }finally{
   clearTimeout(timer);
   if(valid()){pending=null;out.setAttribute('aria-busy','false')}
  }
 }
 const search=()=>load({filter:form.elements.filter.value,page:0,query:form.elements.query.value.trim()});
 form.onsubmit=e=>{e.preventDefault();search()};
 form.elements.filter.onchange=search;
 form.onreset=e=>{
  e.preventDefault();form.elements.filter.value='all';form.elements.query.value='';search()
 };
 out.onclick=e=>{
  const button=e.target.closest('button');
  if(!button||button.disabled)return;
  if(button.hasAttribute('data-retry'))load(selected);
  if(button.dataset.turn){
   const next=selected.page+Number(button.dataset.turn);
   form.elements.query.value=selected.query;
   load({...selected,page:next});
   host.scrollIntoView({block:'start'})
  }
 };
 load(selected)
}
function open(focusId){
 selected={...fresh(),focusId};
 return ui.go('tasks')
}
window.modules.aufgaben321={pause,render,bind,open,current:id=>visible.find(t=>t.id===id)};
})();
