/* Momentaufnahme des aktuellen Standorts. Der Simulator bestimmt die Reihenfolge. */
'use strict';
window.createWaitView=()=>{
 let mark=null;
 const visit=g=>[g.member_id,g.contract_id,g.start].join(':');
 const signature=r=>JSON.stringify([r.site,r.game.seed,r.game.day]);
 const waiting=r=>r.training.guests.filter(g=>g.phase==='wait');
 const zonesOrder=['cardio','weights','course'];
 function reset(){mark=null}
 function pin(r){
  const m=r.training;
  mark={key:signature(r),at:m.at.slice(11,16),elapsed:m.elapsed,ids:new Set(waiting(r).map(visit))}
 }
 function compare(r){
  const m=r.training;
  if(!mark||mark.key!==signature(r)||m.elapsed<mark.elapsed){reset();return ''}
  const seen=m.guests.filter(g=>mark.ids.has(visit(g)));
  const still=seen.filter(g=>g.phase==='wait').length;
  const training=seen.filter(g=>g.phase==='train'||g.phase==='course').length;
  const other=seen.length-training-still,left=mark.ids.size-seen.length;
  const added=waiting(r).length-still;
  return `<section class="waitDelta" data-before="${mark.ids.size}" data-new="${added}">
   <div class="row spread"><b>Seit ${esc(mark.at)} Uhr · +${m.elapsed-mark.elapsed} min</b>
   <button class="link" data-cmd="gym:clearMark">Lösen</button></div>
   <p>Damals wartend <b>${mark.ids.size}</b> · jetzt im Training <b>${training}</b> · weiter oder erneut wartend <b>${still}</b></p>
   <small>${other} in anderen Phasen · ${left} weg · ${added} neu in der Warteschlange</small></section>`
 }
 function render(r){
  const m=r.training,queue=waiting(r).sort((a,b)=>b.phaseMinutes-a.phaseMinutes||a.member_id-b.member_id);
  const old=compare(r);
  const longest=queue[0]?.phaseMinutes||0;
  const lanes=zonesOrder.map(zone=>{
    const machines=m.stations.filter(x=>x.zone===zone).sort((a,b)=>a.slot-b.slot);
    const count=machines.reduce((sum,s)=>sum+s.queue.length,0);
    const free=machines.filter(s=>s.status==='free'&&!s.hold&&!s.queue.length).length;
    const items=machines.map(s=>{
     const title=s.queue.length?'Wartend · '+s.queue.length:s.hold?'Gesperrt':({busy:'Belegt',dirty:'Schmutz',broken:'Defekt',free:'Frei'})[s.status];
     const cls=s.queue.length?'wait':s.hold||s.status==='dirty'||s.status==='broken'?'fault':s.status;
     return `<button type="button" class="waitSlot ${cls}" data-cmd="gym:station:${esc(s.id)}" title="${esc(s.name)} · ${esc(title)}" aria-label="${esc(s.name)} · ${esc(title)}">${s.queue.length||({free:'✓',busy:'•',fault:'×'})[cls]}</button>`
    }).join('');
    return `<div class="waitLane"><div><b>${esc(zones[zone])}</b><small>Wartend · ${count}</small></div>
      <div class="waitSlots">${items}</div><strong>${free} frei</strong></div>`
  }).join('');
  const people=queue.map(g=>{
   const station=m.stations.find(x=>x.id===g.station);
   const pos=(station?.queue.indexOf(g.member_id)??-1)+1;
   const course=station?.zone==='course';
   const share=Math.max(0,Math.min(100,Math.round(100*g.phaseMinutes/Math.max(1,g.patience))));
   const label=course?'Kursbeginn':station?.name||'Gerät';
   return `<button type="button" class="waitGuest" data-cmd="gym:guest:${g.member_id}" data-minutes="${g.phaseMinutes}">
    ${avatar(g)}<span><b>${esc(g.name)}</b><small>${esc(label)}${pos?' · Platz '+pos:''}</small>
     <i class="waitTrack"><i style="width:${share}%" class="${share>=75?'late':''}"></i></i></span>
    <strong>${g.phaseMinutes} min<small>von ${g.patience}</small></strong></button>`
  }).join('');
  return `<section class="waitView">
    <div class="waitMap"><div class="row spread"><b>Wartezeiten</b><span>${esc(m.at.slice(11,16))} Uhr</span></div>
    ${lanes}<small>✓ frei · • belegt · × gesperrt · Zahl = wartend</small></div>
    <div class="row spread"><strong>${queue.length?'Längste Wartezeit · '+longest+' min':'Niemand wartet'}</strong>
    <button class="link" data-cmd="gym:mark">${old?'Neu merken':'Stand merken'}</button></div>
    ${old}${people?`<div>${people}</div><small>Balken zeigen die aktuelle Wartezeit im Verhältnis zur Geduld. Kursgäste warten auch auf den gemeinsamen Start.</small>`:
    '<small>Gerät antippen oder eine Stoßzeit auslösen. Auf der Karte stehen die Warteminuten direkt bei den Gästen.</small>'}
    </section>`
 }
 return {pin,render,reset}
};
