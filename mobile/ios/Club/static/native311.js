/* Ausschließlich für gebündelte App-Fenster. Keine URLs, Sitzungs- oder Dateipfade im Protokoll. */
(()=>{
'use strict';
const allowed=new Set('link signin logout home ticket receipt booking calendar inbox message read followup workout logWorkout progress privacy exportData deletion'.split(' '));
const android=window.AndroidBridge,ios=window.webkit?.messageHandlers?.shapemygym;
const attached=!!(android||ios),pending=new Map(),memory=new Map();
let number=0,mode='';
const store={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v),
 removeItem:k=>memory.delete(k),clear:()=>memory.clear()};
const failure=()=>Error('Geräteantwort fehlt');
window.shapemygymNativeResult=(id,status,body)=>{
 const done=pending.get(id);
 if(done)done(status,body)
};
function send(op,body,signal){
 return new Promise((resolve,reject)=>{
  if(!attached||signal?.aborted||pending.size>=12||number>=2147483647)return reject(failure());
  const id=++number,abort=()=>done(0),timer=setTimeout(abort,op==='file'?120000:21000);
  function done(status,obj){
   clearTimeout(timer);pending.delete(id);
   signal?.removeEventListener('abort',abort);
   if(!Number.isInteger(status)||status<200||status>599||!obj||typeof obj!=='object'||Array.isArray(obj)||
     'device' in obj||'session' in obj)return reject(failure());
   resolve({ok:status===200,status,json:async()=>obj})
  }
  pending.set(id,done);signal?.addEventListener('abort',abort,{once:true});
  try{
   const json=JSON.stringify({id,op,body});
   if(android)android.send(json);else ios.postMessage(json)
  }catch{abort()}
 })
}
async function boot(){
 const r=attached?await send('boot',{}):null;
 const data=r?await r.json():{mode:'demo',connected:false};
 if((r&&!r.ok)||!['demo','live'].includes(data.mode)||typeof data.connected!=='boolean')throw failure();
 mode=data.mode;window.clubDemo=mode==='demo';
 return window.clubDemo||data.connected
}
function sample(op,b){
 const s=window.clubSample;
 let value;
 if(op==='home')value=s.home;
 if(op==='workout')value=s.workouts[b.before||'first'];
 if(op==='progress'){
   const series=s.trends[b.days];
   if(series)value=series[b.exercise||'first']
 }
 if(!value)window.ui.toast('Offline-Demo · Änderungen sind nur mit dem Manager möglich.',true);
 return {ok:!!value,status:value?200:403,json:async()=>value?JSON.parse(JSON.stringify(value)):
   {error:'Die Offline-Demo zeigt Beispieldaten. Zum Speichern und für Zutrittscodes die App mit dem Testmanager verbinden.'}}
}
async function request(op,body,signal){
 if(!mode||!allowed.has(op))throw failure();
 if(mode==='demo')return sample(op,body);
 const r=await send(op,body,signal);
 if((op==='link'||op==='signin')&&r.ok&&(await r.json()).connected!==true)throw failure();
 return r
}
async function share(kind,text){
 if(mode!=='live'||!['json','ics'].includes(kind)||typeof text!=='string')throw failure();
 const r=await send('file',{kind,text});
 if(!r.ok||!(await r.json()).ok)throw Error('Datei konnte nicht übergeben werden.')
}
function exit(){
 if(attached)send('exit',{}).catch(()=>ui.toast('Bitte die App erneut öffnen.',true));
 else location.reload()
}
window.clubNative=Object.freeze({boot,request,share,exit,store,attached})
})();
