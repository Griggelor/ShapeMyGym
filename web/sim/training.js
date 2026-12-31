/* Das Browserfenster zeigt die zuletzt bestätigte Welt. Keine lokale Simulation. */
'use strict';
window.createTraining=({read,api,requestID,received,guard,show,world,openTab,navigate})=>{
 const flow=window.createWaitView();
 const desk=()=>read().training, season=()=>read().season;
 let selected=null,section='guests',lastSite='',lastDay=0;
 const button=(cmd,label,c='',i='')=>btn('gym:'+cmd,label,c,i);
 const level=(label,n,max,c='')=>`<div class="gymGauge ${c}"><div><span>${esc(label)}</span><b>${label!=='Motivation'&&n>=max?'✓ ':''}${n}${label==='Motivation'?' %':' / '+max}</b></div><i><em style="width:${Math.min(100,Math.max(0,100*n/Math.max(1,max)))}%"></em></i></div>`;
 const phases={entry:'Check-in',change:'Umkleide',walk:'Auf dem Weg',train:'Im Training',course:'Im Kurs',wait:'Wartet',rest:'Satzpause',chat:'Im Gespräch',leave:'Auf dem Heimweg',idle:'Manuell'};
 const stateNames={free:'Frei',busy:'Belegt',broken:'Defekt',dirty:'Verschmutzt'};
 const names={auto:'Trainingsplan starten',rest:'Pause anbieten',redirect:'Alternative zeigen',encourage:'Motivieren',repair:'Reparieren',clean:'Reinigen',break:'Defekt auslösen',soil:'Verschmutzen'};
 const costs={repair:1500,clean:250,encourage:100,redirect:50,rest:50};
 const label=k=>names[k]+(costs[k]?' · '+format(costs[k]):'');
 const station=id=>desk().stations.find(x=>x.id===id);
 const person=id=>desk().guests.find(x=>x.member_id===Number(id));
 const stationName=id=>station(id)?.name||offer(id)?.name||'Freies Training';
 const stat=(l,v)=>`<div><b>${esc(v)}</b><small>${esc(l)}</small></div>`;
 const head=(title,extra)=>`<div class="row spread"><h2>${title}</h2>${extra||''}</div>`;
 const hint=(x)=>x.incident?button('case:'+x.incident,'Vorfall bearbeiten','link','shift'):'';
 const back=()=>section==='build'?button('build','← Ausbau','link'):button('list:'+section,section==='guests'?'← Gäste':section==='wait'?'← Wartezeiten':'← Geräte','link');
 function choose(type,id){
  const cur=type==='guest'?person(id):station(id);
  if(!cur)return notify('Der Besuch oder die Station ist nicht mehr verfügbar.');
  closeDialog();
  selected={type,id:type==='guest'?Number(id):id};
  show(cur.zone);
  world.focus(type,selected.id);
 }
 const development=()=>read().build;
 const buildVerb={buy:'Aufgestellt',sell:'Verkauft',flip:'Reihe gespiegelt',left:'Platz getauscht'};
 const offer=id=>development()?.catalog.find(d=>d.id===id);
 const held=s=>s?.hold&&s?.physical==='ok';
 function buildPanel(){
  const b=development(), running=read().game.running;
  const roomCard=d=>{
   const row=b.orders[d.zone], stock=station(d.id);
   const wait=row.reduce((n,id)=>n+station(id).waitMinutes,0);
   const queue=row.reduce((n,id)=>n+station(id).queue.length,0);
   const occupied=row.filter(id=>station(id).member_id!=null).length;
   const locked=d.bought&&(stock.hold||stock.status!=='free'||desk().guests.some(g=>
    g.station===d.id||g.plan.slice(g.index).includes(d.id)));
   const short=!b.test&&!d.bought&&b.cashCent<d.priceCent;
   const act=d.bought?'sell':'buy';
   const hint=short?'Es fehlen '+format(d.priceCent-b.cashCent):locked?'Noch belegt, geplant oder gesperrt':
    d.bought?stock.used+' Einheiten · '+stock.busyMinutes+' min':format(d.dailyCent)+' pro Tag';
   return `<section class="builderRoom ${d.zone}">
    <div class="row spread"><h3>${esc(zones[d.zone])}</h3>${tag(occupied+' / '+row.length+' belegt',queue?'warn':'neutral')}</div>
    <div class="floorRow">${row.map(id=>`<button data-cmd="gym:station:${id}" title="${esc(stationName(id))}" class="floorPlace ${station(id).status}${id===d.id?' extension':''}">${tile(id)}<small>${esc(shortLabel(id))}</small></button>`).join('')}
     ${d.bought?'':`<button data-cmd="gym:preview:${d.id}" class="floorPlace future">${icon('add')}<small>Frei</small></button>`}
    </div>
    <div class="row spread floorQueue"><small>${wait} min gewartet · ${queue} jetzt</small>
    ${button('flip:'+d.zone,'Spiegeln','link','refresh')}</div>
    <div class="floorBuy"><div><b>${esc(d.name)}</b><small>${esc(hint)}</small></div>
     <button class="sm ${d.bought?'':'accent'}" data-cmd="gym:${act}:${d.id}" ${locked||short||running?'disabled':''}>${d.bought?'Verkaufen':'Kaufen'} · ${format(d.bought?d.sellCent:d.priceCent)}</button>
    </div></section>`;
  };
  return head('Studio ausbauen',button('list:stations','← Geräte','link'))+`
    <div class="buildBudget"><div class="row spread"><span class="eyebrow">${b.test?'Testbudget':'Baubudget'}</span>
     ${button('ledger','Kassenbuch','link','coin')}</div>
     <strong>${format(b.cashCent)}</strong>
     <div class="row spread"><small>${format(b.dailyCent)} / Tag</small><small>${desk().stations.length} von 12 Plätzen</small></div>
    </div>
    ${running?btn('pilot:pause','Uhr zum Umbau anhalten','accent','pause'):''}
    ${b.test?msg('Im Testbetrieb darf das Budget negativ werden. Beim Moduswechsel bleiben alle Kosten verbucht.'):''}
    ${b.catalog.map(roomCard).join('')}
    <small>Wähle ein Gerät für den Platztausch. Gold markiert Erweiterungen. Alle Beträge gelten nur im Spiel.</small>`;
 }
 const shortLabel=id=>({run1:'Band 1',run2:'Band 2',run3:'Band 3',bike:'Rad',rack:'Rack',
   bells:'Set 1',bells2:'Set 2',bench:'Bank',mat1:'Matte 1',mat2:'Matte 2',mat3:'Matte 3',mat4:'Matte 4'})[id]||id;
 function ledger(){
  const b=development();
  const sum=(title,n)=>kv(title,'<b>'+format(n)+'</b>');
  const data=sum('Startbetrag',b.openingCent)+sum('Spielbilanz',b.netCent)+sum('Käufe',-b.boughtCent)+
   sum('Verkäufe',b.soldCent)+sum('Laufende Kosten',-b.operatingCent)+sum('Verfügbar',b.cashCent)+sum('Wiederverkaufswert',b.resaleCent);
  const recent=b.journal.map(r=>kv('Tag '+r.day+' · '+buildVerb[r.action]+' · '+
    (zones[r.target]||offer(r.target)?.name||stationName(r.target)),r.amountCent?format(r.amountCent):'–')).join('');
  popup('Ausbau · Kassenbuch',`<div>${data}</div><div class="gymNet"><b>Spielvermögen</b><strong>${format(b.worthCent)}</strong></div>
   <small>Der Wiederverkaufswert startet bei 80 % des Kaufpreises und sinkt in 180 Tagen auf 20 %. Die laufenden Kosten zählen anteilig pro Spielminute.</small>
   <h3>Letzte Änderungen</h3>${recent?'<div>'+recent+'</div>':msg('Hier erscheinen deine ersten Käufe und Umbauten.')}
   ${b.retired.length?'<h3>Abgebaute Geräte</h3><div>'+b.retired.map(r=>kv(r.name+' · '+r.count+'×',r.busyMinutes+' min aktiv · '+r.waitMinutes+' min gewartet')).join('')+'</div>':''}
   <small>Alle Werte basieren auf dem Spielmodell. Die Verwaltung erhält keine Rechnung für einen Umbau.</small>`);
 }
 function buildAsk(id,action){
  const b=development(), d=offer(id);
  if(!d)return;
  if(read().game.running)return popup('Umbau planen',msg('Bitte vor einem Umbau die Uhr anhalten.')+btn('pilot:pause','Uhr anhalten','accent'));
  const buying=action==='buy', amount=buying?-d.priceCent:d.sellCent;
  const detail=buying?({run3:'Eine weitere Laufspur nimmt Gäste von den beiden Bändern auf.',
    bells2:'Ein zweiter Satz Kurzhanteln schafft einen zusätzlichen Kraftplatz.',
    mat4:'Eine weitere Matte erhöht die Kapazität des Gruppentrainings auf vier Personen.'})[id]:
   'Die Station verlässt das Studio. Im Kassenbuch bleiben ihre bisherigen Zeiten erhalten.';
  const words=buying?'Kaufen':'Verkaufen';
  popup(words+' · '+d.name,`<div class="gymHero stationTitle">${tile(id)}<b>${esc(zones[d.zone])} · ${esc(d.name)}</b></div>
   <p>${esc(detail)}</p>
   <div>${kv('Budget',format(b.cashCent))}${kv(words,format(amount))}${kv('Budget danach','<b>'+format(b.cashCent+amount)+'</b>')}
   ${kv('Laufende Kosten danach',format(b.dailyCent+(buying?d.dailyCent:-d.dailyCent))+' / Tag')}</div>
   <small>${buying?'Beim sofortigen Wiederverkauf erhältst du 80 % des Kaufpreises. ':''}Die Änderung gilt nur für diesen Spielstand.</small>
   ${buying&&!b.test&&b.cashCent+amount<0?msg('Das Baubudget reicht noch nicht.','warn'):button('confirm:'+action+':'+id+':'+b.revision+':'+amount,words+' · '+format(Math.abs(amount)),'accent','check')}`);
 }
 function buildAction(action,target,revision,expected){
  if(read().game.running)return popup('Umbau planen',msg('Halte die Uhr vor dem Umbau an.')+btn('pilot:pause','Uhr anhalten','accent'));
  if(expected!==undefined){
   const d=offer(target);
   if(!d||(action==='sell'?d.sellCent:-d.priceCent)!==expected){
    closeDialog();return notify('Der Wert hat sich geändert. Bitte erneut prüfen.',true)
   }
  }
  return post({cmd:'build',action,target,revision,quoteCent:expected});
 }
 function summary(){
  if(section==='build'&&development())return buildPanel();
  const m=desk(),guests=m.guests,wait=guests.filter(g=>g.phase==='wait').length;
  const full=m.stations.filter(x=>x.member_id!=null).length;
  const blocked=m.stations.filter(x=>['dirty','broken'].includes(x.status)).length;
  const open=read().life?.cases.length||0;
  let extra=read().life?.extras||[];
  const p=read().people.find(x=>!read().inside.some(i=>i.member_id===x.member_id))||read().people[0];
  const empty=`<div class="gymStart">
    <div class="gymArt" aria-hidden="true">${['run1','rack','bike'].map(tile).join('')}</div>
    <h2>Deine erste Trainingsrunde</h2><p>Hol eine Gruppe ins Studio. Klicke dann auf einen Gast oder ein Gerät, um das Training zu begleiten.</p>
    ${button('wave','Stoßzeit starten','primary','people')}
    <small>20 Spielminuten · 4, 10 oder 16 Ankünfte</small>
    ${read().life&&!read().life.unstaffed?btn('life:staffing:remote','Ohne Personal starten','sm','shift'):''}</div>
    <div class="gymSolo"><span class="eyebrow">Einzelbesuch</span>
    <button class="item" data-cmd="entry">${avatar(p)}<div class="who"><h2>${esc(p.name)}</h2><p>${esc(p.tariff)} · #${p.id}</p></div>${icon('arrow')}</button>
    ${btn('visit','Besuch starten','accent sm stretch','entry')}</div>`;
  const group=`<div class="gymList">${guests.map(g=>guestRow(g)).join('')}${extra.map(x=>`<button class="gymRow stray" data-cmd="life:show:${x.id}">${icon('shift')}<span><b>Ohne Check-in</b><small>${esc(zones[x.zone])} · ${x.detected?'Fall öffnen':'Rundgang'}</small></span>${icon('arrow')}</button>`).join('')}</div>`;
  const stationGrid=`<div class="stationList">${['cardio','weights','course'].map(zone=>`<div class="eyebrow">${zones[zone]}</div><div class="stationBlock${m.stations.filter(x=>x.zone===zone).length>3?' more':''}">${m.stations.filter(x=>x.zone===zone).sort((a,b)=>a.slot-b.slot).map(row).join('')}</div>`).join('')}</div>`;
  return head('Training',`<span class="floorTools">${development()?button('build','Ausbau','link','add'):''}${btn('season','Bilanz','link','trophy')}</span>`)+
   `<div class="gymCounts">${stat('Belegt',full+' / '+m.stations.length)}${stat('Wartend',wait)}${stat('Gesperrt',blocked)}</div>
   <div class="gymSwitcher">${button('list:guests','Gäste · '+(guests.length+extra.length),section==='guests'?'active':'')}${button('list:stations','Geräte · '+m.stations.length,section==='stations'?'active':'')}${button('list:wait','Wartezeiten',section==='wait'?'active':'')}</div>`+
   (section==='wait'?flow.render(read()):section==='stations'?stationGrid:guests.length+extra.length?group:empty)+
   (section==='guests'&&!guests.length&&!extra.length?'':`<div class="gymFoot">${button('wave','Stoßzeit','sm accent','people')}${button('step:5','+ 5 min','sm','dial')}${open?btn('life:shift',open+' offen','sm warn','shift'):btn('life:catalog','Vorfall','sm','add')}</div>`);
 }
 function guestRow(g){
  let desc=phases[g.phase]||g.phase;
  if(g.station)desc+=' · '+stationName(g.station);
  else if(g.zone&&zones[g.zone]!==desc)desc+=' · '+zones[g.zone];
  return `<button class="gymRow" data-cmd="gym:guest:${g.member_id}">${avatar(g)}<span><b>${esc(g.name)}</b><small>${esc(desc)}</small></span><i class="gymMood ${g.motivation<45?'low':''}">${g.phase==='wait'?'⌛ ':''}${g.motivation}%</i></button>`;
 }
 function tile(id){
  // Eigene kleine Gerätesymbole im Raster der Studiokarte.
  const path=id.startsWith('mat')?'M2 12h16v3H2zM4 10V6h2v4zm3 0V3h2v7zm3 0V5h2v5zm3 0V7h2v3z':
    id==='bike'?'M8 3h4v2h-1v3h4V4h-2V2h5v2h-1v12h-2v-6h-4v3H9V5H8zM3 8h5v2H3zm0 6h5v2H3zM1 10h2v4H1zm7 0h2v4H8z':
    id.startsWith('run')?'M2 13h16v3H2zm1-2V9h8V7h2v6H3zm10-6h-2V2h6v3h-2v8h-2z':
    id==='bench'?'M1 3h3v12H1zM4 5h4v3H4zm2 5h12v2H6zM8 12h2v3H8zm7 0h2v3h-2z':
    'M1 6h2v6H1zm3-3h3v12H4zm3 5h6v2H7zm6-5h3v12h-3zm4 3h2v6h-2z';
  return `<svg class="gymTile t-${id}" shape-rendering="crispEdges" viewBox="0 0 20 18" aria-hidden="true"><path fill="currentColor" d="${path}"/></svg>`;
 }
 function row(x){
  const g=person(x.member_id);
  return `<button data-cmd="gym:station:${x.id}" class="machineCell ${x.status}">${tile(x.id)}<b>${esc(x.name)}</b><small>${esc(g?g.name.split(' ')[0]:held(x)?'Gesperrt':stateNames[x.status])}${x.queue.length?' · +'+x.queue.length:''}</small></button>`;
 }
 function itinerary(g){
  if(!g)return notify('Dieser Besuch ist beendet.');
  const rows=[...g.route,{phase:g.phase,station:g.station,minutes:g.phaseMinutes,motivation:g.motivation}];
  const html=rows.reverse().map((r,i)=>`<div class="journeyStep"><div><b>${esc(phases[r.phase]||'Aufenthalt')}</b>
   <small>${r.station?esc(stationName(r.station))+' · ':''}${i?'abgeschlossen':'jetzt'}</small></div>
   <span>${r.minutes} min</span><strong>${r.motivation} %</strong></div>`).join('');
  popup('Besuchsverlauf',`<div class="row gymHero">${avatar(g)}<div><h2>${esc(g.name)}</h2><p>${esc(g.goal)} · seit ${esc(g.start.slice(11,16))} Uhr</p></div></div>
   <div class="gymCounts">${stat('Vor Ort',g.elapsed+' min')}${stat('Trainiert',g.minutes+' min')}${stat('Gewartet',g.wait+' min')}</div>
   <small>Letzte Abschnitte mit Dauer und Motivation · Stand ${esc(desk().at.slice(11,16))} Uhr</small>
   <div class="journey">${html}</div>`);
 }
 function guestDetail(g){
  if(!g)return `${back()}${msg('Training beendet. Den letzten Besuch findest du in der Bilanz.') }${btn('season','Zur Bilanz','accent')}`;
  const partner=g.partner?person(g.partner):null, pos=station(g.station)?.queue.indexOf(g.member_id);
  const title=g.mood||phases[g.phase]||'Im Studio';
  let note=partner?'Mit '+partner.name:pos>=0?'Warteschlange · Platz '+(pos+1):g.station?stationName(g.station):zones[g.zone]||'Studio';
  const choices=['encourage','redirect','rest'].filter(k=>!g.finishing&&(k==='encourage'?!g.helped:k==='rest'?['train','course','wait','walk'].includes(g.phase):!['entry','change'].includes(g.phase)));
  const actions=g.auto?read().life.unstaffed?msg('Im Ferndienst gibt es keine persönliche Betreuung.','warn'):`<div class="gymActions">${choices.map(k=>button('do:'+k,label(k),'sm',k==='rest'?'pause':k==='redirect'?'refresh':'pulse')).join('')}</div>`:button('do:auto','Plan starten','accent sm','play');
  return `<div class="row spread">${back()}${tag(g.auto?'Automatisch':g.legacy?'Früherer Spielstand':'Manuelle Probe',g.auto?'':'neutral')}</div>
   <div class="gymHero">${avatar(g)}<div class="who"><h2>${esc(g.name)}</h2><p>${esc(tariffs[g.kind]||'Mitglied')} · #${g.contract_id}</p></div></div>
   <div class="gymNow"><div><span class="eyebrow">${esc(title)}</span><h3>${esc(note)}</h3></div>${g.station?button('station:'+g.station,'Zum Gerät','sm','arrow'):''}</div>
   <div class="gymCounts">${stat('Vor Ort',g.elapsed+' min')}${stat('Wartezeit',g.wait+' min')}${stat('Besuche bisher',g.visits||0)}</div>
   ${level('Motivation',g.motivation,100,g.motivation<45?'low':'')}
   <p class="small gymWhy">${esc(g.reason||g.mood||'')}</p>
   <div class="gymPlan"><div class="row spread"><strong>${esc(g.goal)}</strong><small>${esc(g.pace||'')} · ${g.duration} min</small></div>
   <div class="planLine">${g.plan.map((id,i)=>`<button class="${i===g.index?'active':i<g.index?'done':''}" data-cmd="gym:station:${id}" ${station(id)?'':'disabled'}><i>${i<g.index?'✓':i+1}</i>${esc(stationName(id))}</button>`).join('')}</div>
   <div class="row spread"><small>${g.auto?'Noch '+g.remaining+' min in dieser Phase':g.legacy?'Die frühere Abreise bleibt bis zur Übernahme geplant.':'Manuelle Gäste bleiben bis zum Auschecken.'}</small>
    ${button('route:'+g.member_id,'Verlauf','link','log')}</div></div>
   ${actions}<div class="gymFoot">${g.auto&&g.remaining>0&&!read().game.running?button('step:'+g.remaining,'+ '+g.remaining+' min','sm','dial'):button('step:5','+ 5 min','sm','dial')}${button('manage:'+g.contract_id,'Spind & Ausgang','sm','desk')}</div>`;
 }
 function stationDetail(x){
  if(!x)return back()+msg('Diese Station wurde inzwischen abgebaut.');
  const blockedByManager=x.hold?msg(held(x)?'Die Station ist technisch bereit. Freigabe im Manager erforderlich.':'Auch nach dem Einsatz ist eine Freigabe im Manager erforderlich.','warn'):'';
  const position=development()?`<div class="floorPosition"><small>Platz ${x.slot+1} · ${esc(zones[x.zone])}</small>
   ${button('left:'+x.id,x.slot?'Nach links':'Ans Ende','sm','refresh')}${button('build','Ausbau','sm','add')}</div>`:'';
  const g=person(x.member_id), issue=x.status==='broken'||x.status==='dirty';
  const todo=x.status==='broken'?'repair':'clean';
  const actions=x.incident?hint(x):held(x)?'':issue?button('do:'+todo,label(todo),'primary','config'):
   `<div class="cols">${button('do:break','Defekt auslösen','sm','config')}${button('do:soil','Verschmutzen','sm','add')}</div>`;
  return `<div class="row spread">${back()}${tag(zones[x.zone],'neutral')}</div>
   <div class="gymHero stationTitle ${x.status}">${tile(x.id)}<div class="who"><h2>${esc(x.name)}</h2><p>${esc(held(x)?'Gesperrt':stateNames[x.status])}${x.blocked>0?' · noch '+x.blocked+' min':''}</p></div></div>
   <div class="gymCounts">${stat('Einheiten',x.used)}${stat('Belegt',x.busyMinutes+' min')}${stat('Wartend',x.queue.length)}</div>
   <div><h3>Aktuell</h3>${g?guestRow(g):msg(issue?'Station gesperrt. Gäste weichen aus oder warten.':'Momentan unbesetzt.')}</div>
   <div><h3>Warteschlange</h3>${x.queue.length?x.queue.map(id=>person(id)?guestRow(person(id)):'').join(''):'<p class="small">Keine wartenden Gäste</p>'}</div>
   <hr><h3>${held(x)?'Betriebliche Sperre':issue?'Einsatz planen':'Störung simulieren'}</h3>${blockedByManager}${actions}
   ${position}<small>Aufwand zählt zur Spielbilanz. Eine Störung kann Trainingspläne unterbrechen.</small>
   <div class="gymFoot">${button('list:stations','Alle Geräte','sm')}${button('step:5','+ 5 min','sm','dial')}</div>`;
 }
 function set(id,html){
  const el=$(id);if(!el||el._rendered===html&&el.firstChild?.classList?.contains('gymRoot'))return;
  const old=el.contains(document.activeElement)?document.activeElement.dataset.cmd:'';
  const scroll=el.scrollTop, listScroll=el.querySelector('.gymList')?.scrollTop||0;
  el.innerHTML=html;el._rendered=html;
  const list=el.querySelector('.gymList');if(list)list.scrollTop=listScroll;
  el.scrollTop=scroll;
  if(old)Array.from(el.querySelectorAll('button')).find(b=>b.dataset.cmd===old)?.focus({preventScroll:true});
 }
 function render(){
  if(!desk())return;
  const html=!selected?summary():selected.type==='guest'?guestDetail(person(selected.id)):stationDetail(station(selected.id));
  set('panel',`<div class="gymRoot gymPanel">${html}</div>`);
 }
 function checkSite(){
  if(read().site!==lastSite){
   flow.reset();selected=null;lastSite=read().site;section='guests';lastDay=0;
  }
 }
 function update(where,tab){
  checkSite();
  if(!desk())return;
  if(where==='season')balance();
  if(where==='game'&&tab==='training')render();
  const bar=$('gymQuick');
  const waiting=desk().guests.filter(g=>g.phase==='wait').length;
  const trouble=desk().stations.filter(x=>x.status==='dirty'||x.status==='broken').length;
  if(bar){
   bar.hidden=where!=='game';
   const html=`${button('list:stations',trouble?trouble+' gesperrt':waiting?waiting+' warten':'Geräte','sm'+(trouble?' bad':''),'config')}${button('wave','Stoßzeit','sm','people')}`;
   if(bar._html!==html){bar._html=html;bar.innerHTML=html}
  }
 }
 function wave(){
  if(read().game.running)return popup('Stoßzeit planen',msg('Halte die Uhr vor dem Gruppenbesuch an.')+btn('pilot:pause','Uhr anhalten','accent'));
  popup('Stoßzeit starten',`<p>In den nächsten 20 Spielminuten kommen zusätzliche Gäste. Der Manager prüft jeden Eintritt. Die normale Tagesplanung und alle Störungen bleiben aktiv.</p>
   <div class="gymWave">${[4,10,16].map(n=>`<button data-cmd="gym:wave:${n}" class="${n===10?'accent':''}"><b>+${n}</b><small>${n===4?'Kleingruppe':n===10?'Stoßzeit':'Andrang'}</small></button>`).join('')}</div>
   ${msg('Erzeugt Testverträge und gegebenenfalls Zahlungsbelege im aktuellen Spielstand. Die Uhr pausiert anschließend.')}`);
 }
 function post(data,op='sim.life'){
  guard(async()=>{
   closeDialog();
   const old=read(),visits=old.game.counts.granted,denied=old.game.counts.denied;
   const reply=await api(op,{request_id:requestID(),...data});
   if(data.cmd==='wave'){
    selected=null;section='guests';show('');
   }
   received(reply);
   if(data.cmd==='wave')notify((reply.game.counts.granted-visits)+' eingetreten · '+(reply.game.counts.denied-denied)+' abgelehnt');
   else if(data.cmd==='build')notify(buildVerb[data.action]+' · '+format(reply.build.cashCent)+' verfügbar');
   else if(data.cmd==='training')notify(names[data.intervention]+' · erledigt');
  });
 }
 function command([cmd,id,target,rev,price]){
  if(development()){
   if(cmd==='build'){selected=null;section='build';closeDialog();show('');return}
   if(cmd==='ledger')return ledger();
   if(cmd==='buy'||cmd==='sell'||cmd==='preview')return buildAsk(id,cmd==='sell'?cmd:'buy');
   if(cmd==='confirm')return buildAction(id,target,Number(rev),Number(price));
   if(cmd==='left'||cmd==='flip')return buildAction(cmd,id,development().revision);
  }
  if(cmd==='mark'||cmd==='clearMark'){
   if(cmd==='mark')flow.pin(read());else flow.reset();
   render();return
  }
  if(cmd==='list'){
   selected=null;section=['stations','wait'].includes(id)?id:'guests';closeDialog();show('');return
  }
  if(cmd==='guest'||cmd==='station')return choose(cmd,id);
  if(cmd==='route')return itinerary(person(id));
  if(cmd==='wave')return id?post({cmd:'wave',count:Number(id)}):wave();
  if(cmd==='case')return openTab('life:show:'+id);
  if(cmd==='manage')return openTab('inside:'+id);
  if(cmd==='do'&&selected)return post({cmd:'training',intervention:id,target:selected.id});
  if(cmd==='step')return post({cmd:'advance',minutes:Number(id)},'sim.play');
  if(cmd==='day'){lastDay=+id;return balance()}
  if(cmd==='export')return download('Studiobilanz-'+read().site+'-Tag-'+read().game.day+'.json', {format:'studio.season/1',site:read().site,gameTime:read().game.at,seed:read().game.seed,season:season(),stations:desk().stations,build:development()});
  if(cmd==='value')popup('Modellwert im Spiel','<p>Für jede abgeschlossene Einheit gibt es bis zu 3 € für Trainingszeit und 2 € für Motivation. Jede Warteminute kostet 10 Cent. Bei Abbruch zählt die Hälfte. Für unter fünf Trainingsminuten gibt es keinen Wert.</p><p>Das Spiel zieht den Aufwand für Betreuung, Reinigung und Reparaturen ab. Die echte Testbuchhaltung bleibt davon getrennt.</p>');
 }

 function balance(){
  const s=season(), g=read().game;
  if(!s)return;
  const day=s.history.find(x=>x.day===lastDay)||s.history[s.history.length-1];
  const peak=Math.max(1,...s.history.map(x=>x.total)),top=Math.max(1,...s.bands.map(b=>b.total));
  const graph=`<div class="gymPlot">${s.history.map(d=>`<button class="${day.day===d.day?'chosen':''}" aria-label="Tag ${d.day}, ${d.total} Besuche" data-cmd="gym:day:${d.day}"><span>${d.total}</span><i style="height:${Math.round(86*d.total/peak)+3}px"><em style="height:${100*d.returning/Math.max(1,d.total)}%"></em></i><small>${d.day}</small></button>`).join('')}</div>`;
  const body=`<div class="gymRoot seasonRoot">
    <div class="pageTop"><div><div class="eyebrow">${esc(read().site)} · Tag ${g.day} · ${esc(g.at.slice(11,16))} Uhr</div><h1>Studiobilanz</h1></div>
    <div class="row">${button('export','JSON speichern','sm','save')}${btn('game','Zur Spielwelt','accent','game')}</div></div>
    <div class="balanceSummary frame">${stat('Besuche beendet',s.total)}${stat('Pläne geschafft',s.completed)}${stat('Wiederkehr',s.returnRate+' %')}${stat('Stammgäste',s.regulars)}${stat('Ø Motivation',s.motivation+' %')}${stat('Spielbilanz',format(s.netCent))}</div>
    <div class="balanceGrid">
     <div class="frame balances">
      ${head('Besuche pro Spieltag',tag('Letzte '+s.history.length+' Tage','neutral'))}
      ${graph}
      <div class="row spread chartKey"><small><i></i>Erstbesuch oder gleicher Tag</small><small><i></i>Wiederkehr</small></div>
      <div class="chartDetails"><h3>Tag ${day.day}</h3>${stat('Trainiert',day.minutes+' min')}${stat('Ø Wartezeit',day.avgWait+' min')}${stat('Wiederkehr',day.returning)}${stat('Spielbilanz',format(day.netCent))}</div>
      <hr>${head('Wann kommen die Gäste?')}
      <div class="timeBands">${s.bands.map(x=>`<div><b>${esc(x.label)}</b><span><i style="width:${100*x.total/top}%"></i></span><strong>${x.total}</strong><small>Ø ${x.avgWait} min Wartezeit</small></div>`).join('')}</div>
     </div>
     <div class="frame balances">
      <div class="gymRank">${icon('trophy')}<div><small>Stufe ${s.level} von 6</small><h2>${esc(s.title)}</h2></div></div>
      ${s.goals.map((q,i)=>level(q.title,q.current,q.target,i===0?'gold':'')).join('')}
      <small>Jede Woche beginnt mit einem neuen Ziel. Stammgäste haben an mindestens drei Tagen trainiert.</small>
     </div>
     <div class="frame balances">${head('Regelmäßige Gäste',tag(s.social+' Kontakte','neutral'))}
      ${s.favorites.length?`<div class="gymRegulars">${s.favorites.map(p=>`<div>${avatar(p)}<div class="who"><h3>${esc(p.name)}</h3><small>${p.days} Tage · ${p.visits} Besuche · zuletzt Tag ${p.lastDay}</small></div>${tag(p.motivation+' %')}</div>`).join('')}</div>`:msg('Nach den ersten Trainingstagen siehst du hier Gäste mit mehreren Besuchen.')}
      <p class="small">Die Prozentzahl zeigt die letzte Motivation. ${read().life.social?'Gute Erlebnisse begünstigen den nächsten Besuch.':'Aktiviere soziale Effekte in den Schichtregeln, damit Erlebnisse die Wiederkehr beeinflussen.'}</p>
     </div>
     <div class="frame balances">${head('Spielbilanz',button('value','Berechnung','link','coin'))}
      <div>${kv('Modellwert der Besuche','<b>'+format(s.valueCent)+'</b>')}${kv('Aufwand','<b>− '+format(s.costCent)+'</b>')}</div>
      <div class="gymNet"><b>Saldo im Spiel</b><strong>${format(s.netCent)}</strong></div>
      <small>Diese Modellrechnung bleibt getrennt von den Rechnungen und Umsätzen der Verwaltung.</small>
      ${s.recent.slice(0,3).map(r=>`<div class="gymReview"><div class="row spread"><b>${esc(r.name)}</b>${tag(format(r.valueCent),'neutral')}</div><p>${esc(r.text)}</p><small>Tag ${r.day} · ${r.minutes} min Training · ${r.wait} min gewartet</small></div>`).join('')}
     </div></div>
     ${development()?`<div class="frame balances">
      ${head('Ausbau',button('build','Studio ausbauen','sm accent','add'))}
      <div class="floorStats">${stat('Baubudget',format(development().cashCent))}${stat('Wiederverkaufswert',format(development().resaleCent))}
       ${stat('Betrieb pro Tag',format(development().dailyCent))}${stat('Spielvermögen',format(development().worthCent))}${button('ledger','Kassenbuch','link','coin')}</div>
      <small>Die Spielbilanz fließt ins Baubudget. Anlagen und Betriebskosten sind im Kassenbuch getrennt erfasst.</small>
     </div>`:''}
     <div class="frame balances">
      ${head('Wo entstehen Wartezeiten?',tag('Seit Trainingsbeginn','neutral'))}
      <small>Gäste können gleichzeitig warten. Die Wartezeit zählt jede Person einzeln und umfasst auch die Zeit bis zum Kursstart. Klicke auf eine Station, um sie zu prüfen.</small>
      <div class="gymBottleneck">${[...desk().stations].sort((a,b)=>b.waitMinutes-a.waitMinutes||b.busyMinutes-a.busyMinutes).map(x=>
       `<button data-cmd="gym:station:${x.id}">${tile(x.id)}<span><b>${esc(x.name)}</b><small>${x.used} Einheiten · ${x.busyMinutes} min belegt</small></span><strong>${x.waitMinutes} min</strong></button>`).join('')}</div>
     </div></div>`;
  set('page',body);
 }
 return {command,choose,waitView(){checkSite();return section==='wait'},reset(){flow.reset();selected=null;section='guests'},update,render,balance,highlight(){checkSite();return selected}};
};
