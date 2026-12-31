/* Missionsauswahl. Der Server liefert Zeitfenster, gemessene Ziele und Wertung. */
'use strict';
window.createCampaign=({read,api,requestID,received,guard})=>{
 const model=()=>read().campaign;
 const chapter=id=>model().chapters.find(x=>x.code===id);
 let site='',selected='',lastDraw='',lastNumber=0,revision=0;
 const num=x=>Number(x).toLocaleString('de-DE');
 const pad=x=>String(x).padStart(2,'0');
 const clock=x=>x.slice(8,10)+'.'+x.slice(5,7)+'. · '+x.slice(11,16);
 const size=x=>x>=1440&&x%1440===0?x/1440+' Tage':x>=60&&x%60===0?x/60+' h':x+' min';
 const left=x=>[Math.floor(x/1440)?Math.floor(x/1440)+' T':'',Math.floor(x%1440/60)?Math.floor(x%1440/60)+' h':'',x%60?x%60+' min':''].filter(Boolean).join(' ')||'0 min';
 const button=(cmd,label,c='',i='')=>btn('mission:'+cmd,label,c,i);
 const scores={'timeout':'Zeit abgelaufen',finish:'Abgegeben',abandon:'Abgebrochen'};
 const colors={rush:'#ffe0a2',care:'#b4e9ff',expansion:'#a5efcd',club:'#ffc6c0',legend:'#e1d4ff'};
 const glyph={
  rush:['....kkk....','...kyyk....','..kyyyk....','..kyykk....','.kyyykkkk..','kyyyyyyyk..','kkkkoyyk...','...koyk....','..koyk.....','..kyk......','..kk.......'],
  care:['...........','.kkkkkkkk..','kwwwwwwwwk.','kwbbbbbwwk.','kwwwwwwwwk.','kwbbwwwwwk.','kwwwwwwwwk.','.kwkkkbbk..','.kk...kkk..','...........','...........'],
  expansion:['...........','...........','..kk...kk..','.krk...krk.','korkkkkkoak','kwrkaaaakar','korkkkkkork','.krk...krk.','..kk...kk..','...........','...........'],
  club:['...........','.kkk...kkk.','krrrk.krrrk','krwwrkrorrk','krwrrrrorrk','krrrrrrrork','.krrrrrork.','..krrrork..','...krork...','....krk....','.....k.....'],
  legend:['..kkkkkkk..','kkywyyookkk','kyywyyookyk','kkkwyyookkk','.kkyyyookk.','...kyyok...','....kyk....','....kyk....','..kkkkkkk..','..kwyyyok..','..kkkkkkk..']};
 const shades={k:'#152744',y:'#ffdb5f',w:'#fffdf0',r:'#f76054',b:'#3595bf',o:'#ed933f',a:'#8eacc3'};
 function sprite(k){
  let xml='';
  glyph[k].forEach((line,y)=>[...line].forEach((c,x)=>{
    if(shades[c])xml+=`<rect x="${x}" y="${y}" width="1" height="1" fill="${shades[c]}"/>`
  }));
  return `<svg class="questSprite" viewBox="0 0 11 11" aria-hidden="true" shape-rendering="crispEdges">${xml}</svg>`;
 }
 const starPath='M5 0h2v2h1v2h4v2h-1v1h-1v1H9v2h1v2H8v-1H6v-1H5v1H4v1H2v-2h1V8H2V7H1V6H0V4h4V2h1z';
 const stars=n=>`<span class="questStars" role="img" aria-label="${n} von 3 Sternen">${[1,2,3].map(i=>`<svg viewBox="-1 -1 14 14" shape-rendering="crispEdges"><path d="${starPath}" stroke="#1b2b45" stroke-width=".8" fill="${n>=i?'#ffcd37':'#e0e7e9'}"/></svg>`).join('')}</span>`;
 // Kleine Pixelpostkarte. Alle Formen sind eigene, lokal gezeichnete Motive.
 const postcard=(()=>{let rects='';
   function r(x,y,w,h,fill){rects+=`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"/>`}
   const night='#172545',navy='#263b60',apricot='#ffb46f',cream='#fff0bb',orange='#f87849';
   r(0,0,168,72,'#719ecd');r(0,15,168,52,'#9ccde2');r(0,26,168,40,'#ffcd96');
   for(let i=0;i<18;i++){let d=Math.round(Math.sqrt(81-(i-8.5)**2));r(112-d,7+i,2*d,1,i<11?cream:'#ffdb87')}
   for(const [x,y] of [[22,15],[128,18],[68,6]]){r(x,y,25,2,cream);r(x+6,y-2,12,2,cream);r(x+8,y-3,6,1,cream);r(x-4,y+2,32,1,'#ffd7af')}
   for(let x=0;x<168;x+=4)r(x,29-Math.floor(4*Math.sin(x/11)+2*Math.cos(x/6)),4,12,'#637faa');
   r(0,35,168,37,'#4787af');
   for(let i=0;i<21;i++)r(100+(i*19)%12,35+i,3+i%7,1,i%3?apricot:cream);
   for(let i=0;i<22;i++)r(9+(i*41)%149,37+(i*9)%27,2+i%8,1,'#84bad0');
   r(0,46,87,26,navy);r(0,49,94,23,'#296872');r(0,52,98,20,'#408976');r(0,55,104,17,'#79bb80');
   function pine(x,y,height){r(x-1,y-height,2,height,night);for(let i=0;i<height-4;i+=2){const w=1+Math.floor(i/4);r(x-w,y-height+i,w*2,2,navy);r(x,y-height+i,w,1,'#30736d')}}
   pine(19,54,30);pine(30,53,22);pine(89,52,25);pine(95,54,19);
   r(33,22,51,33,night);r(35,24,47,29,'#f3bf7b');r(31,20,55,4,navy);r(33,20,52,1,cream);
   for(let i=0;i<2;i++){
    const y=26+14*i;r(35,y,47,10,navy);
    for(let j=0;j<7;j++){const x=36+j*6;r(x,y+1,5,8,j%3?cream:apricot);r(x,y+1,5,2,'#d67554');r(x+1,y+5,3,4,j%3?'#ffc376':'#e68756')}
    r(32,y+10,53,2,navy);
   }
   r(53,38,12,17,night);r(54,39,10,3,orange);r(55,43,8,11,'#57aab7');r(58,43,1,11,navy);r(47,11,23,11,night);
   r(50,16,17,1,cream);r(53,13,2,7,apricot);r(62,13,2,7,apricot);r(51,14,1,5,orange);r(65,14,1,5,orange);
   r(74,5,1,15,night);r(75,5,7,5,orange);r(82,7,4,4,'#c44946');
   r(0,56,118,2,'#b67c5e');r(0,58,118,2,night);r(73,60,2,4,night);r(114,60,2,5,night);
   r(0,60,78,12,navy);r(0,63,88,9,night);r(30,64,16,1,'#54869a');
   r(135,45,19,1,night);r(137,46,15,2,'#a95942');r(144,26,1,19,night);
   for(let i=0;i<15;i++){const w=1+Math.floor(i/2);r(144-w,29+i,w,1,cream);r(145,30+i,w,1,orange)}
   return `<svg class="questScene" viewBox="0 0 168 72" preserveAspectRatio="xMaxYMid slice" aria-hidden="true" shape-rendering="crispEdges">${rects}</svg>`
 })();
 const series=window.createSeries({read,api,requestID,received,guard,sprite,postcard});
 let showSeries=false;
 function ribbon(where){
   const el=$('questRibbon'),c=model(),a=c?.active;
   if(!el)return;
   const run=read().series?.active;
   el.hidden=where!=='game'||!(a||run);
   if(!el.hidden&&run){
    const plan=read().series.plans.find(x=>x.code===run.code);
    showSeries=true;
    el.innerHTML=`<span>${sprite('care')}<b>${esc(plan.title)}</b></span><span class="questTopTarget">Schichtserie · ${run.elapsed} / ${run.duration} min</span><span>${run.duration-run.elapsed} min ${icon('arrow')}</span>`;
    return
   }
   if(el.hidden)return;
   const goal=a.goals[0];
   el.innerHTML=`<span>${sprite(a.code)}<b>${esc(chapter(a.code).title)}</b></span><span class="questTopTarget">${esc(goal.label)} · ${num(goal.value)} / ${num(goal.target)}</span>
    <span>${stars(a.stars)} <b>${left(a.left)}</b> ${icon('arrow')}</span>`;
 }
 function menu(c){
   return c.chapters.map((x,i)=>{
    const on=x.code===selected,playing=x.code===c.active?.code;
    return `<button type="button" class="questTile${on?' selected':''}" data-cmd="mission:select:${x.code}" aria-pressed="${on}">
      <i style="background:${colors[x.code]}">${sprite(x.code)}</i>
      <span><small>0${i+1} · ${size(x.duration)}${playing?' · Läuft':''}</small><strong>${esc(x.title)}</strong></span>
      ${stars(x.best)}</button>`
   }).join('')
 }
 function objective(g,i){
  const show=n=>g.metric==='margin'?format(n):num(n);
  return `<div class="questGoal${g.done?' solved':''}">
    <i>${g.done?icon('check'):'0'+(i+1)}</i><div><div class="questGoalLine"><span>${i?'Bonus':'Hauptziel'} · ${esc(g.label)}</span>
      <b>${show(g.value)} / ${show(g.target)}</b></div>
      <div class="questMeter" role="progressbar" aria-label="${esc(g.label)}" aria-valuenow="${g.percent}" aria-valuemin="0" aria-valuemax="100"><span style="width:${g.percent}%"></span></div></div></div>`
 }
 function details(c,x){
   const a=c.active?.code===x.code?c.active:null,other=c.active&&!a;
   const latest=c.history.find(h=>h.code===x.code);
   const goals=a?.goals||x.goals;
   const g=read().game;
   const action=other?button('select:'+c.active.code,'Zur laufenden Mission','accent','arrow'):
    g.running?btn('pilot:pause','Uhr anhalten','accent','pause'):
    a?`${a.stars?button('finish','Sterne sichern','accent','trophy'):btn('game','Zur Spielwelt','accent','game')}${button('abandon','Abbrechen','sm')}`:
    x.available?button('start:'+x.code,latest?'Erneut starten':'Mission starten','accent','play'):tag('Spieljahr endet zu früh','warn');
   return `<section class="frame questMain" id="questDetail">
    <div class="questHeading" style="background:${colors[x.code]}">
     <div><small>${a?'Versuch '+a.number+' · '+(a.practice?'Übung':'Wertung'):size(x.duration)+' Zeit · '+(c.practice?'Übung':'Wertung')}</small>
      <h2>${esc(x.title)}</h2><p>${esc(x.story)}</p></div>
     <div class="questActions">${action}</div></div>
    <div class="questDetails">
     ${a?`<div class="questNow"><strong>${icon('dial')} Noch ${left(a.left)}</strong><small>Ende ${clock(a.dueAt)} Uhr</small>${stars(a.stars)}</div>`:
     latest?`<div class="questNow"><strong>${scores[latest.reason]} · Versuch ${latest.number}</strong><small>${latest.practice?'Übung':'Wertung'} · ${size(latest.minutes)}</small>${stars(latest.stars)}</div>`:''}
     <div class="questGoals">${goals.map(objective).join('')}</div>
     <div class="questHelp"><b>Spieltipp</b><span>${esc(x.hint)}</span></div>
     ${a?.practice||(!a&&c.practice)?msg('Übungswertung im Testprofil. Deine Sterne werden getrennt gespeichert. Für den Ligafortschritt vor Missionsbeginn ein Spielprofil aktivieren.','warn'):''}
     <div class="questTools">${btn('gym:wave','Stoßzeit','sm','people')}${btn('gym:build','Ausbau','sm','add')}${btn('events','Ereignisse','sm','events')}${btn('life:shift','Schicht','sm','shift')}${btn('life:board','Board','sm','board')}</div>
     ${a?`<div class="questTime"><span>${tag(g.running?'Läuft':'Pausiert',g.running?'':'neutral')} <b>${g.at.slice(11,16)} Uhr</b></span><div class="questTools">
      ${btn(g.running?'pilot:pause':'pilot:start',g.running?'Pause':'Weiter','sm',g.running?'pause':'play')}
      ${btn('pilot:jump60','+ 1 h','sm')}${x.duration>=1440?btn('pilot:jump1440','+ 1 Tag','sm'):''}${x.duration>10080?btn('pilot:jump10080','+ 7 Tage','sm'):''}
      ${btn('simulation','Tempo','link','simulation')}</div></div>`:''}
     <small class="questFoot">Bestwert im Spiel ${x.best}/3 · Übung ${x.testBest}/3 · ${a?'Sobald das Hauptziel erfüllt ist, kannst du pausieren und die Wertung sichern.':'Erst die Mission starten, dann Aktionen ausführen.'}</small>
    </div></section>`
 }
 function history(c){
  if(!c.history.length)return '';
  return `<section class="frame questHistory"><div class="row spread"><h2>Deine Ergebnisse</h2>${tag('Letzte '+c.history.length,'neutral')}</div>
    ${c.history.map(v=>`<button data-cmd="mission:review:${v.number}">
      <span><small>#${v.number} · ${v.practice?'Übung':'Spiel'}</small><b>${esc(chapter(v.code).title)}</b></span>
      <span><small>${clock(v.endedAt)} Uhr</small><b>${scores[v.reason]}${v.record?' · Rekord':''}</b></span>${stars(v.stars)}${icon('arrow')}</button>`).join('')}</section>`
 }
 function draw(){
  const s=read(),c=model(),cur=chapter(selected);
  if(!cur)return;
  const marker=JSON.stringify([s.site,c.revision,selected,c.active,s.game.running]);
  if($('questDetail')&&lastDraw===marker)return;
  lastDraw=marker;
  const offset=document.querySelector('.questList')?.scrollLeft||0;
  const focused=document.activeElement?.closest('#questRoot [data-cmd]')?.dataset.cmd;
  $('page').innerHTML=`<div id="questRoot">
   <div class="questTitle"><div><div class="eyebrow">${esc(s.site)} · Kampagne</div><h1>Studio-Liga</h1></div>
    <div class="questTools">${s.series?button('series','Schichtserien','sm seriesEntry','dial'):''}${button('rules','Regeln','sm','cases')}${button('export','Ergebnisse','sm','save')}${btn('game','Zur Karte','accent','game')}</div></div>
   <div class="frame questHero"><div><small>Dein Rang</small><h2>${esc(c.rank)}</h2>
   <span>${c.more?'Noch '+c.more+(c.more===1?' Stern':' Sterne')+' bis zum nächsten Rang.':'Alle fünf Missionen mit drei Sternen gemeistert!'}</span></div>
   <div class="questShelf"><strong>${c.stars} <i>/ ${c.maxStars} Sterne</i></strong>
   <div aria-hidden="true">${Array.from({length:15},(_,i)=>`<i class="${i<c.stars?'won':''}"></i>`).join('')}</div></div>
   ${postcard}</div>
   <div class="questGrid"><div class="questList" role="group" aria-label="Mission wählen">${menu(c)}
   <small>Jede Mission ist frei wählbar. Das Hauptziel bringt einen Stern. Zwei weitere sind als Bonus möglich.</small></div>
   ${details(c,cur)}</div>${history(c)}</div>`;
  document.querySelector('.questList').scrollLeft=offset;
  if(focused)document.querySelector('#questRoot [data-cmd="'+focused+'"]')?.focus({preventScroll:true})
 }
 function update(where){
   const s=read(),c=model();
   ribbon(where);
   if(!c)return;
   if(site!==s.site){
    showSeries=!!s.series?.active;
    site=s.site;selected=c.active?.code||c.history[0]?.code||c.chapters[0].code;
    lastNumber=c.history[0]?.number||0;revision=c.revision;
   }else if(c.revision!==revision){
    revision=c.revision;
    if(c.active)selected=c.active.code;
    const h=c.history[0];
    if(h&&lastNumber!==h.number){
      lastNumber=h.number;
      if(!c.active)selected=h.code;
      if(h.reason==='timeout')notify(chapter(h.code).title+' · '+h.stars+'/3 Sterne · Ergebnis unter Missionen')
    }
   }
   if(where==='campaign')showSeries&&s.series?series.draw():draw()
 }
 function command([op,id,rev,...rest]){
  if(op==='series'&&read().series){showSeries=true;return series.command([id,rev,...rest])}
  if(op==='league'){showSeries=false;return draw()}
  const c=model(),a=c.active,x=chapter(id);
  if(op==='select'&&x){
   selected=id;draw();
   if(innerWidth<861)$('questDetail').scrollIntoView({block:'start'});return
  }
  if(op==='export')return download('Missionen-'+site+'.json',{format:'studio.campaign/1',site,at:read().game.at,campaign:c});
  if(op==='rules')return popup('Spielregeln',
   '<p>Wähle eine Mission und starte sie bei pausierter Uhr. Die Ziele zählen neu verbuchte Abschlüsse und Aktionen ab diesem Moment. Bereits laufende Besuche können mit ihrem Abschluss punkten.</p>'+
   '<p>Das Hauptziel ist Pflicht. Jedes Bonusziel bringt einen weiteren Stern. Sichere ein Ergebnis vorzeitig bei pausierter Uhr oder warte bis zum Ablauf. Die Zeit läuft auch beim Vorspulen weiter.</p>'+
   '<p>Je Mission gilt die höchste Sternzahl. Im Testprofil, auch nach einem Wechsel während des Versuchs, zählt nur die getrennte Übungswertung. Der Start ändert weder Ereignisse noch Besuchsplanung. Ein neuer Versuch setzt deinen Spielstand nicht zurück.</p>'+
   '<p>Wiederholungen, Trainingstage und Einsatzkosten kannst du in der Bilanz nachlesen. Beim Monatsziel zählen abgeschlossene Trainings abzüglich Betreuung und laufender Gerätekosten im Spielmodell.</p>'+btn('season','Bilanz öffnen','accent','season'));
  if(op==='review'){
    const v=c.history.find(z=>z.number===+id);if(!v)return;
    return popup(chapter(v.code).title,`<div class="questNow"><strong>${scores[v.reason]}</strong>${stars(v.stars)}</div>
     <div class="questGoals">${v.goals.map(objective).join('')}</div>
     ${kv('Versuch','#'+v.number+' · '+(v.practice?'Übung':'Spiel'))}${kv('Startwert',String(v.seed))}${kv('Beginn',clock(v.startAt))}${kv('Ende',clock(v.endedAt))}
     ${kv('Gespielt',left(v.minutes))}${v.reason==='abandon'?msg('Ein abgebrochener Versuch bringt keine Sterne.','warn'):''}`)
  }
  if(op==='start'&&x&&!a)return popup(x.title,`<p>${esc(x.story)}</p>${kv('Dauer',size(x.duration))}${kv('Wertung',c.practice?'Übung':'Studio-Liga')}
    <small>Die Zeit bleibt angehalten. Eingestellte Ereignisse und offene Fälle bleiben erhalten. Nur neue Ergebnisse zählen.</small>`+
    button('accept:'+id+':'+c.revision,'Mission starten','accent','play'));
  if(['finish','abandon'].includes(op)&&a)return popup(op==='finish'?'Wertung sichern?':'Wirklich abbrechen?',
   msg(op==='finish'?'Der Versuch endet mit '+a.stars+' von 3 Sternen.':'Dieser Versuch endet ohne Sterne. Der Spielstand und frühere Rekorde bleiben bestehen.',op==='finish'?'':'warn')+
   button((op==='finish'?'submit:':'stop:')+a.code+':'+c.revision,op==='finish'?'Jetzt sichern':'Versuch abbrechen',op==='finish'?'accent':'danger'));
  const action={accept:'start',submit:'finish',stop:'abandon'}[op];
  if(!action||!x)return;
  return guard(async()=>{
    closeDialog();
    const next=await api('sim.life',{cmd:'campaign',action,code:id,revision:Number(rev),request_id:requestID()});
    selected=id;received(next);
    notify(action==='start'?'Mission läuft · Spieluhr pausiert':action==='finish'?'Wertung gesichert.':'Versuch beendet.')
  })
 }
 return {command,update}
};
