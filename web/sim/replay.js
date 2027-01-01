/* Schichtstudio. Nur Darstellung, Entwurf und Dateiübermittlung. Jede Variante rechnet das Labor. */
'use strict';
window.createRehearsal=({read,api,guard,measures})=>{
 let model=null, world=null, timer=0, step=0;
 const title=code=>read().series.plans.find(p=>p.code===code).title;
 const button=(key,text,cl='',ico='')=>btn('mission:series:replay:'+key,text,cl,ico);
 const metrics={...measures,mails:'Eingegangene Mails',measured:'Messminuten',peopleMinutes:'Personenminuten',
   blocked:'Sperrminuten',reports:'Zutrittsmeldungen',open:'Offene Vorfälle',base:'Ausgangsstand',timeline:'Zeitverlauf'};
 const variants=createVariants();
 const mapFrame=()=>model.frames[step];
 const cleanup=()=>{
   clearInterval(timer);timer=0;world?.destroy();world=null;
   $('dialog').classList.remove('rpWide')
 };
 $('dialog').addEventListener('close',()=>{if(!$('dialog').open){cleanup();model=null;variants.reset()}});
 function setup(code){
  cleanup();model=null;variants.reset();
  const p=read().series.plans.find(p=>p.code===code);
  if(!p)return;
  popup('Schichtstudio · '+read().site,`<div class="rpIntro"><small>Getrennte Testwelt · 01.12.2026 · 09:00 Uhr</small>
    <h2>${esc(p.title)}</h2><p>${esc(p.story)}</p></div>
    <p>Probier Entscheidungen aus und vergleiche die Folgen. Jeder Lauf startet mit frischen Testdaten und dem Manager aus diesem Paket. Dein Spielstand bleibt erhalten.</p>
    ${variants.transfer(read().series.history.find(r=>r.code===code&&r.transfer?.draft),!read().game.running)}
    <div class="rpFields"><label>Startwert<input id="rpSeed" type="number" min="1" max="999999" step="1" required value="42"></label>
     <label>Besetzung<select id="rpShift"><option value="desk">Vor Ort</option><option value="remote" ${code==='gate'?'selected':''}>Ferndienst · Video</option></select></label></div>
    <label>Erste Entscheidungen<select id="rpStyle"><option value="care">Persönlich kümmern</option><option value="quick">Kurz reagieren</option><option value="wait">Alles offen lassen</option></select></label>
    ${button('start:'+code,'Probe starten','accent','play')}
    <small>Im Anschluss kannst du jeden Eingriff und seine Zeit einzeln ändern.</small>
    <div class="rpFile"><label>Schichtprobe oder Sammlung<input type="file" id="rpFile" accept=".json,application/json"></label>
    ${button('load','Datei nachspielen','sm','refresh')}</div>
    <small>JSON aus diesem Standort · Einzelprobe bis 8 KiB oder Sammlung mit 2 bis 4 Läufen bis 32 KiB. Alle Läufe werden neu berechnet.</small>
    <div id="rpLoading" role="status" hidden></div>`)
 }
 function initial(code){
    const plan=read().series.plans.find(p=>p.code===code),seed=$('rpSeed');
    if(!plan||!seed?.reportValidity())return;
    return {format:'studio.replay.1',start:{site:read().site,day:'2026-12-01',profile:'studio327',code,
      seed:seed.valueAsNumber,remote:$('rpShift').value==='remote'},
      choices:plan.steps.filter(s=>s.type==='scene').map(s=>({minute:s.offset,event:s.kind,action:$('rpStyle').value}))}
 }
 function stop(){
   clearInterval(timer);timer=0;
   if($('rpPlay'))$('rpPlay').innerHTML=button('play','Abspielen','sm','play')
 }
 function openRun(result){
    const minute=model&&mapFrame().minute;
    variants.remember();
    cleanup();
    model=result;
    model.prior=variants.previous(model);
    step=model.frames.findIndex(minute==null?x=>x.event:x=>x.minute===minute);
    if(step<0)step=0;
    show()
 }
 function takeover(number){
    const state=read(),row=state.series.history.find(r=>r.number===number);
    if(!row?.transfer?.draft||row.transfer.draft.start.site!==state.site||state.game.running){
      notify('Bitte die Spieluhr anhalten und das Ergebnis erneut öffnen.',true);return
    }
    const box=$('dialog').querySelector('.dialogbody');
    if(!box)return;
    if(!$('rpLoading'))box.insertAdjacentHTML('beforeend','<div id="rpLoading" role="status" hidden></div>');
    cleanup();model=null;variants.reset(row);
    return run({draft:row.transfer.draft})
 }
 function run(data,retry=false){
  return guard(async()=>{
    stop();
    const box=$('rpLoading');
    box.textContent='Eigene Testwelt wird berechnet …';box.hidden=false;

    const files=$('rpFile')?.files, file=files?.[0];
    const dialog=$('dialog');
    try{
     dialog.setAttribute('aria-busy','true');
     if(!data){
       if(!file||file.size>32768)throw Error('Eine Probe bis 8 KiB oder eine Sammlung bis 32 KiB auswählen.');
       const text=await file.text();
       let format;
       try{format=JSON.parse(text)?.format}catch{}
       if(format!=='studio.replay.1'){
         const bundle=variants.parse(text,read(),metrics),verified=[];
         for(const [i,entry] of bundle.runs.entries()){
           if(!dialog.open||!box.isConnected)return;
           box.textContent='Sammlung prüfen · Lauf '+(i+1)+' von '+bundle.runs.length;
           const res=await api('sim.rehearsal',{document:JSON.stringify(entry)});
           if(!res.compared||res.differences.length){
             throw Error('Lauf '+(i+1)+' weicht ab. Die Sammlung wurde nicht übernommen.')
           }
           verified.push(res)
         }
         if(dialog.open&&box.isConnected)openRun(variants.restore(bundle,verified));
         return
       }
       if(file.size>8192)throw Error('Eine Einzelprobe darf höchstens 8 KiB groß sein.');
       data={document:text}
     }
     const res=await api('sim.rehearsal',data);
     if(!dialog.open||!box.isConnected)return;
     variants.add(res,retry?model:null);
     openRun(res);
    }finally{
     dialog.removeAttribute('aria-busy');
     box.hidden=true
    }
  })
 }
 function finalStats(){
   const values=model.file.expected, previous=model.prior;
   return `<div class="rpScores">${['granted','solved','missed','completed','reputation','wait','mails','blocked'].map(k=>{
    const d=previous&&values[k]-previous[k];
    const delta=previous&&d?`<em>${d>0?'+':''}${d}</em>`:'';
    return `<div><span>${metrics[k]}</span><b>${k==='reputation'&&values[k]>0?'+':''}${values[k]}${delta}</b></div>`
   }).join('')}</div>
   <details class="rpDetails"><summary>Alle Messwerte und Vergleich</summary>
   <div class="rpTable"><div><b>Wert</b><b>Aktuell</b><b>${previous?(model.compared?'Soll':'Referenz'):''}</b></div>
    ${Object.entries(metrics).map(([k,label])=>`<div><span>${label}</span><b>${esc(values[k])}</b><span>${previous?esc(previous[k]):''}</span></div>`).join('')}
   </div><small>Die beiden Prüfsummen beschreiben die lokalen Startvorgaben und die beobachteten Schritte. Sie bestätigen keine Herkunft.</small></details>`
 }
 function choices(){
   return model.options.map((o,i)=>{
    const x=model.file.choices[i];
    return `<div class="rpPick">
     <button type="button" class="rpJump" data-cmd="mission:series:replay:jump:${o.minute}"><span>+${o.minute}</span>${esc(o.title)}${icon('arrow')}</button>
     <div class="rpAct"><select id="rpSelect${i}" aria-label="Maßnahme für ${esc(o.title)}">${['care','quick','wait'].map(v=>`<option value="${v}" ${x.action===v?'selected':''}>${esc(o[v]||'Offen lassen')}</option>`).join('')}</select>
     <label>Min. <input id="rpMin${i}" aria-label="Eingriff ab Minute ${o.minute} bis ${o.last}" type="number" step="1" min="${o.minute}" max="${o.last}" value="${x.minute}" required ${x.action==='wait'?'disabled':''}></label></div></div>`
   }).join('')
 }
 function variant(){
  const {start,format}=model.file;
  const choices=[];
  for(const [i,o] of model.options.entries()){
    const action=$('rpSelect'+i).value, field=$('rpMin'+i);
    if(!field.reportValidity())return;
    choices.push({event:o.event,action,minute:action==='wait'?o.minute:field.valueAsNumber})
  }
  return run({draft:{format,start,choices}})
 }
 function difference(){
  if(!model.compared)return model.prior?tag(variants.caption(model),'neutral'):tag('Erster Durchlauf','neutral');
  return model.differences.length?msg('Abweichung bei '+model.differences.map(k=>esc(metrics[k])).join(', '),'warn'):tag('Identisch · 21 Prüfwerte')
 }
 function show(){
  const start=model.file.start, dialog=$('dialog');
  dialog.classList.add('rpWide');
  dialog.querySelector('.section-title h2').textContent='Schichtstudio · '+title(start.code)+' · '+variants.label(model);
  dialog.querySelector('.dialogbody').innerHTML=`<div class="rpHead">
    <div><b>${esc(start.site)} · ${start.remote?'Ferndienst':'Vor Ort'}</b><small>01.12.2026 · Startwert ${start.seed} · Isolierte Probe${start.profile==='studio39'?' · Historische Pausenwertung':''}</small></div>
    <div class="questTools">${difference()}${button('retry','Erneut prüfen','sm','refresh')}${button('save','Probe speichern','sm','save')}</div></div>
    ${variants.bar()}${variants.finish(model)}
    <div class="rpGrid">
     <div class="rpMain"><section class="frame rpMonitor">
      <div class="rpScreen"><canvas id="rpWorld" tabindex="0" aria-label="Schichtprobe, zum Zoomen Plus und Minus verwenden"></canvas></div>
      <div class="rpPanel"><div class="rpClock"><span id="rpTime"></span>
       <span id="rpCount"></span><span id="rpMood"></span></div>
       <div id="rpSteps" role="group" aria-label="Zeitpunkte der Schicht"></div>
       <div class="rpNavi">${button('prev','←','sm')}<span id="rpPlay">${button('play','Abspielen','sm','play')}</span>${button('next','→','sm')}<b id="rpName"></b></div>
      </div></section>
      <div id="rpFocus" role="status"></div><section id="rpVariants" class="frame"></section>
     </div>
     <section class="frame rpSide"><div class="rpTitle"><h2>Deine Entscheidungen</h2><small>Wähle die Maßnahme und die Spielminute.</small></div>
      <div class="rpChoices">${choices()}${button('change','Variante durchspielen','accent','game')}</div>
      <div id="rpUnsaved" hidden>Änderungen noch offen. Erst durchspielen oder <button data-cmd="mission:series:replay:reset">Änderungen verwerfen</button></div>
      <div class="rpTotal"><h3>Schichtbilanz ${model.prior?'· mit Differenz':''}</h3>${finalStats()}</div>${variants.changes(model)}
     </section>
    </div><div id="rpLoading" role="status" hidden></div>
    <small>${model.compared&&model.differences.length?'Die Prüfwerte weichen ab. ':''}Speichern und erneute Prüfung beziehen sich auf den letzten berechneten Durchlauf. Änderungen zuerst durchspielen.</small>`;
  variants.bindGoal(model);
  dialog.scrollTop=0;
  world=window.createWorld($('rpWorld'),zone=>{const o=model.options.find(x=>x.zone===zone);if(o)goto(o.minute)},(type,id)=>world.focus(type,id));
  model.options.forEach((o,i)=>$('rpSelect'+i).onchange=e=>{
   const field=$('rpMin'+i);
   field.disabled=e.target.value==='wait';
   if(field.disabled)field.value=o.minute
  });
  const inputs=dialog.querySelector('.rpChoices');
  const flag=()=>$('rpUnsaved').hidden=!dirty();
  inputs.addEventListener('change',flag);inputs.addEventListener('input',flag);
  frame()
 }
 function dirty(){
   return model.file.choices.some((x,i)=>$('rpSelect'+i).value!==x.action||$('rpMin'+i).valueAsNumber!==x.minute)
 }
 function frame(){
  const f=mapFrame(), start=model.file.start;
  const o=model.options.find(x=>x.event===f.event);
  world.update({site:start.site,speed:matchMedia('(prefers-reduced-motion: reduce)').matches?0:1,unstaffed:start.remote,
    selected:o?.zone||'',hour:+f.time.slice(0,2),minute:+f.time.slice(3),training:{...f.training,elapsed:f.minute},
    incidents:f.cases,extras:f.extras,people:f.training.guests,occupancy:f.physical});
  variants.draw(model,f.minute);
  $('rpTime').textContent=f.time+' Uhr';
  $('rpName').textContent=f.title;
  $('rpCount').textContent=f.physical+' im Studio';
  $('rpMood').textContent='Stimmung '+f.mood+'/100';
  $('rpSteps').innerHTML=model.frames.map((x,i)=>`<button data-cmd="mission:series:replay:jump:${x.minute}" title="${esc(x.title)} · ${x.time} Uhr" aria-label="${esc(x.title)} · ${x.time} Uhr" class="${x.event?'isScene':''}" aria-pressed="${i===step}">${x.minute}</button>`).join('');
  $('rpFocus').innerHTML=`<div>${tag('+'+f.minute+' min','neutral')}<b>${esc(o?.title||f.title)}</b></div>
    <p>${esc(o?.detail||('Bisher '+f.granted+' eingelassen · '+f.solved+' geklärt · '+f.reports+' Zutrittsmeldungen'))}</p>
    ${f.actions?.length?`<strong>${icon('check')} ${esc(f.actions.join(' · '))}</strong>`:''}`;
  model.options.forEach((x,i)=>$('rpSelect'+i).closest('.rpPick').classList.toggle('isHere',x.event===f.event));
 }
 function goto(minute){
  stop();
  const i=model.frames.findIndex(x=>x.minute===minute);
  if(i>=0){step=i;frame()}
 }
 function command(op,arg){
  if(op==='open')return setup(arg);
  if(op==='transfer')return takeover(+arg);
  if(op==='load')return run();
  if(op==='start'){const draft=initial(arg);if(draft)return run({draft});return}
  if(!model||!world)return;
  if(op==='metric'){variants.measure(arg);variants.draw(model,mapFrame().minute);return}
  if(op==='reset'){stop();openRun(model);return}
  if(['choose','save','bundle','retry','solo'].includes(op)&&dirty()){
   notify('Offene Änderungen zuerst durchspielen oder verwerfen.');return
  }
  if(op==='solo'){
    const draft=variants.solo(model,+arg);
    if(draft)return run({draft});
    return
  }
  if(op==='impact'){
    goto(+arg);$('rpWorld').scrollIntoView({block:'center'});return
  }
  if(op==='choose'){
    const selected=variants.select(+arg);
    if(selected&&model!==selected){stop();openRun(selected)}
    return
  }
  if(op==='bundle')return variants.save(model);
  if(op==='save')return download('Schichtprobe-'+model.file.start.site+'-'+model.file.start.code+'.json',model.file);
  if(op==='retry')return run({document:JSON.stringify(model.file)},true);
  if(op==='change')return variant();
  if(op==='jump')return goto(+arg);
  if(op==='play'){
   if(timer)return stop();
   if(step===model.frames.length-1){step=0;frame()}
   $('rpPlay').innerHTML=button('play','Anhalten','sm','pause');
   timer=setInterval(()=>{
    if(!$('rpWorld')||!$('dialog').open){cleanup();return}
    step++;frame();if(step>=model.frames.length-1)stop()
   },2400);
   return
  }
  stop();
  if(op==='prev'||op==='next'){
   step=Math.max(0,Math.min(model.frames.length-1,step+(op==='prev'?-1:1)));frame()
  }
 }
 return {command,transfer:variants.transfer}
};
