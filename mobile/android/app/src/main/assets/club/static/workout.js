/* Trainingsbuch der Mitgliedervorschau. Nur bestätigte Einträge aus der API anzeigen. */
(()=>{
'use strict';
const {esc:E,icon:I,day,close,dialog,caught}=window.ui;
const art=`<svg class="wk-art" viewBox="0 0 170 150" aria-hidden="true">
 <circle cx="92" cy="78" r="61" fill="#157264"/>
 <path d="M12 92l47-47m-25 91 102-102m-22 102 47-47" stroke="#33937d" stroke-width="1.5" stroke-linecap="round"/>
 <circle cx="126" cy="34" r="19" fill="#ffd38d"/>
 <ellipse cx="93" cy="126" rx="72" ry="9" fill="#073635"/>
 <g transform="translate(95 49) rotate(12 17 42)">
  <rect x="12" y="-6" width="17" height="12" rx="2" fill="#baebdd"/>
  <rect x="6" y="1" width="30" height="12" rx="3" fill="#0b3239"/>
  <path fill="#ff8250" d="M7 12H35L42 25V73Q42 80 35 80H7Q0 80 0 73V25Z"/>
  <path fill="#ffad6e" d="M7 12H23L21 23V80H7Q0 80 0 73V25Z"/>
  <path d="M2 32H41M2 56H41" stroke="#ee6b41" stroke-width="3"/>
  <path fill="#fff1d2" d="M23 34L14 46H20L18 54L28 42H22Z"/>
 </g>
 <path d="M37 89C15 37 103 37 81 89" fill="none" stroke="#a8f4ce" stroke-width="11"/>
 <path d="M38 124A33 30 0 1 1 80 124Q77 127 72 127H46Q41 127 38 124" fill="#73d9b2"/>
 <path d="M38 124A33 30 0 0 1 71 74Q37 86 55 127H46Q41 127 38 124" fill="#b9fad0"/>
 <circle cx="65" cy="99" r="15" fill="#1b846f"/>
 <path d="M57 104l6-11h5l-6 11zm8 0 6-11h4l-2 4h-1l-1 2h2l-2 3h-1l-1 2z" fill="#bbffcd"/>
 <path d="M51 18V32M44 25H58M143 72V82M138 77H148" stroke="#bafdd2" stroke-width="2.5" stroke-linecap="round"/>
 </svg>`;
const mini=p=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" aria-hidden="true"><path d="${p}"/></svg>`;
const glyphs={strength:I('equipment'),cardio:mini('M2 12h5l3-9 4 18 3-9h5'),
 pause:mini('M8 5v14M16 5v14'),start:mini('M6 4v16l13-8z'),
 edit:mini('M5 15 16 4l4 4L9 19l-5 1zm9-9 4 4'),finish:mini('M4 13l5 5L20 6')};
const button=(k,label,cls='',attrs='')=>`<button type="button" class="${cls}" data-wk="${k}" ${attrs}>${label}</button>`;
const amount=(n,one,many)=>n+' '+(n===1?one:many);
const pad=n=>String(n).padStart(2,'0');
const time=s=>s>=3600?`${Math.floor(s/3600)}:${pad(Math.floor(s/60)%60)}:${pad(s%60)}`:`${pad(Math.floor(s/60))}:${pad(s%60)}`;
const span=s=>s<60?s+' s':Math.floor(s/60)+' min'+(s%60?' '+s%60+' s':'');
const date=s=>day(s)+' · '+s.slice(11,16)+' Uhr';
const num=n=>n.toLocaleString('de-DE',{maximumFractionDigits:3});
const kg=g=>num(g/1000)+' kg';
const km=m=>m<1000?m+' m':num(m/1000)+' km';
const reps=x=>x+' Wdh.';
const line=x=>x.kind==='strength'?reps(x.reps)+(x.grams?' × '+kg(x.grams):' · ohne Zusatzgewicht'):
 span(x.seconds)+(x.meters?' · '+km(x.meters):'');
const symbol=x=>`<span class="wk-symbol ${x.kind}">${glyphs[x.kind]}</span>`;
const unique=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
function tabs(stats,interval=false){
 return `<div class="wk-switch" role="group" aria-label="Trainingsbereich">${button('book','Tagebuch','',`aria-pressed="${!stats&&!interval}"`)}${button('stats','Fortschritt','',`aria-pressed="${stats}"`)}${button('interval','Intervalle','',`aria-pressed="${interval}"`)}</div>`
}
const compact=s=>s.slice(8,10)+'.'+s.slice(5,7)+'.';
const duration=s=>s<3600?span(s):Math.floor(s/3600)+' h'+(s%3600?' '+span(s%3600):'');
function period(summary){
 const size=summary.days===7?1:7,buckets=[];
 for(let i=0;i<summary.days;i+=size){
   const segment=summary.daily.slice(i,i+size);
   const count=segment.reduce((a,x)=>a+x.count,0);
   buckets.push({count,from:segment[0].date,to:segment[segment.length-1].date})
 }
 const top=Math.max(1,...buckets.map(x=>x.count));
 const count=buckets.reduce((a,x)=>a+x.count,0);
 const elapsed=summary.daily.reduce((a,x)=>a+x.elapsed,0);
 const delta=count-summary.previous.count;
 return `<div class="wk-range">${[7,28,84].map(n=>button('range',n+' Tage','',`data-days="${n}" aria-pressed="${summary.days===n}"`)).join('')}</div>
  <section class="wk-report">
   <div class="club-line"><small>${compact(buckets[0].from)} – ${day(buckets[buckets.length-1].to)}</small><span class="wk-delta">${delta>0?'+':''}${delta} zur Vorperiode</span></div>
   <h2>${amount(count,'Einheit','Einheiten')}</h2>
   <p>${duration(elapsed)} aktiv · ${amount(summary.daily.filter(x=>x.count).length,'Trainingstag','Trainingstage')}</p>
   <div class="wk-bars" aria-label="Abgeschlossene Einheiten">${buckets.map(x=>{
     const title=compact(x.from)+(size===7?' – '+compact(x.to):'')+' · '+amount(x.count,'Einheit','Einheiten');
     const label=size===1?new Date(x.from+'T12:00Z').toLocaleDateString('de-DE',{weekday:'short',timeZone:'UTC'}).slice(0,2):compact(x.from);
     return `<div title="${title}" role="img" aria-label="${title}"><b>${x.count}</b><i style="height:${x.count?Math.max(4,Math.round(51*x.count/top)):2}px"></i>${buckets.length<10?`<small>${label}</small>`:''}</div>`
   }).join('')}</div>
   <p class="wk-chart-note">${size===1?'Pro Tag':'Je 7 Tage'} · zuvor ${amount(summary.previous.count,'Einheit','Einheiten')} in ${summary.days} Tagen</p>
  </section>`
}
function exercise(summary,metric,index){
 const points=summary.points;
 if(!points.length)return `<section class="club-box wk-curve"><h2>Noch keine Übungen</h2><p class="club-hint">Wähle einen längeren Zeitraum oder schließe ein Training ab.</p></section>`;
 const pick=summary.exercises.find(o=>o.key===summary.selected),lift=pick.kind==='strength';
 const measures=lift?[['reps','Wiederholungen',reps],['maxGrams','Max. Gewicht',kg]]:[['seconds','Dauer',span],['meters','Strecke',km]];
 const [key,label,format]=measures[metric];
 const current=points[index],first=points[0],last=points[points.length-1];
 const values=points.map(p=>p[key]),upper=Math.max(1,...values),delta=last[key]-first[key];
 const abs=s=>Date.parse(s+'T12:00Z');
 const coords=points.map(x=>[points.length===1?150:12+276*(abs(x.date)-abs(first.date))/(abs(last.date)-abs(first.date)),107-87*x[key]/upper]);
 const path='M'+coords.map(([x,y])=>x.toFixed(2)+' '+y.toFixed(2)).join('L');
 const desc=lift?reps(current.reps)+' · max. '+kg(current.maxGrams):span(current.seconds)+' · '+km(current.meters);
 const trend=delta?(delta>0?'+':'−')+format(Math.abs(delta)):'Unverändert';
 const step=(d,label,disabled)=>button(d,mini(d==='prevPoint'?'M15 5l-7 7 7 7':'M9 5l7 7-7 7'),'',`aria-label="${label}" ${disabled?'disabled':''}`);
 return `<section class="club-box wk-curve">
   <div class="club-line"><h2>Deine Übung</h2><small>${amount(points.length,'Tag','Tage')}</small></div>
   <div class="wk-exercise">${symbol(pick)}<select id="wk-exercise" aria-label="Übung für den Vergleich">${summary.exercises.map(o=>`<option value="${o.key}" ${o===pick?'selected':''}>${E(o.name)} · ${o.kind==='strength'?'Kraft':'Ausdauer'}</option>`).join('')}</select></div>
   ${summary.truncated?'<small>Die 120 häufigsten Übungen im Zeitraum.</small>':''}
   <div class="wk-metric">${measures.map((m,i)=>button('measure',m[1],'',`aria-pressed="${metric===i}" data-index="${i}"`)).join('')}</div>
   <div class="club-line wk-label"><strong>${format(last[key])}</strong><span class="club-tag">${points.length===1?'Erster Wert':trend}</span></div>
   <small>${points.length===1?'Noch kein Vergleich möglich.':'Letzter Wert und Änderung seit '+day(first.date)}</small>
   <svg class="wk-line" viewBox="0 0 300 116" role="img" aria-label="${label} pro Trainingstag, Werte mit den Pfeiltasten darunter wählen">
    <defs><linearGradient id="wk-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="#73e8b3" stop-opacity=".55"/><stop offset="100%" stop-color="#a1f0cc" stop-opacity=".08"/></linearGradient></defs>
    <path d="M12 20H288M12 63.5H288M12 107H288" stroke="#d4e6df" stroke-dasharray="3 4"/>
    ${points.length>1?`<path d="${path}L288 107H12Z" fill="url(#wk-fill)"/><path d="${path}" fill="none" stroke="#067858" stroke-width="2.8" stroke-linejoin="round"/>`:''}
    ${coords.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="3.6" fill="white" stroke="#067858" stroke-width="2"><title>${day(points[i].date)} · ${format(values[i])}</title></circle>`).join('')}
    <g transform="translate(${coords[index].join(' ')})"><path d="M0 0V${107-coords[index][1]}" stroke="#dc7e20" stroke-dasharray="3 3"/><circle r="8" fill="#ffb452" stroke="white" stroke-width="2"/></g>
   </svg>
   <div class="club-line"><small>${compact(first.date)}</small><small>${points.length>1?compact(last.date):''}</small></div>
   <div class="wk-point">${step('prevPoint','Vorheriger Trainingstag',index===0)}
    <div aria-live="polite"><b>${day(current.date)}</b><small>${desc}</small><small>${amount(current.sets,lift?'Satz':'Abschnitt',lift?'Sätze':'Abschnitte')} · ${amount(current.count,'Einheit','Einheiten')}</small></div>
    ${step('nextPoint','Nächster Trainingstag',index===points.length-1)}</div>
   <p class="club-hint">${lift?'Alle Wiederholungen und das höchste Zusatzgewicht je Trainingstag.':'Erfasste Dauer und Strecke je Trainingstag. Ohne Streckenangabe werden 0 m gezählt.'} Nur abgeschlossene Einheiten.</p>
 </section>`
}
function suggestions(w){
 const t=w.template;
 if(!t)return '';
 const remaining=t.pending.length;
 const pick=e=>button('suggest',symbol(e)+`<span><b>${E(e.name)}</b><small>${line(e)}</small></span>`+I('plus'),'wk-entry',`data-number="${e.number}"`);
 return `<section class="club-box wk-template"><div class="club-line"><h2>Deine Vorlage</h2><span class="club-tag">${t.total-remaining} von ${t.total}</span></div>
   <small>Training vom ${day(t.finished)} · ${remaining?'Vorschläge':'Alle eingetragen'}</small>
   ${remaining&&!w.paused&&w.entries.length<60?pick(t.pending[0])+(remaining>1?`<details><summary>Weitere Vorschläge (${remaining-1})</summary>${t.pending.slice(1).map(pick).join('')}</details>`:''):''}
 </section>`
}
function render(data){
 const plan=data.plan?`<small>Stand ${day(data.plan.created)}</small><p class="club-text">${E(data.plan.body)}</p>`:
  '<p class="club-hint">Dein Studio hat noch keinen Trainingsplan hinterlegt.</p>';
 return `<p class="club-sr" id="wk-feedback" role="status"></p><div id="wk-panel" aria-busy="true"><p role="status">Training wird geladen …</p></div>
  <section class="club-box wk-plan"><h2>Aktueller Trainingsplan</h2>${plan}</section>`
}
function hero(page){
 const w=page.active;
 if(!w)return `<section class="wk-hero">${art}<small>Mein Trainingsbuch</small>
  <h2>${page.total?amount(page.total,'Einheit','Einheiten'):'Erste Einheit'}</h2>
  <p>${page.total?'Bisher abgeschlossen':'Kraft & Ausdauer'}</p>
  ${window.clubDemo?button('interval',glyphs.start+'Intervalle starten','club-key'):button('start',glyphs.start+'Training starten','club-key')}</section>`;
 const change=w.paused?button('resume',glyphs.start+'Fortsetzen','club-key'):button('pause',glyphs.pause+'Pause','club-key');
 return `<section class="wk-hero wk-live">${art}<small class="wk-status ${w.paused?'wk-pause':''}">${w.paused?'Pausiert':'Training läuft'}</small>
  <h2>${time(w.elapsed)}</h2><p>Aktivzeit · Stand ${page.at.slice(11,16)} Uhr</p>
  <div class="wk-buttons">${change}${w.entries.length?button('finish',glyphs.finish+'Abschließen','wk-done'):''}</div></section>`
}
function entry(x,interactive=false){
 const text=`${symbol(x)}<span><b>${E(x.name)}</b><small>${line(x)}</small></span>`;
 return interactive?button('edit',text+glyphs.edit,'wk-entry',`data-number="${x.number}" aria-label="${E(x.name)} · ${line(x)} bearbeiten"`):
  `<div class="wk-entry">${text}</div>`
}
function active(w){
 const items=w.entries;
 const add=items.length>=60?'<p class="club-hint">60 Einträge erreicht. Zum Ergänzen eine neue Einheit starten.</p>':
  `<div class="wk-buttons">${button('add',I('plus')+'Kraft','primary','data-kind="strength"')}${button('add',I('plus')+'Ausdauer','primary','data-kind="cardio"')}</div>`;
 return `<section class="club-box wk-current"><div class="club-line"><h2>Diese Einheit</h2>
  <span class="club-tag">${amount(items.length,'Eintrag','Einträge')}</span></div>
  ${w.paused?'<p class="club-hint">Setze das Training fort, um Einträge zu ändern.</p>':add}
  ${!w.paused&&items.length&&items.length<60?button('repeat','Letzten Eintrag wiederholen','wk-repeat'):''}
  ${items.length?items.slice().reverse().map(x=>entry(x,!w.paused)).join(''):
    '<p class="club-hint">Erfasse jeden Satz oder Abschnitt einzeln. Verwende nur Testdaten.</p>'}
  <div class="club-line wk-bottom"><small>Start · ${date(w.started)}</small>${button('discard','Verwerfen','club-link')}</div></section>`
}
function progress(x){
 const last=x.previous;
 const lift=x.kind==='strength';
 const values=y=>lift?reps(y.reps)+(y.maxGrams?' · max. '+kg(y.maxGrams):''):
    span(y.seconds)+(y.meters?' · '+km(y.meters):'');
 const metric=lift?'reps':'seconds',format=lift?reps:span;
 const diff=last?x[metric]-last[metric]:0;
 const delta=!last?'Erstmals':!diff?'Gleich':(diff>0?'+':'−')+format(Math.abs(diff));
 const max=Math.max(x[metric],last?.[metric]||0);
 const bar=y=>`<rect width="${100*y[metric]/max}" height="5" x="0" y="${y===x?0:8}" fill="${y===x?'#068265':'#b8cfc6'}" rx="1"/>`;
 return `<div class="wk-progress"><div class="club-line"><b>${E(x.name)}</b><span class="club-tag">${delta}</span></div>
  <span>${amount(x.sets,lift?'Satz':'Abschnitt',lift?'Sätze':'Abschnitte')} · ${values(x)}</span>
  ${last?`<svg viewBox="0 0 100 13" width="100%" height="13" preserveAspectRatio="none" aria-hidden="true">${bar(x)+bar(last)}</svg>
   <small>Am ${day(last.finished)} · ${values(last)}</small>`:''}</div>`
}
function history(page){
 if(!page.total)return '';
 return `<section class="club-box wk-history"><div class="club-line"><h2>Dein Verlauf</h2><span class="club-tag">${amount(page.total,'Einheit','Einheiten')}</span></div>
  <p class="club-hint">Die Balken vergleichen Wiederholungen oder Ausdauerzeit mit der letzten Einheit derselben Übung.</p>
  ${page.history.map((w,i)=>`<details data-session="${w.id}" ${!i&&!page.active?'open':''}>
    <summary><b>${date(w.finished)}</b><small>${amount(w.entries.length,'Eintrag','Einträge')} · ${span(w.elapsed)} aktiv</small></summary>
    ${page.active||window.clubDemo?'':button('template',glyphs.start+'Als Vorlage starten','wk-repeat',`data-id="${w.id}"`)}
    ${w.summary.map(progress).join('')}
    <details class="wk-details"><summary>Alle Einträge ansehen</summary>${w.entries.map(x=>entry(x)).join('')}</details>
   </details>`).join('')}
  ${page.next?button('older','Ältere Einheiten','wk-repeat'):''}</section>`
}
function edit(page,kind,current,number,send,ask,suggestion){
 const lift=kind==='strength',unit=lift?'Satz':'Abschnitt';
 const input=(key,label,value,limit,required=false)=>`<label>${label}<input name="${key}" type="number" step="1" min="${required?1:0}" max="${limit}" inputmode="numeric" value="${value??''}" ${required?'required':''}></label>`;
 const title=number?unit+' bearbeiten':current?unit+' wiederholen':lift?'Kraft · neuer Satz':'Ausdauer · neuer Abschnitt';
 const fields=lift?input('reps','Wiederholungen',current?.reps,999,true)+
   `<label>Gewicht in kg<input name="kg" value="${current?.grams?String(current.grams/1000).replace('.',','):''}" maxlength="7" inputmode="decimal" pattern="[0-9]{1,3}([,.][0-9]{1,3})?" placeholder="Optional"></label>`:
   input('minutes','Minuten',current?Math.floor(current.seconds/60):'',1440)+
   input('seconds','Sekunden',current?current.seconds%60:'',59)+input('meters','Meter · optional',current?.meters||'',999999);
 const names=new Set();
 for(const w of [page.active,...page.history]){
   for(const x of w.entries.slice().reverse())if(x.kind===kind)names.add(x.name)
 }
 const recent=Array.from(names).slice(0,6);
 const m=dialog(title,`<form id="wk-form" class="wk-form" autocomplete="off">
  <label>Übung<input name="exercise" required maxlength="48" value="${E(current?.name)}" placeholder="${lift?'z. B. Seilzug':'z. B. Laufband'}"></label>
  ${!current&&recent.length?`<div class="wk-choices"><small>Zuletzt verwendet</small>${recent.map((x,i)=>button('reuse',E(x),'',`data-index="${i}"`)).join('')}</div>`:''}
  <div class="wk-fields">${fields}</div>
  <small>${lift?'Das Gewicht kannst du mit Komma angeben.':'Gib eine Dauer von mindestens einer Sekunde an.'} Nur Testdaten verwenden.</small>
  <button type="submit" class="primary">${number?'Änderung speichern':unit+' speichern'}</button>
  ${number?button('remove','Eintrag entfernen','danger'):''}
 </form>`);
 const form=m.querySelector('form');
 for(const b of form.querySelectorAll('[data-wk=reuse]'))b.onclick=()=>{form.elements.exercise.value=recent[Number(b.dataset.index)]};
 if(number)form.querySelector('[data-wk=remove]').onclick=()=>ask('remove',number);
 form.onsubmit=e=>{
   e.preventDefault();
   const v=ui.form(form);
   const item={kind,name:v.exercise};
   if(lift)Object.assign(item,{reps:Number(v.reps),grams:Math.round(Number(v.kg.replace(',','.'))*1000)});
   else{
     const seconds=Number(v.minutes)*60+Number(v.seconds);
     if(!seconds||seconds>86400){ui.issue({error:'Gib eine Dauer zwischen einer Sekunde und 24 Stunden an.'},'',form.elements.minutes);return}
     Object.assign(item,{seconds,meters:Number(v.meters)})
   }
   if(number)item.number=number;
   if(suggestion)item.suggestion=suggestion;
   send(number?'edit':'add',item)
 }
}
function bind({api,run}){
 const panel=document.querySelector('#wk-panel');
 if(!panel)return;
 let page,prior,request_id,summary,measure=0,point=0;
 const interval=()=>clubInterval.mount({panel,page,api,run,refresh,tabs,send});
 const draw=()=>{
   if(clubInterval.preferred())return interval();
   panel.innerHTML=tabs(false)+hero(page)+(page.active?suggestions(page.active)+active(page.active):'')+history(page);
   panel.setAttribute('aria-busy','false')
 };
 function trends(){
   panel.innerHTML=tabs(true)+period(summary)+exercise(summary,measure,point);
   panel.setAttribute('aria-busy','false')
 }
 function fetchTrends(days,selection){
   run(async()=>{
     panel.setAttribute('aria-busy','true');
     try{
       const answer=await api('progress',{days,exercise:selection});
       if(!panel.isConnected)return;
       summary=answer;measure=0;point=answer.points.length-1;trends()
     }finally{
       panel.setAttribute('aria-busy','false');
       const select=panel.querySelector('#wk-exercise');
       if(select&&summary)select.value=summary.selected
     }
   })
 }
 async function refresh(){
   try{
     const fresh=await api('workout',{withTemplate:true});
     if(!panel.isConnected)return;
     page=fresh;draw()
   }catch(error){
     if(panel.isConnected){
       panel.innerHTML='<p>Training konnte nicht geladen werden. Bitte aktualisieren.</p>';
       panel.setAttribute('aria-busy','false');caught(error)
     }
   }
 }
 function send(step,detail={}){
   if(!panel.isConnected)return;
   const body={step,revision:page.revision,...detail};
   if(page.active)body.id=page.active.id;
   const signature=JSON.stringify(body);
   if(prior!==signature){request_id=unique();prior=signature}
   run(async()=>{
     await api('logWorkout',{...body,request_id});
     if(!panel.isConnected)return;
     close();
     const feedback={start:'Training gestartet.',pause:'Training pausiert.',resume:'Training fortgesetzt.',
       add:'Eintrag gespeichert.',edit:'Eintrag geändert.',remove:'Eintrag entfernt.',
       finish:'Einheit abgeschlossen.',discard:'Einheit verworfen.'};
     document.querySelector('#wk-feedback').textContent=feedback[step];
     panel.innerHTML='<p role="status">Gespeichert. Training wird geladen …</p>';
     panel.setAttribute('aria-busy','true');
     await refresh();
     if(step==='finish'||step==='discard'||step==='start')window.scrollTo(0,0)
   })
 }
 function ask(step,number){
   const finish=step==='finish',remove=step==='remove';
   const label=finish?'Einheit abschließen':remove?'Eintrag entfernen':'Einheit verwerfen';
   const w=page.active,x=w.entries.find(x=>x.number===number);
   const content=remove?entry(x):`<p>${amount(w.entries.length,'Eintrag','Einträge')} · Beginn ${date(w.started)}</p>`;
   const hint=finish?'Die Einträge werden im Verlauf gespeichert. Danach sind sie festgeschrieben.':
     remove?'Diesen Eintrag aus der Einheit entfernen?':'Alle Einträge dieser offenen Einheit gehen verloren.';
   const m=dialog(label,`<div class="wk-form">${content}<p>${hint}</p>
    <button id="wk-confirm" class="${finish?'primary':'danger'}">${label}</button><button data-close>Zurück</button></div>`);
   m.querySelector('#wk-confirm').onclick=()=>send(step,remove?{number,confirmed:true}:{confirmed:true})
 }
 panel.onchange=e=>{
   if(e.target.id==='wk-exercise')fetchTrends(summary.days,e.target.value)
 };
 panel.onclick=e=>{
   const chart=e.target.closest('.wk-line');
   if(chart){
     const box=chart.getBoundingClientRect();
     const x=(e.clientX-box.left)*300/box.width;
     const distances=Array.from(chart.querySelectorAll('circle[cx]'),c=>Math.abs(Number(c.getAttribute('cx'))-x));
     point=distances.indexOf(Math.min(...distances));trends();return
   }
   const b=e.target.closest('button[data-wk]');
   if(!b||!panel.contains(b)||panel.getAttribute('aria-busy')==='true')return;
   const action=b.dataset.wk,w=page.active;
   if(action==='interval'){if(!clubInterval.preferred())return interval();return}
   if(action==='book'||action==='stats')clubInterval.hide();
   if(action==='book')return run(refresh);
   if(action==='stats')return fetchTrends(summary?.days||28);
   if(action==='range')return fetchTrends(Number(b.dataset.days));
   if(action==='measure'||action==='prevPoint'||action==='nextPoint'){
     if(action==='measure')measure=Number(b.dataset.index);
     else point+=action==='prevPoint'?-1:1;
     trends();
     const query=action==='measure'?'[data-wk=measure][aria-pressed=true]':'[data-wk='+action+']:not(:disabled)';
     (panel.querySelector(query)||panel.querySelector('.wk-point button:not(:disabled)'))?.focus({preventScroll:true});
     return
   }
   if(action==='template'){
     const source=page.history.find(x=>x.id===Number(b.dataset.id));
     const m=dialog('Vorlage verwenden',`<div class="wk-form">
        <p>Training vom ${date(source.finished)} · ${amount(source.entries.length,'Vorschlag','Vorschläge')}</p>
        <small>Du startest mit einer leeren Einheit. Tippe auf einen Vorschlag, prüfe die Werte und speichere den Eintrag einzeln.</small>
        <div>${source.entries.slice(0,3).map(x=>entry(x)).join('')}
        ${source.entries.length>3?`<small>… und ${source.entries.length-3} weitere.</small>`:''}</div>
        <button id="wk-template-start" class="primary">Mit Vorlage starten</button><button data-close>Zurück</button></div>`);
     m.querySelector('#wk-template-start').onclick=()=>send('start',{template_id:source.id});
     return
   }
   if(action==='suggest'){
     const item=w.template.pending.find(x=>x.number===Number(b.dataset.number));
     return edit(page,item.kind,item,null,send,ask,item.number)
   }
   if(action==='older')return run(async()=>{
     const older=await api('workout',{before:page.next,withTemplate:true});
     if(!panel.isConnected)return;
     if(older.revision!==page.revision)return refresh();
     const open=Array.from(panel.querySelectorAll('[data-session][open]'),el=>el.dataset.session);
     page.history.push(...older.history);page.next=older.next;draw();
     for(const el of panel.querySelectorAll('[data-session]'))el.open=open.includes(el.dataset.session)
   });
   if(action==='finish'||action==='discard')return ask(action);
   if(action==='add'||action==='edit'||action==='repeat'){
     const number=Number(b.dataset.number)||null;
     const item=action==='repeat'?w.entries[w.entries.length-1]:w.entries.find(x=>x.number===number);
     return edit(page,b.dataset.kind||item.kind,item,number,send,ask)
   }
   if(['start','pause','resume'].includes(action))send(action)
 };
 refresh()
}
window.clubWorkout={render,bind}
})();
