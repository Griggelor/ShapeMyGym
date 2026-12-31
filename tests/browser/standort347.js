/* Nur synthetische Antworten in Node.js. Die Originalansicht läuft ohne Server oder Browserprofil. */
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');

async function exercise(){
 const source=name=>fs.readFileSync(path.join(__dirname,'../../web/sim',name),'utf8');
 const html=source('twin.html');
 const controls=new Map();
 for(const [,id] of html.matchAll(/\bid="([^"]+)"/g)){
  controls.set(id,{value:'all',classList:{toggle(){}},hidden:false,disabled:false,
    set textContent(text){this.innerHTML=text},get textContent(){return this.innerHTML}})
 }
 for(const [,title] of html.matchAll(/<dialog [^>]+aria-labelledby="([^"]+)"/g)){
  assert.ok(html.includes('<h2 id="'+title+'">'));
 }
 assert.equal((html.match(/<dialog [^>]+aria-labelledby=/g)||[]).length,3);
 controls.set('portrait',{getContext(){return {fillRect(){}}}});
 const field=id=>{assert.ok(controls.has(id),id);return controls.get(id)};
 let poll,mode='ok',resume;
 const downloads=[];
 function snapshot(site){
  return {site,labels:{access:'Leser'},revision:site,active:false,channels:['access'],limit:2000,
   lost:1,events:[{at:'2026-12-27T09:00:00Z',channel:'access',event:'granted',source:'lab',
                   profile:'monthly',id:'1'.repeat(32),alias:''}],
   job:{state:'done',revision:site,until:1,result:{results:[],versions:['A','B'],different:0,skipped:0}}}
 }
 const body=value=>({ok:true,json:async()=>value});
 const sandbox={
  location:{hash:''},sessionStorage:{getItem(){return ''}},
  document:{
   getElementById:field,querySelector(){return null},querySelectorAll(){return []},
   createElement(){return {click(){downloads.push(JSON.parse(this.href))}}}
  },
  async fetch(url,options){
   const data=JSON.parse(options.body);
   if(data.op==='login')return body({session:'probe'});
   assert.equal(data.cmd,'view');
   if(mode==='hold')await new Promise(r=>resume=r);
   else if(mode==='offline')throw Error('Keine Verbindung');
   else if(mode==='wrong')return body(snapshot(data._site==='Nord'?'Sued':'Nord'));
   return body(snapshot(data._site))
  },
  Blob:class {constructor(parts){this.content=parts.join('')}},
  URL:{createObjectURL(blob){return blob.content},revokeObjectURL(){}},
  clearInterval(){},setTimeout(){},setInterval(fn){poll=fn}
 };
 vm.runInNewContext(source('twin.js'),sandbox);
 await new Promise(resolve=>setImmediate(resolve));
 for(const next of ['Sued','Nord']){
  assert.equal(field('report').hidden,false);
  assert.notEqual(field('time').textContent,'');
  const before=downloads.length;
  mode='hold';
  const stale=poll();
  assert.ok(resume);
  mode='offline';
  field('site').value=next;
  const changing=field('site').onchange();
  for(const name of ['time','progress','count','metrics','lost','history','focus','chart','result']){
   assert.equal(field(name).textContent,'',name)
  }
  for(const name of ['power','compare','position','live','files','options','play']){
   assert.equal(field(name).disabled,true,name)
  }
  assert.equal(field('report').hidden,true);
  resume();
  await Promise.all([stale,changing]);
  await field('report').onclick();
  assert.equal(downloads.length,before);
  assert.equal(field('status').textContent,'Verbindung prüfen');
  mode='wrong';await poll();
  assert.equal(field('files').disabled,true);
  assert.equal(field('report').hidden,true);
  mode='ok';await poll();
  assert.equal(field('files').disabled,false);
  assert.equal(field('report').hidden,false);
  await field('report').onclick();
  assert.equal(downloads.length,before+1);
  assert.equal(downloads[before].site,next);
  assert.equal(downloads[before].revision,next);
  assert.equal(downloads[before].state,'done')
 }
 console.log('Zwilling · Standortwechsel in beiden Richtungen mit verspäteter, ausgefallener und fremder Antwort geprüft.')
}
exercise().catch(error=>{console.error(error);process.exitCode=1});
