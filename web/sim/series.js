/* Zeitplan und Ergebnisvergleich. Der Simulator bestimmt alle Abläufe und Messwerte. */
'use strict';
window.createSeries=({read,api,requestID,received,guard,sprite,postcard})=>{
 const model=()=>read().series;
 let selected='',site='',marker='';
 const byCode=code=>model().plans.find(x=>x.code===code);
 const btnS=(key,text,cl='',ico='')=>btn('mission:series:'+key,text,cl,ico);
 const sprites={rush:'expansion',gate:'care',club:'club'};
 const hues={rush:'#ffe2a5',gate:'#bce1ff',club:'#ffc5be'};
 const states={planned:'Geplant',arriving:'Im Zulauf',arrived:'Gruppe da',blocked:'Blockiert',opened:'Ausgelöst',received:'Empfangen',unsupported:'Nicht unterstützt'};
 const clock=s=>s.slice(8,10)+'.'+s.slice(5,7)+'. · '+s.slice(11,16);
 const delta=n=>n>0?'+'+n:String(n);
 const next=a=>a.steps.find(x=>x.offset>a.elapsed);
 const measures={visits:'Ankünfte',granted:'Eingelassen',denied:'Abgelehnt',completed:'Pläne geschafft',minutes:'Training in min',
  wait:'Wartezeit in min',solved:'Fälle geklärt',on_time:'Davon vor Warnung',missed:'Verpasst',ratings:'Bewertungen',replies:'Antworten',reputation:'Rufänderung',errors:'Fehler'};
 const studio=createRehearsal({read,api,guard,measures});
 const status=r=>r.status==='finished'?'Beendet':r.status==='cancelled'?'Abgebrochen':'Läuft';
 const kinds={group:'Ankunft',scene:'Vorfall',mail:'Post'};
 const symbol={group:'people',scene:'shift',mail:'board'};
 const actions={resolve:'Fall geklärt',inspect:'Kontrollgang',reply:'Antwort auf dem Board',spawn:'Vorfall ausgelöst',wave:'Stoßzeit',
  training:'Training',settings:'Schichtregeln',campaign:'Liga',event_settings:'Ereignisprofil',event_fire:'Einzelereignis',event_cancel:'Termin entfernt',
  build:'Ausbau',passage:'Mitgehprobe',false_alarm:'Fehlalarm'};
 function planList(data){
  return data.plans.map((x,i)=>`<button type="button" class="questTile${x.code===selected?' selected':''}" data-cmd="mission:series:select:${x.code}" aria-pressed="${x.code===selected}">
   <i style="background:${hues[x.code]}">${sprite(sprites[x.code])}</i><span><small>0${i+1} · ${x.duration} min</small><strong>${esc(x.title)}</strong></span>
   ${data.active?.code===x.code?tag('Live'):icon('chevron')}</button>`).join('')
 }
 function timeline(r){
  const nextAt=next(r)?.offset;
  return `<ol class="seriesTimeline">${r.steps.map(x=>{
    const arrived=x.members?.filter(m=>m.status!=='planned')||[];
    const statusText=x.members?arrived.length+'/'+x.kind+' · '+arrived.filter(m=>m.status==='granted').length+' rein':
     r.status==='cancelled'&&x.status==='planned'?'Entfallen':states[x.status]||'Geplant';
    const current=r.status==='active'&&x.offset===nextAt;
    const style=['blocked','unsupported'].includes(x.status)?'bad':x.status==='planned'?'neutral':'';
    return `<li class="${current?'seriesNext':''}"><time>+${x.offset} min</time>
      <i class="type-${x.type}">${icon(symbol[x.type])}</i><div><small>${kinds[x.type]}${current?' · Als Nächstes':''}</small><b>${esc(x.name)}</b></div>
      ${tag(statusText,style)}</li>`
  }).join('')}</ol>`
 }
 function controls(plan,a,g){
  if(g.running)return btn('pilot:pause','Uhr anhalten','accent','pause');
  if(model().active&&!a)return btnS('select:'+model().active.code,'Zur laufenden Serie','accent','arrow');
  if(!a)return !plan.supported?tag('Posteingang fehlt','warn'):!plan.fits?tag('Spieljahr endet zu früh','warn'):
   btnS('start:'+plan.code,'Serie vorbereiten','accent','play');
  const step=next(a);
  return `<div class="questTools">${step?btnS('next:'+a.code+':'+model().revision,'Nächster Schritt · +'+(step.offset-a.elapsed)+' min','accent','play'):''}
   ${btnS('finish',step?'Bis zum Ende':'Schicht beenden',step?'sm':'accent') }
   ${btnS('cancel','Abbruch','link')}</div>`
 }
 function metrics(row,base){
  return `<div class="seriesMetrics">${base?`<div><b>Kennzahl</b><b>#${base.number}</b><b>#${row.number}</b><b>Differenz</b></div>`:''}
   ${Object.entries(measures).map(([k,title])=>`<div><span>${title}</span>${base?`<b>${base.metrics[k]}</b>`:''}<b>${row.metrics[k]}</b>${base?`<b>${delta(row.metrics[k]-base.metrics[k])}</b>`:''}</div>`).join('')}</div>`
 }
 function review(row,data){
  const other=data.history.find(r=>r.code===row.code&&r.status==='finished'&&r.number<row.number);
  const same=other&&other.fingerprint===row.fingerprint&&other.seed===row.seed;
  const compare=row.status==='finished'?other:null;
  return popup('Schicht #'+row.number+' · '+byCode(row.code).title,
   kv('Beginn',clock(row.startAt)+' Uhr')+kv('Dauer',row.elapsed+' min · '+status(row))+kv('Serie / Spiel',row.seed+' / '+row.profile.seed)+
   (compare?msg(same?'Gleiche lokale Ausgangswerte und gleicher Serienstartwert. Die Manager- und Partnerbestände sind gesondert zu prüfen.':
    'Anderer Startstand oder Serienstartwert. Der Vergleich zeigt die Entwicklung. Für einen kontrollierten Vergleich dieselbe Sicherung verwenden.','warn'):'')+
   studio.transfer(row,!read().game.running)+
   metrics(row,compare)+
   `<h3>Deine Eingriffe</h3>${row.decisions.map(x=>kv('+'+x.offset+' min',esc((actions[x.cmd]||'Aktion im Studio')+(x.cmd==='wave'?' · '+x.count+' Gäste':'')))).join('')||'<small>Keine aufgezeichneten Eingriffe.</small>'}
    ${row.omitted?msg(row.omitted+' weitere Eingriffe im Auszug ausgelassen.','warn'):''}<h3>Ablauf</h3>`+timeline(row))
 }
 function draw(){
  const s=read(),d=model(),active=d.active;
  if(site!==s.site){site=s.site;selected=active?.code||d.history[0]?.code||d.plans[0].code}
  const key=JSON.stringify([site,d.revision,active,selected,s.game.running,s.events36.revision,s.life.open,s.life.unstaffed,s.events36.supported]);
  if($('seriesRoot')&&marker===key)return;
  marker=key;
  const plan=byCode(selected),a=active?.code===selected?active:null;
  const settings=s.events36.settings;
  const focus=document.activeElement?.closest('#seriesRoot [data-cmd]')?.dataset.cmd;
  const scroll=document.querySelector('.seriesList')?.scrollLeft||0;
  const latest=d.history.find(x=>x.code===selected);
  const current=a||latest;
  const info=a?`<div class="seriesStats">${['granted','denied','solved','missed'].map(k=>`<div><b>${a.metrics[k]}</b><span>${measures[k]}</span></div>`).join('')}</div>`:'';
  $('page').innerHTML=`<div id="questRoot"><div id="seriesRoot">
    <div class="questTitle"><div><div class="eyebrow">${esc(site)} · Missionen</div><h1>Schichtserien</h1></div>
      <div class="questTools">${!s.game.running?btnS('replay:open:'+plan.code,'Schichtstudio','sm seriesEntry','simulation'):''}${btn('mission:league','Studio-Liga','sm','trophy')}${btnS('export','Protokoll','sm','save') }${btn('game','Zur Karte','accent','game')}</div></div>
    <div class="frame questHero seriesHero"><div><small>${a?'Schicht #'+a.number+' · '+(s.game.running?'Läuft':'Pausiert'):'Geführte Schicht'}</small>
     <h2>${a?s.game.at.slice(11,16)+' Uhr':'Eine Schicht nach Plan'}</h2>
     <span>${a?'Beginn '+clock(a.startAt)+' Uhr':'Schritt für Schritt oder mit laufender Uhr spielen.'}</span></div>
     <div class="questShelf"><strong>${a?a.elapsed:plan.steps.length} <i>${a?'/ '+a.duration+' min':'Ereignisse'}</i></strong>
      <div aria-hidden="true">${Array.from({length:15},(_,i)=>`<i class="${a&&i<a.elapsed*15/a.duration?'won':''}"></i>`).join('')}</div></div>
     ${postcard}</div>
    <div class="questGrid"><div class="seriesSide"><div class="questList seriesList">${planList(d)}</div>
     <section class="frame seriesSetup"><h3>Studioalltag</h3>
      ${kv('Profil',settings.mode==='test'?'Test':'Spiel')}${kv('Schicht',s.life.unstaffed?'Ferndienst':'Vor Ort')}
      ${kv('Weitere Besuche',settings.visits+' pro Tag') }${kv('Geräteübertragung',settings.telemetry?'An':'Aus')}
      <small>Alle gewählten Ereignisse laufen zusätzlich zum normalen Profil. Für gezielte Proben vorab Einzeltest wählen.</small>
      ${btn('events','Ereignisse einstellen','sm','events')}</section></div>
     <section id="seriesDetail" class="frame questMain"><div class="questHeading" style="background:${hues[plan.code]}">
      <div><small>${a?'Startwert '+a.seed+' · Rest '+(a.duration-a.elapsed)+' min':plan.duration+' min · '+plan.steps.length+' Ereignisse'}</small>
      <h2>${esc(plan.title)}</h2><p>${esc(plan.story)}</p></div>${controls(plan,a,s.game)}</div>
      <div class="seriesBody">${info}
      <div class="questTools">${btn('life:shift','Schicht · '+s.life.open+' offen','sm','shift') }
       ${btn('life:board','Board','sm','board')}
       ${plan.needsMail?btn('manager:posteingang','Posteingang','sm','arrow'):''}
       ${a&&!s.game.running?btn('pilot:start','Uhr starten','sm','dial'):''}
       ${current?btnS('show:'+current.number,a?'Zwischenbilanz':current.transfer?.draft?'Ergebnis & Entscheidungen #'+current.number:'Ergebnis #'+current.number,'sm','season'):''}</div>
      ${timeline(a||plan)}
      <small>Gruppen kommen über fünf Spielminuten verteilt. Die Bilanz erfasst das gesamte Studio. Offene Vorgänge bleiben am Ende bestehen.</small></div></section>
     </div>
    ${d.history.length?`<section class="frame questHistory seriesHistory"><div class="row spread"><h2>Schichtvergleich</h2>${tag('Letzte '+d.history.length,'neutral')}</div>
     ${d.history.map(r=>`<button data-cmd="mission:series:show:${r.number}"><span><small>#${r.number} · ${clock(r.startAt)}</small><b>${esc(byCode(r.code).title)}</b></span><span><small>${status(r)} · ${r.elapsed} min</small><b>${r.metrics.completed} Pläne · ${r.metrics.solved} geklärt</b></span>${icon('arrow')}</button>`).join('')}</section>`:''}
    </div></div>`;
  document.querySelector('.seriesList').scrollLeft=scroll;
  if(focus)document.querySelector('#seriesRoot [data-cmd="'+focus+'"]')?.focus({preventScroll:true})
 }
 function command([op,id,rev,...rest]){
  if(op==='replay')return studio.command(id,rev,...rest);
  const d=model(),a=d.active;
  if(!op)return draw();
  if(op==='export')return download('Schichten-'+site+'.json',{format:'studio.series/1',site,at:read().game.at,active:a,history:d.history});
  if(op==='show'){
    const row=[a,...d.history].find(x=>x?.number===+id);
    if(row)return review(row,d);
    return
  }
  if(op==='select'&&byCode(id)){
   selected=id;draw();if(innerWidth<861)$('seriesDetail').scrollIntoView({block:'start'});return
  }
  if(op==='start'&&byCode(id)&&!a){
    const p=byCode(id),seed=d.history.find(x=>x.code===id)?.seed||read().game.seed;
    return popup(p.title,`<p>${esc(p.story)}</p>`+input('seriesSeed','Startwert für die Besuchergruppen',seed,'number','min="1" max="999999" step="1" required')+
     msg('Die Schicht läuft auf diesem Stand. Sie erzeugt Testbesuche, mögliche Testbelege, Vorfälle'+(p.needsMail?' und Testpost':'')+'. Profil und alte Fälle bleiben erhalten. Die Uhr bleibt bis zum ersten Schritt stehen.')+
     '<small>Für einen exakten Vergleich dieselbe Ausgangssicherung, Einstellungen und Eingriffe verwenden.</small>'+
     btnS('begin:'+id+':'+d.revision,'Serie starten','accent','play'))
  }
  if((op==='cancel'||op==='finish')&&a)return popup(op==='cancel'?'Serie abbrechen?':'Zeit bis zum Ende vorspulen?',
    msg(op==='cancel'?'Nur zukünftige Schritte dieser Serie entfallen. Die bisherige Spielwelt bleibt bestehen.':
     'Die Uhr läuft um '+(a.duration-a.elapsed)+' Minuten vor. Unbeantwortete Fälle können verfallen.','warn')+
    btnS((op==='cancel'?'stop:':'end:')+a.code+':'+d.revision,op==='cancel'?'Serie abbrechen':'Vorspulen',op==='cancel'?'danger':'accent'));
  const action={begin:'start',next:'next',stop:'cancel',end:'finish'}[op];
  if(!action||!byCode(id))return;
  const data={cmd:'series',action,code:id,revision:Number(rev),request_id:requestID()};
  if(action==='start'){
    const field=$('seriesSeed');if(!field||!field.reportValidity())return;
    data.seed=field.valueAsNumber
  }
  return guard(async()=>{
    closeDialog();
    const res=await api('sim.life',data);
    selected=id;received(res);
    const run=res.series.active;
    if(!run)notify(action==='cancel'?'Serie abgebrochen.':'Schicht beendet · Ergebnis im Schichtvergleich');
    else if(action==='start')notify('Serie gestartet · Die Uhr ist pausiert.')
  })
 }
 return {draw,command}
};
