/* Vergleich im flüchtigen Schichtstudio. Nur gültige Ergebnisse des Simulators. */
'use strict';
window.createVariants=()=>{
 let goal='mood',trials=[],source=null,count=0,metric='mood',seriesName='Betreuung',number=1,verified=false;
 const categories=['Betreuung','Zutritt','Geräte','Stoßzeit','Wartezeiten','Ferndienst'];
 const format='studio.collection.1';
 const colors=['#274470','#007553','#ad4c00','#8636a3'];
 const measures={mood:'Stimmung',physical:'Personen',solved:'Geklärte Fälle'};
 const prefix='mission:series:replay:';
 const label=t=>t.run?'Variante '+t.run:(source?'Schicht #'+source.number:'Start');
 function reset(row){
  goal='mood';trials=[];source=row||null;count=0;metric='mood';seriesName='Betreuung';number=1;verified=false
 }
 function transfer(row,paused){
  if(!row||row.status==='active')return '';
  const t=row.transfer;
  if(!t?.draft)return msg('Schichtstudio · '+esc(t?.reason||'Frühere Aufzeichnung ohne Zuordnung der Vorfälle. Bitte eine neue Serie spielen.'),'warn');
  const extra=t.outside?`<small>${t.outside} weitere Eingriffe bleiben im Spielstand, etwa Rundgänge oder zusätzliche Vorfälle.</small>`:'';
  return `<div class="rpSource"><small>Schichtstudio · Schicht #${row.number}</small>
   <strong>${t.selected} entschieden · ${t.skipped} offen gelassen</strong>
   <p>Maßnahmen und Spielminuten mit Startwert ${row.seed} und ${row.profile.unstaffed?'Ferndienst':'Personal vor Ort'} in einer eigenen Testwelt ausprobieren.</p>
   ${extra}<small>Die Probe verwendet ein festes Testprofil. Zusätzliche Gäste, Einstellungen und Verwaltungsvorgänge bleiben außen vor.</small>
   ${paused?btn(prefix+'transfer:'+row.number,'Entscheidungen übernehmen','accent','simulation'):'<small>Zuerst die Spieluhr anhalten.</small>'}
  </div>`
 }
 function add(result,replacing){
  verified=false;
  if(replacing){
   const index=trials.indexOf(replacing);
   result.run=replacing.run;
   trials[index]=result
  }else{
   result.run=count++;
   trials.push(result);
   if(trials.length>4)trials.splice(1,1)
  }
 }
 function bar(){
   if(trials.length<2)return '';
   return `<section class="rpBundle" aria-label="Vergleichsreihe">
    <div><b>${trials.length} Läufe zusammen</b><small>${verified?'Je 21 Prüfwerte bestätigt':'Als eigene JSON-Datei behalten'}</small></div>
    <label>Name<select id="rpCategory">${categories.map(c=>`<option ${c===seriesName?'selected':''}>${c}</option>`).join('')}</select></label>
    <label>Nr.<input id="rpNumber" type="number" value="${number}" required min="1" max="999" step="1"></label>
    ${btn(prefix+'bundle','Sammlung speichern','sm','save')}</section>`
 }
 function remember(){
   if(!$('rpCategory'))return;
   const name=$('rpCategory').value,n=$('rpNumber').valueAsNumber;
   if(categories.includes(name))seriesName=name;
   if(Number.isInteger(n)&&n>=1&&n<=999)number=n
 }
 function save(active){
   if(trials.length<2||!$('rpNumber').reportValidity())return;
   remember();
   const name=seriesName+' '+number;
   const obj={format,name,selected:trials.indexOf(active),runs:trials.map(r=>r.file)};
   download('Schichten-'+active.file.start.site+'-'+seriesName+'-'+number+'.json',obj)
 }
 // Nur benannte Standardversuche. Keine übertragenen Gäste, Freitexte, Fallnummern oder Karten.
 function parse(text,state,metrics){
   const fail=()=>{throw Error('Ungültige Sammlung. Bitte eine unveränderte JSON-Datei aus dem Schichtstudio wählen.')};
   const shape=(obj,keys)=>obj&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).length===keys.length&&
       keys.every(k=>Object.prototype.hasOwnProperty.call(obj,k));
   let obj;
   try{obj=JSON.parse(text)}catch{fail()}
   if(!shape(obj,['format','name','selected','runs'])||obj.format!==format||
      !Array.isArray(obj.runs)||obj.runs.length<2||obj.runs.length>4||
      !Number.isInteger(obj.selected)||obj.selected<0||obj.selected>=obj.runs.length||
      typeof obj.name!=='string')fail();
   // Originalformat oder kompakte Kopie. Mehrdeutige Schlüssel werden dadurch zurückgewiesen.
   const raw=text.trim().replace(/\r\n/g,'\n');
   if(raw!==JSON.stringify(obj,null,2)&&raw!==JSON.stringify(obj))fail();
   const [name,n]=obj.name.split(' ');
   if(!categories.includes(name)||!/^[1-9][0-9]{0,2}$/.test(n)||obj.name!==name+' '+n)fail();
   const fields=['site','day','profile','code','seed','remote'],base=obj.runs[0]?.start;
   if(!shape(base,fields)||base.day!=='2026-12-01'||!['studio39','studio327'].includes(base.profile)||
      typeof base.remote!=='boolean'||!Number.isInteger(base.seed)||base.seed<1||base.seed>999999)fail();
   if(base.site!==state.site)throw Error('Die Sammlung gehört zu einem anderen Standort.');
   const plan=state.series.plans.find(p=>p.code===base.code);
   if(!plan)fail();
   const events=plan.steps.filter(s=>s.type==='scene');
   for(const run of obj.runs){
     if(!shape(run,['format','start','choices','expected'])||run.format!=='studio.replay.1'||
       !shape(run.start,fields)||fields.some(k=>run.start[k]!==base[k])||
       !Array.isArray(run.choices)||run.choices.length!==events.length||
       !shape(run.expected,Object.keys(metrics)))fail();
     run.choices.forEach((v,i)=>{
       if(!shape(v,['event','action','minute'])||v.event!==events[i].kind||
          !['wait','care','quick'].includes(v.action)||!Number.isInteger(v.minute)||
          v.minute<events[i].offset||v.minute>=plan.duration)fail()
     });
     for(const [k,v] of Object.entries(run.expected)){
       if(k==='base'||k==='timeline'){
         if(typeof v!=='string'||!/^[a-f0-9]{64}$/.test(v))fail()
       }else if(!Number.isInteger(v)||Math.abs(v)>1000000)fail()
     }
   }
   return {name,number:Number(n),selected:obj.selected,runs:obj.runs}
 }
 function restore(bundle,results){
   reset();
   // Nach vollständigem Einzelabgleich wieder die Varianten miteinander vergleichen.
   results.forEach(r=>add({...r,expected:null,compared:false}));
   seriesName=bundle.name;number=bundle.number;verified=true;
   return trials[bundle.selected]
 }
 function previous(active){
  return active.expected||(trials.length>1?(trials[0]===active?trials[trials.length-1]:trials[0]).file.expected:null)
 }
 function caption(active){
  if(active.compared||trials.length===1)return '';
  return 'Vergleich mit '+label(trials[0]===active?trials[trials.length-1]:trials[0])
 }
 // Nur vollständig berechnete Läufe nehmen teil. Alle Ziele beziehen sich auf das Schichtende.
 const goals={
   mood:['Stimmung','Höchste Stimmung am Schichtende.'],
   service:['Reaktionszeit','Zuerst mehr rechtzeitige, dann mehr geklärte Fälle. Danach zählt die kürzere Reaktionszeit.'],
   reputation:['Ruf','Größter Rufgewinn der ganzen Schicht.'],
   completed:['Trainingspläne','Meiste vollständig geschaffte Trainingspläne.']
 };
 const cup=`<svg class="rpCup" viewBox="0 0 32 32" shape-rendering="crispEdges" aria-hidden="true">
   <path fill="#ffc149" fill-rule="evenodd" d="M3 5h26v8h-2v3h-5v-2h3v-3h2V7H5v4h2v3h3v2H5v-3H3z"/>
   <path fill="#ec9129" d="M8 3h16v13h-2v3h-4v5h4v3H10v-3h4v-5h-4v-3H8z"/>
   <path fill="#ffcc5e" d="M8 2h14v14h-2v2h-8v-2H8zM14 18h2v6h-2zM10 24h9v2h-9z"/>
   <path fill="#fff3c6" d="M7 2h18v2H7zM10 6h2v7h-2zM26 18h2v6h-2zM24 20h6v2h-6zM4 20h2v2H4z"/>
   <path fill="#6fb8b4" d="M8 27h16v3H8z"/>
   <path fill="#d28520" d="M16 7h3v7h-2V9h-1z"/></svg>`;
 function score(t){
   const e=t.file.expected,last=t.frames[t.frames.length-1];
   if(goal==='mood')return {key:[last.mood],display:last.mood+'/100'};
   if(goal==='service'){
     const total=t.file.choices.reduce((sum,c,i)=>sum+(c.action==='wait'?0:c.minute-t.options[i].minute),0);
     return {key:[e.on_time,e.solved,-total],display:e.on_time+' / '+e.solved+' / '+total+' min'}
   }
   return {key:[e[goal]],display:(goal==='reputation'&&e[goal]>0?'+':'')+e[goal]}
 }
 function rank(a,b){
   for(let i=0;i<a.key.length;i++)if(a.key[i]!==b.key[i])return b.key[i]-a.key[i];
   return 0
 }
 function finish(active){
   if(trials.length<2)return '';
   const scores=trials.map(score),best=scores.slice().sort(rank)[0];
   const winners=trials.filter((_,i)=>rank(best,scores[i])===0);
   const title=winners.length===1?label(winners[0])+' liegt vorn':
              winners.length===trials.length?'Alle Läufe gleichauf':winners.length+' Läufe gleichauf';
   const explanation=goal==='service'?'Rechtzeitig / geklärt / Summe der Minuten bis zum Eingriff.':'';
   const options=Object.entries(goals).map(([v,n])=>`<option value="${v}" ${goal===v?'selected':''}>${n[0]}</option>`).join('');
   const cards=trials.map((t,i)=>`<button type="button" class="${winners.includes(t)?'rpWinner':''}" data-cmd="${prefix}choose:${t.run}" aria-pressed="${active===t}">
      <span>${winners.includes(t)?'<i aria-label="Bestwert">★</i> ':''}${label(t)}</span>
      <b>${scores[i].display}</b></button>`).join('');
   return `<section class="rpPodium" aria-label="Schichtziele">
    <div>${cup}<div><label>Ziel<select id="rpGoal">${options}</select></label>
    <strong role="status">${title}</strong></div></div>
    <div class="rpRanks">${cards}</div>
    <small>${goals[goal][1]} ${explanation} Wähle einen Lauf, um seine Entscheidungen zu sehen.</small>
   </section>`
 }
 function bindGoal(active){
   const field=$('rpGoal');
   if(!field)return;
   field.onchange=()=>{
     if(!Object.prototype.hasOwnProperty.call(goals,field.value))return;
     goal=field.value;
     field.closest('.rpPodium').outerHTML=finish(active);
     bindGoal(active);$('rpGoal').focus({preventScroll:true})
   }
 }
 function solo(active,i){
   if(trials.length<2||active===trials[0]||!trials.includes(active)||!Number.isInteger(i)||!active.options[i])return;
   const {format,start,choices}=trials[0].file;
   const c=active.file.choices[i],x=choices[i];
   if(c.action===x.action&&c.minute===x.minute)return;
   return {format,start,choices:choices.map((v,j)=>({...((i===j)?c:v)}))}
 }
 function impact(active,base){
   for(const f of active.frames){
     const x=base.frames.find(frame=>frame.minute===f.minute);
     if(!x)continue;
     const keys={...measures,granted:'Eingelassen',reports:'Meldungen'};
     const diffs=Object.keys(keys).filter(k=>f[k]!==x[k]).map(k=>keys[k]+' '+x[k]+' → '+f[k]);
     if(diffs.length)return `<button type="button" class="rpImpact" data-cmd="${prefix}impact:${f.minute}">
      <b>Erster Unterschied · +${f.minute} min ${icon('arrow')}</b><span>${diffs.join(' · ')}</span></button>`
   }
   return '<small>An den gemeinsamen Zeitpunkten bleiben Stimmung, Personen, geklärte Fälle, Eintritte und Meldungen gleich.</small>'
 }
 function changes(active){
   if(trials.length<2)return '';
   const base=active===trials[0]?trials[trials.length-1]:trials[0];
   const diff=[];
   const changed=active.file.choices.filter((y,i)=>{
      const x=base.file.choices[i];return x.action!==y.action||x.minute!==y.minute
   }).length;
   const isolate=changed>1&&active!==trials[0];
   active.options.forEach((o,i)=>{
     const x=base.file.choices[i],y=active.file.choices[i];
     if(x.action===y.action&&x.minute===y.minute)return;
     const brief=v=>v.action==='wait'?'Offen gelassen':esc(o[v.action])+' · +'+v.minute+' min';
     diff.push(`<div><b>${esc(o.title)}</b>
       <span>${brief(x)}</span>
       <strong>${icon('arrow')} ${brief(y)}</strong>
       ${isolate?btn(prefix+'solo:'+i,'Einzeln testen','sm','play'):''}</div>`)
   });
   return `<section class="rpCompare"><h3>Geänderte Entscheidungen</h3>
    <small>${label(base)} → ${label(active)} · ${diff.length} von ${active.options.length} geändert</small>
    ${changed?impact(active,base):''}
    ${isolate?'<small>Einzeln testen übernimmt nur die gewählte Änderung in den ersten Lauf und berechnet eine neue Variante.</small>':''}
    ${diff.join('')||'<p>Beide Läufe verwenden dieselben Entscheidungen und Spielminuten.</p>'}
    ${source?'<small>Die erste Probe übernimmt deine Entscheidungen. Der freie Spielstand bleibt unverändert.</small>':''}</section>`
 }
 function chart(active,at){
  // Nur beobachtete Zeitpunkte. Am rechten Rand jeder Stufe steht der neu gemessene Wert.
  const maxima=trials.flatMap(t=>t.frames.map(f=>f[metric]));
  const min=metric==='mood'?Math.max(0,Math.floor(Math.min(...maxima)/10)*10-5):0;
  const max=metric==='mood'?Math.min(100,Math.ceil(Math.max(...maxima)/10)*10+5):Math.max(1,...maxima);
  const duration=active.frames[active.frames.length-1].minute;
  const x=m=>34+Math.round(548*m/duration);
  const y=v=>9+Math.round(91*(max-v)/(max-min));
  const pad=[min,max].map(v=>`<path d="M34 ${y(v)}h548" stroke="#bfd3da"/><text x="27" y="${y(v)+4}" text-anchor="end">${v}</text>`).join('');
  const marks=[0,...active.options.map(o=>o.minute),duration].map(m=>`<text x="${x(m)}" y="120" text-anchor="middle">${m}</text>`).join('');
  const traces=trials.map((t,i)=>{
    const pts=t.frames.map((f,n)=>`${n?'H':'M'}${x(f.minute)}${n?'V':' '}${y(f[metric])}`).join('');
    return `<path d="${pts}" fill="none" stroke="${colors[i]}" stroke-linejoin="round" stroke-width="${active===t?3:2}" ${active===t?'':'opacity=".7" stroke-dasharray="4 4"'}/>`
  });
  const selected=traces.splice(trials.indexOf(active),1)[0];
  return `<svg class="rpChart" viewBox="0 0 600 125" role="img" aria-label="${measures[metric]} im Verlauf nach Spielminuten">
    ${pad}${marks}${traces.join('')}${selected}<path d="M${x(at)} 2v102" stroke="#23425f" stroke-dasharray="3 3" stroke-width="1.5"/>
    <circle cx="${x(at)}" cy="${y(active.frames.find(f=>f.minute===at)[metric])}" r="5" stroke="white" stroke-width="2" fill="${colors[trials.indexOf(active)]}"/>
   </svg>`
 }
 function draw(active,at){
   const root=$('rpVariants');
   if(!root)return;
   const cards=trials.map((t,i)=>{
    const exact=t.frames.find(f=>f.minute===at);
    return `<button type="button" aria-pressed="${active===t}" data-cmd="${prefix}choose:${t.run}" style="--trial:${colors[i]}">
      <small>${label(t)}</small><b>${exact?exact[metric]:'–'}${metric==='mood'&&exact?'/100':''}</b>
      <span>${t.file.expected.on_time}/${t.options.length} rechtzeitig</span></button>`
   }).join('');
   root.innerHTML=`<div class="rpPlotHead"><h3>Verlauf · +${at} min</h3><div role="group" aria-label="Messwert">
     ${Object.entries(measures).map(([v,n])=>`<button aria-pressed="${metric===v}" data-cmd="${prefix}metric:${v}">${n}</button>`).join('')}</div></div>
     <div class="rpTrialCards">${cards}</div>${chart(active,at)}
     <small>${trials.length===1?'Ändere die Entscheidungen für einen Vergleich.':'Karte wählen, um diesen Lauf zu öffnen.'} Werte in Stufen je Messzeitpunkt. Ein Strich steht für einen fehlenden Messpunkt. „Rechtzeitig“ gilt für die ganze Schicht.</small>
     <small>Der erste und die drei neuesten Läufe bleiben bis zum Schließen erhalten.</small>`
 }
 function select(key){return trials.find(t=>t.run===key)}
 function measure(key){if(Object.prototype.hasOwnProperty.call(measures,key))metric=key}
 return {finish,bindGoal,solo,reset,transfer,add,previous,caption,draw,select,measure,label,changes,bar,remember,save,parse,restore}
};
