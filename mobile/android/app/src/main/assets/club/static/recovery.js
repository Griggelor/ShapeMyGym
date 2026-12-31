/* Beleg statt Blindwiederholung. Inhalte bleiben bis zur Klärung nur im Speicher des Fensters. */
(()=>{
'use strict';
const {call,dialog,close,toast,caught,icon,token}=ui;
const labels={deletion:'Löschantrag',logWorkout:'Training',booking:'Kursbuchung',message:'Nachricht',followup:'Antwort',read:'Öffnung der Nachricht'};
const tabs={deletion:'privacy',logWorkout:'plan',booking:'courses',message:'mail',followup:'mail',read:'mail'};
const storage=window.clubNative?.store||sessionStorage;
const store='club-pending-v1';
const direct=(name,d)=>call('member.'+name,{version:1,...d});
function restored(){
 try{
  const x=JSON.parse(storage.getItem(store));
  if(x&&Object.prototype.hasOwnProperty.call(labels,x.name)&&typeof x.id==='string'&&/^[a-zA-Z0-9._:-]{8,100}$/.test(x.id))return {id:x.id,name:x.name}
 }catch{}
 storage.removeItem(store);return null
}
window.clubRecovery=finish=>{
 let pending=restored(),running=false;
 function reset(){pending=null;storage.removeItem(store);document.getElementById('rc-note')?.remove()}
 function remind(){
   const screen=document.getElementById('club-content');
   if(!screen||!pending||document.getElementById('rc-note'))return;
   const note=document.createElement('button');
   note.type='button';note.id='rc-note';
   note.textContent=labels[pending.name]+' · Offene Bestätigung prüfen';
   note.onclick=()=>{if(!running)present()};
   screen.prepend(note)
 }
 function present(mode='unknown'){
  if(!pending||!token())return;
  remind();
  const found=mode==='confirmed',missing=mode==='missing',waiting=mode==='waiting';
  const subtitle=found?'Gespeichert':missing?'Noch kein Beleg':waiting?'Verbindung wird geprüft':'Bestätigung fehlt';
  const note=found?'Das Studio hat den Vorgang gespeichert. Du musst ihn nicht erneut senden.':
   missing?'Das Studio hat bisher keine Speicherung bestätigt. '+(pending.body?'Wenn du erneut sendest, bleibt die Vorgangskennung gleich. Dadurch zählt die Änderung nur einmal.':'Nach dem Neuladen liegen die ursprünglichen Eingaben nicht mehr vor. Prüfe den aktuellen Stand im Studio.'):
   waiting?'Bitte warte einen Moment.':'Die Verbindung wurde unterbrochen. Prüfe zuerst, ob das Studio deine Änderung schon gespeichert hat.';
  const m=dialog('Verbindungsprüfung',`<section class="reconcile ${found?'done':''}" data-receipt="${mode}">
    <div class="reconcile-head"><i>${icon(found?'check':'refresh')}</i><div><small>${labels[pending.name]}</small><h3>${subtitle}</h3></div></div>
    <p>${note}</p>
    ${missing&&pending.body?'<button class="primary" data-retry>Dieselbe Änderung erneut senden</button>':''}
    ${found?'':'<button data-check class="'+(missing?'':'primary')+'" '+(waiting?'disabled':'')+'>Speicherstand prüfen</button>'}
    ${found||missing?'<button data-finish class="'+(found?'primary':'ghost')+'">'+(found?'Aktuellen Stand anzeigen':'Ohne erneutes Senden zum Stand')+'</button>':''}
    <small>Es erfolgt keine automatische Wiederholung.</small></section>`);
  m.querySelector('[data-close]').disabled=waiting;
  if(!m.dataset.receiptGuard){
   m.dataset.receiptGuard='1';
   m.addEventListener('cancel',e=>{if(running&&m.querySelector('[data-receipt]'))e.preventDefault()})
  }
  async function act(step){
    if(running||!pending)return;
    const x=pending;
    running=true;
    try{
     if(step==='finish'){
       reset();close();await finish(tabs[x.name]);return
     }
     present('waiting');
     if(step==='retry'&&x.body){
       await direct(x.name,x.body);
       if(x===pending)present('confirmed')
     }else{
       const r=await direct('receipt',{request_id:x.id});
       if(x===pending)present(r.status==='confirmed'?'confirmed':r.status==='unconfirmed'?'missing':'unknown')
     }
    }catch(error){
     if(!token()){reset();return}
     if(step==='retry'&&!error.uncertain){
       reset();close();await finish(tabs[x.name]).catch(caught);
       toast('Änderung abgelehnt. Bitte den aktuellen Stand prüfen.',true)
     }else if(pending){present();toast('Prüfung fehlgeschlagen. Verbindung prüfen.',true)}
     else caught(error)
    }finally{running=false}
  }
  for(const key of ['check','retry','finish']){
    const b=m.querySelector('[data-'+key+']');
    if(b)b.onclick=()=>act(key)
  }
 }
 async function api(name,body={}){
  if(!Object.prototype.hasOwnProperty.call(labels,name))return direct(name,body);
  if(pending){
    present();throw Object.assign(new Error('Offene Bestätigung'),{handled:true})
  }
  const id=body.request_id;
  pending={name,id,body:{...body}};
  try{
   storage.setItem(store,JSON.stringify({name,id}));
   const result=await direct(name,body);
   reset();return result
  }catch(err){
   if(err.uncertain&&token())present();else reset();
   throw err
  }
 }
 return {api,present,reset,remind,open:()=>!!pending}
}
})();
