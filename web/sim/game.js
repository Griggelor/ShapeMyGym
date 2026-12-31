/* Spielcontroller. Das Backend bleibt für sämtliche Entscheidungen maßgeblich. */
(()=>{
'use strict';
let editor,controller,life,gym,eventControls,campaign;
const [key,initialSite]=location.hash.slice(1).split('~');
const secret=key||sessionStorage.getItem('sim-key')||'';
if(key){sessionStorage.setItem('sim-key',key);history.replaceState(null,'','/spiel')}
let token='',site=initialSite||sessionStorage.getItem('sim-site')||'Nord',s,world,catalog,defaults;
let page='game',tab='training',zone='',selection=0,speed=1,busy=false,active=false,stamp=0;
let slot='',bannerTimer,group='',reports={},caseNow='',logFilter='',logType='',stop=false,courseId=0;
const current=()=>s.people.find(p=>p.id===selection)||s.people[0];
const occupant=()=>s.inside.find(x=>x.member_id===current().member_id);
const statuses={game:'Spielwelt',campaign:'Missionen',simulation:'Spielmodus',events:'Ereignisse',season:'Bilanz',cases:'Prüfstand',log:'Protokoll',config:'Einstellungen'};
const panels={entry:'Besuch',desk:'Studio',door:'Tür'};
const api=async(op,data={},target=site)=>{
 const probe=op==='link.status';
 if(!probe&&bridge.waiting())throw Error('Auf den Manager warten.');
 let r,body;
 try{
  const headers={'X-Start':secret,'Content-Type':'application/json'};
  if(!probe)headers['X-Session']=token;
  r=await fetch('/api/v1',{method:'POST',headers,redirect:'error',body:JSON.stringify(probe?{op}:{op,_site:target,...data})});
  body=await r.json();
 }catch(error){
  if(bridge.version()&&['sim.play','sim.life','sim.action','sim.config'].includes(op)){
   // Keine Wiederholung über die Grenze zwischen zwei Managerstarts hinweg.
   showConnection(false);
   throw Error('Bestätigung fehlt. Vor einer Wiederholung zuerst Spielstand und Protokoll prüfen.');
  }
  throw error
 }
 if(r.status===401)throw Error('Sitzung abgelaufen. Spielwelt neu laden.');
 if(!r.ok)throw Error((body.error||'Lokaler Dienst nicht erreichbar.')+(body.ref?' · Support-ID '+body.ref:''));return body
};
const bridge=window.createManagerLink({status:()=>api('link.status'),site:()=>site,freeze:()=>{
 stamp++;stop=true;token='';closeDialog();world?.destroy();showConnection(false);
}});
const requestID=()=>Array.from(crypto.getRandomValues(new Uint32Array(4)),x=>x.toString(16).padStart(8,'0')).join('');
function showConnection(ok){
 const offline=!ok||s&&!s.door.power;
 const label=slot?'Spielstand '+slot:'Verbunden';
 $('link').textContent=!ok?'Getrennt':offline?'Netzstörung':label+(bridge.version()?' · Manager '+bridge.version():'');
 $('link').className='pill'+(offline?' bad':'');
 $('link').title=ok?'Gemeinsamer Spielstand mit der Verwaltung':'Startfenster prüfen';
}
let signKey='',signRaster=null;
const brandHeader=$('simBrand'),genericSign=brandHeader.querySelector('svg').outerHTML;
function studioIdentity(){
 const b=s.brand||{},key=[site,b.revision,b.label,b.name,b.accent,b.logo].join('|');
 if(key===signKey)return;
 signKey=key;signRaster=null;
 let title=b.name||'ShapeMyGym';
 brandHeader.innerHTML=genericSign;
 if(typeof b.logo==='string'&&b.logo.length===49152&&/^[a-zA-Z0-9+/]+$/.test(b.logo)){
  const png=document.createElement('canvas'),ctx=png.getContext('2d'),img=new Image();
  png.height=png.width=96;
  const pixels=ctx.createImageData(96,96),raw=atob(b.logo);
  for(let i=0;i<raw.length;i++)pixels.data[i]=raw.charCodeAt(i);
  ctx.putImageData(pixels,0,0);
  img.src=png.toDataURL();img.alt='';brandHeader.innerHTML='';brandHeader.append(img);signRaster=png;
 }
 const wrap=document.createElement('div'),word=document.createElement('span'),sub=document.createElement('small');
 word.className=title.length>10?'signName compact':'signName';word.textContent=title;
 if(title==='ShapeMyGym')word.innerHTML='Shape<b>My</b>Gym';
 sub.textContent=b.operator||'STUDIO SIMULATOR';
 if(title==='ShapeMyGym'&&!signRaster&&!b.operator){
  brandHeader.textContent='';brandHeader.appendChild($('smgDefault').content.cloneNode(true));
 }else{
  wrap.append(word,sub);brandHeader.append(wrap);
 }
 brandHeader.title=title+' · '+(b.operator||'ShapeMyGym')+' · '+(b.label||site);
 document.title=title+' · '+(b.label||site)+' · ShapeMyGym Simulator';
 for(const opt of $('site').options){const id=opt.value;opt.value=id;if(id===site && b.label)opt.textContent=b.label}
}
function displayWorld(){
 studioIdentity();
 const d=s.door,c=s.config,g=s.game;
 const clock=(g.enabled||g.primed)?g.at.slice(11,16):c.clock;
 const factor=g.running?(g.speed>=60?2.5:g.speed>=15?1.5:1):1;
 world.update({site,brand:s.brand||null,signRaster,signKey,speed:page==='game'?speed*factor:0,selected:tab==='shift'?life.zone()||'':zone,hour:+clock.slice(0,2),
  emergency:d.latched,alarm:d.alarm,locked:d.locked,magnet:d.magnet,doorOpen:d.held,offline:!d.power||c.scenario==='offline',people:s.inside,occupancy:s.inside.length,
  training:s.training||null,waitView:page==='game'&&tab==='training'&&gym.waitView(),highlight:tab==='training'?gym.highlight():null,minute:+clock.slice(3,5),cases:s.life?.cases||[],
  incidents:s.life?.cases||[],extras:s.life?.extras||[],unstaffed:!!s.life?.unstaffed,
  detection:s.life?.detection,signal:s.life?.signal});
 const motion=$('motion');
 motion.innerHTML=icon(speed?'pause':'play');
 motion.title=speed?'Nur Animationen pausieren':'Animationen fortsetzen';
 motion.setAttribute('aria-label',motion.title);
 controller.update();
 life.update(page,tab);gym.update(page,tab);campaign.update(page);
 $('runHint').hidden=page==='simulation'||page==='game'&&!g.error||$('runHint').hidden;
}
function playRecent(before,follow){
 if(page!=='game')return;
 // Bei hohem Zeitraffer nur die neuesten Durchgänge animieren. Alle
 // Entscheidungen liegen unabhängig davon im Verwaltungsjournal.
 const batch=s.events.filter(e=>e.seq>before.seq);
 const visits=batch.filter(e=>['visit','scan','replay','foreign','expired','exit'].includes(e.action));
 const passage=follow&&visits.find(e=>e.action==='visit'&&e.allowed&&e.contract_id===follow.contract);
 if(visits.length>4&&s.training){
  const n=visits.filter(e=>e.allowed).length;
  $('banner').textContent=n+' eingetreten · '+visits.filter(e=>e.action==='exit').length+' ausgecheckt · '+visits.filter(e=>e.decision==='denied').length+' abgelehnt';
  $('banner').className='';$('banner').hidden=false;
  clearTimeout(bannerTimer);bannerTimer=setTimeout(()=>$('banner').hidden=true,2400);
 }else if(visits.length)visits.slice(0,4).reverse().forEach(e=>play(e,e===passage?follow.id:0));
 else if(batch.length)play(batch[0]);
}
function play(e,follow=0){
 if(!e)return;
 if(['visit','scan','replay','foreign','expired'].includes(e.action)||e.action==='exit')world.play({member_id:e.member_id,name:e.name||'Gast',allowed:!!e.allowed,pending:!!e.pending,exit:e.action==='exit',zone:e.zone||'desk',follow});
 if(page!=='game')return;
 const bad=e.pending||e.decision==='denied'||e.decision==='warning'||['unknown','failed'].includes(e.status);
 const a=$('banner');a.className=bad?'alert':'';a.hidden=false;
 a.textContent=(e.name?e.name+' · ':'')+e.reason+(e.replay?' · 2. Scan: '+e.replay.reason:'');
 clearTimeout(bannerTimer);bannerTimer=setTimeout(()=>a.hidden=true,4000);
}
function navigation(){
 $('nav').innerHTML=Object.entries(statuses).filter(([k])=>(k!=='campaign'||s.campaign)&&(k!=='season'||s.season)&&(k!=='events'||s.events36)).map(([k,v])=>btn(k,v,page===k||k==='cases'&&page==='custom'||k==='game'&&page==='board'?'on':'',k)).join('');
 $('game').hidden=page!=='game';$('page').hidden=page==='game';
 $('site').value=site;$('site').disabled=active||busy;
}
function stats(){
 const n=s.people.filter(p=>p.pending).length;
 $('metrics').innerHTML=[['people','Im Studio',s.life?.physical??s.inside.length,' / '+s.config.capacity],['check','Freigaben',s.stats.granted,''],['stop','Abgelehnt',s.stats.denied,''],['cases','Prüffälle',n,'']].map(([i,k,v,x])=>`<div class="metric" title="${k}">${icon(i)}<span class="mlabel">${k}</span><b>${v}<em>${x}</em></b></div>`).join('');
}
function feed(){
 let last=s.events.slice(0,3);
 $('feed').innerHTML=last.length?last.map(e=>entry(e)).join(''):`<div class="event">${tag('Bereit')}<b>${esc(s.config.alias)}</b><span class="reason">Wähle einen Gast und starte den ersten Besuch.</span></div>`;
 let m=Object.keys(missions),todo=m.find(id=>!s.goals.includes(id)),total=s.goals.length;
 $('goals').innerHTML=`<div class="row spread"><h2>${icon('trophy')} Schichtziele</h2>${tag(total+' / '+m.length,total===m.length?'':'warn')}</div><div class="progress"><span style="width:${100*total/m.length}%"></span></div><div class="row spread"><b class="small">${todo?missions[todo]:'Geschafft! Alle Ziele erreicht.'}</b>${btn('goals','Alle Ziele →','link')}</div>`;
}
function profile(p){
 return `<button class="profile" data-cmd="choose" aria-label="Gast auswählen">${avatar(p)}<div class="who"><h2>${esc(p.name)}</h2><p>${esc(p.tariff)} · #${p.id}</p></div>${icon('chevron')}</button>`;
}
function visitPanel(p,inside){
 const c=s.config,partner=isPartner(p);
 const isOpen=p.open_from<=c.clock&&p.open_to>c.clock;
 let action='',main=btn('visit','Besuch starten','primary','qr');
 if(p.pending)action=msg(`<b>Offener Vorgang #${p.pending}</b>Erst abgleichen. ${btn('resolve','Jetzt prüfen','link')}`,'warn');
 else if(inside)action=msg(`${esc(p.name)} ist im Bereich <b style="display:inline">${esc(zones[inside.zone])}</b>. ${btn('desk','Zum Training →','link')}`,'good');
 else if(!partner&&!p.paid)action=msg(`${esc(p.busy?'Zahlungsstatus offen.':'Erstbeleg prüfen.')} ${btn('finance','Zur Zahlung →','link')}`,'warn');
 else if(partner)action=msg(c.autoCheckin?'Testkonto und App-Check-in werden beim Besuch vorbereitet.':`${btn('link','Verknüpfen','sm')} ${btn('checkin','App-Check-in','sm')}`);
 else if(!isOpen)action=msg('Die aktuelle Prüfuhr liegt außerhalb der Tarifzeit.','warn');
 if(!action){
  const last=s.events.find(e=>e.contract_id===p.id&&['scan','issue'].includes(e.stage));
  const result=last?(last.allowed?'Einlass':last.pending?'Prüffall':'Abgelehnt'):'Einlass';
  const step=(i,t,v='')=>'<div class="way '+v+'">'+icon(i)+esc(t)+'</div>';
  const arrow='<div class="arrow">→</div>';
  action='<div class="route">'+step('qr','QR-Code')+arrow+step('cases','Prüfung')+arrow+
    step('entry',result,last?(last.allowed?'good':'failed'):'')+'</div>';
 }
 if(inside)main=btn('desk','Training steuern','primary','people');
 return `<div class="row spread"><h2>Am Eingang</h2><button class="link tariff-test" data-cmd="time" title="Tarifzeit für manuelle Besuche">${icon('dial')}Test ${esc(c.clock)}</button>${btn('new','Neu','link','add')}</div>${profile(p)}
 <div>${kv('Vertragsstatus',p.active&&p.visits!==0?tag('Aktiv'):tag('Gesperrt','bad'))}
 ${kv(partner?'Netzwerk':'Erstbeleg',badge(p))}
 ${kv('Zutrittszeit',`<b>${p.open_from} – ${p.open_to}</b>`)}
 ${p.visits>=0?kv('Guthaben',`<b>${p.visits} Besuche</b>`):''}</div>
 <hr>${select('scenario','Testbedingung',scenarios,c.scenario)}
 ${action}<div class="end stack">${main}<div class="cols">${btn('special','Sonderfälle','','cases')}${btn('scan','QR einlesen','','qr')}</div></div>`;
}
function studioPanel(p,inside){
 let course=s.courses.find(x=>x.id===courseId)||s.courses[0],booking=course?course.bookings.indexOf(p.member_id):-1;
 return `<div class="row spread"><h2>${esc(zones[zone]||'Studiobetrieb')}</h2>${btn('occupants','Im Studio · '+(s.life?.physical??s.inside.length),'link')}</div>
 ${profile(p)}
 ${inside?`<div class="row spread">${tag(zones[inside.zone])}${tag(inside.locker?'Spind '+inside.locker:'Kein Spind','neutral')}${btn('exit','Auschecken','sm','entry')}</div>
 <div class="cols">${Object.entries(zones).map(([k,v])=>btn('move:'+k,v,k===inside.zone?'on':'')).join('')}${btn('locker',inside.locker?'Spind freigeben':'Spind nehmen')}</div>`:msg(`Noch nicht eingecheckt. ${btn('entry','Zum Eingang →','link')}`)}
 <hr>${course?`${select('course','Kursplan',Object.fromEntries(s.courses.map(x=>[x.id,x.title+' · '+x.starts.slice(8,10)+'.'+x.starts.slice(5,7)+'. '+x.starts.slice(11)])),course.id)}
 <div class="row spread"><small>${booking>=0?(booking<course.capacity?'Platz '+(booking+1):'Warteliste '+(booking-course.capacity+1)):Math.max(0,course.capacity-course.bookings.length)+' Plätze frei'}</small>${btn(booking>=0?'unbook':'book',booking>=0?'Abmelden':'Kurs buchen','sm accent')}</div>`:msg('Kurse in der Verwaltung anlegen.')}
 <div class="cols end">${btn('finance','Zahlung','','coin')}${btn('new','Vertrag','','add')}</div>`;
}
function doorPanel(){
 const d=s.door,c=s.config;
 const pair=(key,a,b,t,u)=>btn(d[key]?a:b,d[key]?t:u,d[key]?'':'warn');
 return `<div class="row spread"><h2>${esc(c.alias)}</h2>${tag(c.doorType,'neutral')}</div>
 <div>${kv('Türblatt',tag(d.held?'Offen':'Geschlossen',d.held?'warn':''))}
 ${kv('Haftmagnet Y2',!d.magnet?tag('Entfällt','neutral'):d.locked?tag('Haftet'):tag(d.powered?'Keine Haftung':'Abgefallen','warn'))}
 ${kv('Versorgung',tag(d.power?'Netz an':'Netz aus',d.power?'':'bad'))}
 ${kv('Fernmeldung',tag(!c.remote?'Deaktiviert':!d.online?'Offline':d.notified?'Gemeldet':d.held||!d.sensor?d.elapsed+' / '+c.alarmSeconds+' s':'Bereit',!d.online||d.notified?'warn':''))}</div>
 ${d.latched?msg('Notfreigabe gespeichert. Ursache beheben, Taster entriegeln und Rückstellung simulieren.','bad'):d.alarm?msg('Türzustand prüfen.','warn'):''}
 <div class="cols">${btn('exitDoor','EXIT testen','accent')}${btn(d.held?'close':'hold',d.held?'Tür schließen':'Tür aufhalten')}
 ${d.magnet?btn(d.emergency?'release':'emergency',d.emergency?'Entriegeln':'Nottaster','danger')+btn('reset','Rückstellen'):''}
 ${pair('power','power_off','power_on','Strom aus','Strom an')}${pair('wifi','wifi_off','wifi_on','WLAN aus','WLAN an')}</div>
 ${d.held||!d.sensor?btn('advance','Meldezeit +'+c.alarmSeconds+' s','sm'):''}
 ${btn('faults','Weitere Störungen','sm','config')}
 <small>EXIT simuliert nur den Ausgang. Der Nottaster bleibt unabhängig vom Lesersignal wirksam.</small>`;
}
function panel(){
 const p=current(),inside=occupant();
 $('tabs').classList.toggle('hasLife',!!s.life);
 if(tab==='training'&&!s.training)tab='entry';
 $('tabs').innerHTML=(s.training?btn('gym:list:guests','Training',tab==='training'?'on':'','training'):'')+Object.entries(panels).map(([k,t])=>btn(k,t,k===tab?'on':'',k)).join('')+
  (s.life?btn('life:shift','Schicht',tab==='shift'?'on':'','shift'):'');
 if(tab==='training'&&s.training){gym.render();return}
 if(tab==='shift'&&s.life){life.shift();return}
 $('panel').innerHTML=tab==='entry'?visitPanel(p,inside):tab==='desk'?studioPanel(p,inside):doorPanel();
}
function render(){
 navigation();stats();displayWorld();
 if(page==='game'){$('page').innerHTML='';feed();panel()}
 if(page==='simulation'){controller.render();life.mode()}
 if(page==='board')life.board();
 if(page==='season')gym.balance();
 if(page==='events')eventControls.render();
 if(page==='config')settings();
 if(page==='cases')cases();
 if(page==='custom')editor.render();
 if(page==='log')log();
}
function zoneSelect(k,incident){
 if(active||busy||!s||bridge.waiting())return;
 if(incident&&s.life)return life.command(['show',incident]);
 if(k==='desk'&&s.life?.unstaffed)return life.command(['shift']);
 $('game').classList.remove('expanded');zone=k;
 tab=['emergency','door','exit'].includes(k)?'door':['entry','reader'].includes(k)?'entry':'desk';
 displayWorld();world.focus(k);panel();
 if(k==='exit'&&(s.inside.length||s.life?.extras.length))occupants(true);
 if(k==='entry')choose();
 if(k==='emergency'&&s.door.magnet)popup('Notöffnung proben',msg('Die Freigabe bleibt bis zur manuellen Rückstellung gespeichert.','warn')+btn(s.door.emergency?'release':'emergency',s.door.emergency?'Taster entriegeln':'Nottaster betätigen','danger'));
 if(innerWidth<890&&!$('dialog').open)$('tabs').scrollIntoView({block:'nearest'});
}
function choose(){
 function list(q=''){
  $('people').innerHTML=s.people.filter(p=>(p.name+' '+p.tariff+' '+p.id).toLowerCase().includes(q.toLowerCase())).map(p=>`<button class="item" data-cmd="pick:${p.id}">${avatar(p)}<div class="who"><h2>${esc(p.name)}</h2><p>${esc(p.tariff)} · #${p.id}</p></div>${badge(p)}</button>`).join('')||'<p>Keine passenden Verträge.</p>'
 }
 popup('Gast auswählen',`<input type="search" id="search" placeholder="Name, Tarif oder Vertragsnummer" aria-label="Gast suchen"><div id="people"></div>${btn('new','Mitglied mit Vertrag anlegen','accent','add')}`);
 list();$('search').oninput=e=>list(e.target.value);
}
function occupants(exit=false){
 const extras=s.life?.extras||[],people=s.inside.map(i=>`<button class="item" data-cmd="${exit?'leave':'inside'}:${i.contract_id}">${avatar(i)}<div class="who"><h2>${esc(i.name)}</h2><p>${esc(zones[i.zone])} ${i.locker?'· Spind '+i.locker:''}</p></div>${exit?'Auschecken':'Wählen'}</button>`).join('');
 const alerts=extras.map(i=>btn('life:show:'+i.id,(i.detected?'Ohne Check-in':'Belegung prüfen')+' · '+zones[i.zone]+' →','warn','shift')).join('');
 popup('Im Studio · '+(s.life?.physical??s.inside.length),alerts+people||'<p>Niemand eingecheckt. Für eine Gruppe oben Stoßzeit wählen.</p>')
}
function finance(){
 const p=current();
 popup('Zahlung · '+p.name,profile(p)+(p.invoice_id?`${kv('Erstbeleg #'+p.invoice_id,badge(p))}
 ${p.review?msg(esc(p.review),'warn'):''}
 ${p.busy?`${msg('Ein Testvorgang ist noch offen. Ergebnis nachtragen.','warn')}<div class="cols">${btn('confirm','Bestätigen','accent')}${btn('fail','Gescheitert')}</div>`:
 (p.balance>0&&!p.review?input('amount','Betrag in Euro',(p.balance/100).toFixed(2),'number',`min="0.01" step="0.01" max="${p.balance/100}"`)+btn('pay','Testzahlung auslösen','primary'):p.review?btn('clear_payment','Nach Prüfung freigeben','accent'):'')+
 (p.refundable?btn('refund','Letzte Zahlung zurückbuchen','sm'):'')}
 ${msg('Antwort und Zahlart sind in den Einstellungen konfigurierbar. Weitere Belege und Mahnwesen findest du in der Verwaltung.')}`:msg('Dieser Vertrag hat keinen privaten Erstbeleg.'))+btn('manager','Verwaltung öffnen','sm','arrow'));
}
function faults(){
 const d=s.door;
 const config=[['sensor','B2 unterbrechen','B2 verbinden'],['psu','N1 aus','N1 an'],['relay','K1 stören','K1 reparieren'],['bond','Haftung lösen','Haftung herstellen']];
 popup('Störungen an der Tür',msg('Die Schalter ändern nur das lokale Modell. Der Meldekontakt B2 und der WLAN-Status beeinflussen die Freigabe nicht.')+
 config.filter(([k])=>k==='sensor'||d.magnet).map(([k,t,u])=>btn(k+(d[k]?'_off':'_on'),d[k]?t:u,d[k]?'':'warn')).join('')+
 (d.magnet?btn(d.fire?'clear_fire':'fire',d.fire?'Brandmeldung beenden':'Brandmeldung auslösen','danger'):''));
}
function settings(c=s.config){
 const field=(k,l,t='text',more='')=>input(k,l,c[k],t,more+' required').replace('id="clock"','id="configClock"');
 const num=(k,l,m,n)=>field(k,l,'number',`min="${m}" max="${n}"`);
 const sel=(k,l,o)=>select(k,l,o,c[k]).replace('id="scenario"','id="configScenario"');
 const box=(head,html)=>`<section class="frame stack"><h2>${head}</h2><div class="fields">${html}</div></section>`;
 $('page').innerHTML=`<div class="pageTop"><div><h1>Einstellungen · ${site}</h1><p>Die Konfiguration gilt nur für diesen Standort und Spielstand. Alle Gegenstellen bleiben lokal.</p></div>
 <div class="row">${btn('loadConfig','Importieren')}${btn('exportCfg','Exportieren','','save')}<input hidden type="file" id="file" accept=".json,application/json"></div></div>
 ${s.life?`<section class="frame stack"><div class="row spread"><h2>Betrieb · ${s.life.unstaffed?'Ohne Personal':'Besetzter Empfang'}</h2>
 ${btn('life:staffing:'+(s.life.unstaffed?'staff':'remote'),s.life.unstaffed?'Empfang besetzen':'Ohne Personal starten','accent','shift')}</div>
 <div>Zeitfenster ${s.life.window} s · ${s.facilityLinked?'Mit dem Manager verbunden. Standortprofil im Manager unter Einstellungen sichern.':'Lokale Schichtregeln.'} Änderungen der Betriebsart gelten sofort.</div></section>`:''}
 <form id="settings"><div class="settings">
 ${box('Studio & Zeit',num('capacity','Gästelimit',1,500)+num('lockerCount','Spinde',1,500)+field('clock','Manuelle Tarifprobe','time')+btn('simulation','Spielmodus →','link')+
 (s.events36?btn('events','Ereignisse konfigurieren','lg','events'):'')+
 (s.life?btn('life:settings','Schichtregeln · Studio ohne Personal','lg','shift'):'')+
 '<div class="lg">'+msg('Die manuelle Tarifprobe gilt nur für einzelne Besuche. Im Spielmodus bestimmt die Spieluhr das Vertragsdatum. QR-Codes laufen in Echtzeit ab. Auch ein Zeitsprung lässt die Doppelscansperre ablaufen.')+'</div>')}
 ${box('Leser & Eingang',field('alias','Türname','text','maxlength="36"')+sel('reader','Leser',{Eingang:'Eingang',Zweitleser:'Zweitleser'})+sel('protocol','Eingabe',{kapri:'Kapri · Test-JSON',qr:'QR direkt'})+sel('scenario','Testbedingung',scenarios)+
 '<div class="lg">'+msg('Eine besondere Testbedingung hat Vorrang vor den Einzeleinstellungen der Partner.')+'</div>')}
 ${box('Türtechnik & Meldung',sel('doorType','Modell',{Bestand:'Bestand ohne Y2','827HA':'effeff 827HA','828':'effeff 828'})+num('alarmSeconds','Offenalarm in s',1,600)+check('remote','Meldung simulieren',c.remote)+check('monitorBackup','IT-Puffer aktiv',c.monitorBackup)+
 '<div class="lg">'+msg('Das Modell trennt QR, EXIT, Notfreigabe und B2. Die beiden Magnetvarianten teilen sich dieselbe Schaltlogik.')+'</div>')}
 ${box('Firmenfitness & Zahlung',sel('epassi','Hansefit / Epassi',partners)+sel('wellpass','Wellpass',partners)+sel('method','Testzahlart',{card:'Kreditkarte',paypal:'PayPal'})+
 sel('payment','Zahlungsantwort',{paid:'Bestätigt',failed:'Fehlgeschlagen',unknown:'Unklar',pending:'Ausstehend'})+`<div class="lg">${check('autoCheckin','Partner automatisch verknüpfen und einchecken',c.autoCheckin)}</div>`)}
 ${box('Lokale Schnittstelle',num('pollMs','Aktualisierung in ms',1000,30000)+field('channel','Kanalname','text','pattern="[a-z0-9\\-]{3,30}"')+
 `<div class="lg stack">${check('bridge','Zusätzlichen JSON-Testkanal öffnen',c.bridge)}<code>POST ${location.origin}/labor/${esc(s.config.channel)}</code>
 ${msg('Der Kanal benötigt Startschlüssel und Leitungssitzung. Den Serverport wählst du beim Start mit --port. Beispiele im Handbuch unter Schnittstellen.')}</div>`)}
 ${box('Verwaltung',`<p class="lg">Mitglieder, Tarife, Vertragsversionen, Rechnungen, Mahnregeln, Kurse, Rollen, KI und MCP konfigurierst du im verknüpften Verwaltungsfenster.</p><div class="lg">${btn('manager','Verwaltung öffnen','accent','arrow')}</div>`)}
 </div><div class="frame row spread stick">${btn('defaults','Standardwerte')}<button class="accent" type="submit">${icon('check')} Speichern</button></div></form>`;
 $('settings').onsubmit=e=>{e.preventDefault();const d={};
 for(const [k,v] of Object.entries(defaults)){
  if(k==='interval'){d[k]=c[k];continue} // Alte Konfigurationsdateien bleiben lesbar.
  const el=e.target.elements.namedItem(k);d[k]=typeof v==='boolean'?el.checked:typeof v==='number'?Number(el.value):el.value
 }guard(()=>configure(d))};
 $('file').onchange=async e=>{
  try{const file=e.target.files[0];if(!file)return;if(file.size>16384)throw Error();
   const obj=JSON.parse(await file.text());
   if(obj.version!==1||!obj.config||Object.keys(obj.config).some(k=>!(k in defaults)||typeof obj.config[k]!==typeof defaults[k]))throw Error();
   settings({...defaults,...obj.config,bridge:false});notify('Vorlage geladen. Kanal deaktiviert. Zum Anwenden speichern.');
  }catch{notify('Keine passende Konfiguration.',true)}
 };
}
function cases(){
 const selected=catalog.filter(t=>!group||t.group===group);
 const results=Object.values(reports),total=results.length,passed=results.filter(t=>t.passed).length;
 $('page').innerHTML=`<div class="pageTop"><div><h1>Prüfstand</h1><p>Jeder Fall startet mit einer eigenen leeren Testumgebung und definierten Beispieldaten. Dein Spielstand bleibt unverändert.</p></div>
 <div class="row">${!active?btn('custom','Eigene Testfolge','','add'):''}${!active&&total?btn('report','Bericht','','save'):''}
 ${active?btn('stop','Nach diesem Fall stoppen','danger'):btn('run',group?'Gruppe testen':'Alle '+catalog.length+' testen','accent','play')}</div></div>
 <div class="groups">${['',...new Set(catalog.map(t=>t.group))].map(k=>btn('group:'+k,k||'Alle',k===group?'on':'')).join('')}</div>
 <section class="frame"><div class="section-title"><h2>${esc(group||'Gesamtkatalog')} · ${site}</h2>
 <div class="row">${tag(passed+' / '+catalog.length+' bestanden')}${total>passed?tag(total-passed+' Fehler','bad'):''}${tag(results.reduce((v,r)=>v+r.checks,0)+' Prüfschritte','neutral')}</div></div>
 ${selected.map(t=>{const r=reports[t.id],running=t.id===caseNow;return `<div class="case row spread"><div><h3>${esc(t.title)}</h3><p>${esc(t.expected)}</p></div>
 ${tag(t.group,'neutral')}${running?tag('Läuft …','warn'):r?tag(r.passed?'Bestanden':'Fehler',r.passed?'':'bad'):''}${!active?btn('test:'+t.id,'Start','sm','play'):''}
 ${r?`<details style="width:100%" ${!r.passed?'open':''}><summary>${r.checks} Vergleiche · ${r.duration_ms} ms</summary><div class="check"><b>Prüfpunkt</b><b>Soll</b><b>Ist</b></div>${r.steps.map(a=>`<div class="check"><span>${esc(a.label)}</span><span>${esc(a.expected)}</span><b style="color:var(${a.passed?'--green':'--red'})">${esc(a.actual)}</b></div>`).join('')}</details>`:''}</div>`}).join('')}</section>`;
}
async function runTests(id){
 if(active)return;active=true;stop=false;navigation();
 const list=catalog.filter(t=>id?t.id===id:!group||t.group===group);
 try{
  list.forEach(t=>delete reports[t.id]);
  for(const test of list){
   if(stop)break;caseNow=test.id;cases();
   reports[test.id]=await api('sim.case',{id:test.id});
   reports[test.id].timestamp=new Date().toISOString();
  }
  notify(stop?'Prüfung angehalten.':'Testlauf abgeschlossen.')
 }finally{caseNow='';active=false;navigation();cases()}
}
function log(){
 $('page').innerHTML=`<div class="pageTop"><div><h1>Ereignisprotokoll</h1><p>Die letzten 150 Spielzüge je Standort, mit Uhrzeit in Berlin. Öffne die Verwaltung für das vollständige Fachjournal.</p></div>
 <div class="row">${btn('sync','Aktualisieren','','refresh')}${btn('export','JSON speichern','accent','save')}</div></div>
 <div class="row" style="margin-bottom:16px"><input type="search" id="filter" style="max-width:345px" placeholder="Name, Grund, Vorgangsnummer" aria-label="Suche" value="${esc(logFilter)}">
 <select id="logType" style="max-width:240px" aria-label="Art">${options({'':'Alle Aktionen',granted:'Freigaben',denied:'Abgelehnt',pending:'Prüffälle beim Scan',warning:'Meldungen'},logType)}</select></div>
 <div id="rows" class="frame"></div><div class="pageTop"><h2>Letzte Änderungen in der Verwaltung</h2></div>
 <div class="frame">${s.recent.map(a=>`<div class="event"><time>${fmtTime(a.created)}</time><b>${esc(a.action)}</b><span class="mono">#${a.id}</span></div>`).join('')||'<div class="event">Keine Vorgänge.</div>'}</div>`;
 function draw(){
  const found=s.events.filter(e=>(!logType||(logType==='pending'?e.pending:e.decision===logType))&&[e.reason,e.event_id,e.name,e.source,e.seq].join(' ').toLowerCase().includes(logFilter.toLowerCase()));
  $('rows').innerHTML=found.map(e=>entry(e,true)).join('')||'<div class="event">Keine passenden Ereignisse.</div>';
 }
 $('filter').oninput=e=>{logFilter=e.target.value;draw()};$('logType').onchange=e=>{logType=e.target.value;draw()};draw();
}
async function configure(changes){
 s=await api('sim.config',{config:changes,revision:s.revision});closeDialog();render();notify('Im Spielstand gespeichert.');
}
async function refresh(force=false){
 const v=++stamp,loc=site,old=s,next=await api('sim.state');
 if(v!==stamp||loc!==site||(!force&&busy))return;
 s=next;showConnection(true);
 if(!selection||!s.people.some(p=>p.id===selection))selection=s.people[0].id;
 if(force){render();return}
 stats();displayWorld();
 if(page==='events')eventControls.refresh();
 if(page==='game'){
  const changed=old.seq!==s.seq||old.door.alarm!==s.door.alarm||JSON.stringify([old.people,old.courses])!==JSON.stringify([s.people,s.courses]);
  if(changed){
   feed();if(!document.querySelector('#panel select:focus'))panel();
   playRecent(old);
  }else if(tab==='door'&&old.door.elapsed!==s.door.elapsed)panel()
 }
}
async function guard(fn){
 if(busy)return;
 busy=true;stamp++;$('site').disabled=true;
 try{await fn();showConnection(true)}
 catch(e){notify(e.message||'Fehler beim Aufruf',true);if(e instanceof TypeError)showConnection(false)}
 finally{busy=false;$('site').disabled=active}
}
async function act(action,params={}){
 const response=await api('sim.action',{request_id:requestID(),action,params});
 s=response.state;const e=response.event;
 closeDialog();
 if(e.action==='new'){selection=e.contract_id;tab='entry'}
 if(e.action==='move'){zone=e.zone;world.focus(zone)}
 if(e.allowed&&s.training&&tab==='training'){gym.choose('guest',e.member_id)}
 if(e.action==='exit'&&e.member_id){tab='entry';zone='exit'}
 if(e.action==='scan'&&e.contract_id){selection=e.contract_id;tab='entry'}
 if(e.action==='locker')zone='lockers';
 if($('notice').hasAttribute('data-exercise'))$('notice').hidden=true;
 render();play(e);
 if(innerWidth<890&&['visit','replay','scan','expired','foreign','move','exit'].includes(e.action))$('world').scrollIntoView({block:'center'});
 if(e.decision==='denied'||e.pending)notify(e.reason,!!e.pending,true);
 if(e.replay)notify('Zweiter Scan · '+e.replay?.reason);
}
function received(next,follow){
 const before=s;s=next;
 if(page==="config"&&s.life?.unstaffed!==before.life?.unstaffed)settings();
 stats();displayWorld();
 if(page==='game'){feed();panel();playRecent(before,follow)}
}
function goto(p){
 page=p;closeDialog();render();window.scrollTo(0,0);
 if(['game','simulation','board','season','events','campaign'].includes(p))refresh().catch(()=>showConnection(false));
}
function help(){
 popup('Deine erste Schicht',`<h3>1 · Lass Mara herein</h3><p>Starte den Besuch. Am Eingang wird ein Test-QR geprüft. Die mintfarbenen Marker zählen eingecheckte Gäste. Wähle im Reiter Training „Stoßzeit“ für eine Gruppe oder klicke auf eine Person und starte ihren Plan.</p>
 <h3>2 · Übernimm das Studio</h3><p>Klicke auf einen Raum. Im Reiter Studio kannst du Personen umziehen lassen, trainieren, einen Kurs buchen und auschecken. Mit Tab, Pfeiltasten und Enter bedienst du die Karte auch per Tastatur.</p>
 <h3>3 · Teste die Grenzen</h3><p>Wähle Jan mit offener Rechnung. Teste die Ablehnung, zahle in der Verwaltung und versuche den Einlass erneut. Unter Tür kannst du den Strom abschalten und die Notfreigabe testen.</p>
 ${s.life?'<h3>4 · Übernimm die Schicht</h3><p>Mintfarbene Zähler zeigen Check-ins. Klicke auf ein Fragezeichen, um die Belegung zu prüfen. Ein Ausrufezeichen markiert einen erkannten Vorfall. Im Bewertungsboard kannst du Gästen antworten.</p><p>Unter Schicht → Regeln kannst du auf ein Studio ohne Personal umstellen. Teste dann im Ferndienst, wie zwei Personen mit nur einer Karte hineingehen. Prüfe die Meldung in der Verwaltung.</p>'+btn('life:shift','Zur Schicht','sm','shift'):''}
 ${msg('Im Spielmodus laufen Ankünfte und Finanzereignisse automatisch. Die Starttaste unter der Karte steuert die Spielzeit, die kleine Taste neben dem Zoom pausiert nur die Animation. QR-Fristen laufen weiter.')}${btn('goals','Alle Schichtziele','accent','trophy')}`);
}
function inspect(type,id){
 if(active||busy||bridge.waiting()||!s?.training)return;
 gym.choose(type,id);
}
function fullLabel(){
 const on=!!document.fullscreenElement||document.body.classList.contains('largeView');
 $('fullview').setAttribute('aria-label',on?'Vollbild beenden':'Vollbild');
 $('fullview').title=on?'Vollbild beenden · F':'Vollbild · F';
 $('fullview').innerHTML=icon(on?'fit':'expand');
}
function full(){
 if(document.fullscreenElement){document.exitFullscreen();return}
 if(document.body.classList.contains('largeView')){document.body.classList.remove('largeView');$('game').classList.remove('expanded');fullLabel();return}
 const enlarge=()=>{if(page==='game'){$('game').classList.add('expanded');$('game').scrollIntoView()}else window.scrollTo(0,0);fullLabel()};
 const fallback=()=>{document.body.classList.add('largeView');enlarge()};
 if(document.fullscreenEnabled&&document.documentElement.requestFullscreen)
  document.documentElement.requestFullscreen().then(enlarge).catch(fallback);
 else fallback();
}
document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement)$('game').classList.remove('expanded');fullLabel()});
function command(k){
 if((active&&k!=='stop')||busy||!s||bridge.waiting())return;
 const [cmd,arg]=k.split(':'),p=current(),inside=occupant(),cid={contract_id:p.id};
 if(k==='visit'&&tab==='training'){
  selection=s.people[0].id;
  return guard(()=>act('visit',{contract_id:selection}));
 }
 if(Object.prototype.hasOwnProperty.call(statuses,k)){goto(k);return}
 if(Object.prototype.hasOwnProperty.call(panels,k)){tab=k;zone=k==='desk'?'desk':k;displayWorld();panel();world.focus(zone);return}
 switch(cmd){
 case 'custom':goto('custom');return;
 case 'manager':{
  const path=['mahnwesen','faelle','betrieb','posteingang','geraete','kalender','kennzahlen','analyse'].includes(arg)?'~'+arg:
   /^fall-[1-9][0-9]{0,14}$/.test(arg)?'~faelle~'+arg.slice(5):'';
  window.open(bridge.target('/#'+secret)+'~'+site+path,'_blank','noopener');return;
 }
 case 'closeDialog':closeDialog();return;
 case 'guide':help();return;
 case 'mission':if(s.campaign)return campaign.command(k.split(':').slice(1));return;
 case 'ev':if(s.events36)return eventControls.command(k.split(':').slice(1));return;
 case 'gym':if(s.training)return gym.command(k.split(':').slice(1));return;
 case 'fullscreen':return full();
 case 'goals':popup('Schichtziele',Object.entries(missions).map(([id,t])=>kv(t,s.goals.includes(id)?tag('Erreicht'):tag('Offen','neutral'))).join('')+btn('guide','Kurzanleitung','link'));return;
 case 'expand':$('game').classList.toggle('expanded');$('game').scrollIntoView();return;
 case 'zoomIn':case 'zoomOut':case 'fit':world.zoom(k==='fit'?0:k==='zoomIn'?1:-1);return;
 case 'time':popup('Tarifzeit am Leser',input('testclock','Uhrzeit',s.config.clock,'time','required')+msg('Diese Prüfuhr gilt nur für manuelle Besuche. Automatische Gäste und das Vertragsdatum richten sich nach der Spieluhr. QR-Codes laufen in Echtzeit ab.')+btn('timeSave','Übernehmen','accent'));return;
 case 'timeSave':return guard(()=>configure({clock:$('testclock').value}));
 case 'motion':speed=speed?0:1;displayWorld();return;
 case 'pilot':return controller.command(arg);
 case 'life':if(s.life)return life.command(k.split(':').slice(1));return;
 case 'choose':choose();return;
 case 'pick':case 'inside':case 'leave':
  selection=Number(arg);closeDialog();
  if(cmd==='leave')return guard(()=>act('exit',{member_id:current().member_id}));
  tab=cmd==='inside'?'desk':tab;displayWorld();panel();return;
 case 'special':
  popup('Sonderfälle · '+p.name,btn('visit','Erneuter Besuch')+btn('replay','Doppelscan mit demselben QR')+btn('expired','Abgelaufener QR')+btn('foreign','Code am anderen Standort testen')+
   (isPartner(p)?btn('link','Testkonto verknüpfen')+btn('checkin','App-Check-in simulieren'):btn('finance','Erstbeleg prüfen'))+(p.pending?btn('resolve','Offenen Fall prüfen','accent'):'')+msg('Ein echter zweiter Scan verwendet dasselbe Testticket. Die Wiederholsperre der Verwaltung läuft zehn Sekunden.'));return;
 case 'new':
  popup('Neuer Vertrag',input('newName','Fiktiver Name','','text','maxlength="80" placeholder="Automatisch vergeben"')+select('kind','Tarif',tariffs,'monthly')+msg('Legt in der Verwaltung ein Übungsmitglied mit Testadresse und dem aktuellen Tarif an.')+btn('submitNew','Vertrag anlegen','accent'));return;
 case 'submitNew':return guard(()=>act('new',{name:$('newName').value.trim(),kind:$('kind').value}));
 case 'scan':popup('QR aus der Verwaltung',input('qr','Kurzlebiger Testcode','','password','maxlength="128" autocomplete="off"')+msg('Im Verwaltungsfenster unter Zutritt einen QR erstellen und hier innerhalb von 60 Sekunden einlesen.')+btn('submitScan','Code prüfen','accent','qr'));$('qr').focus();return;
 case 'submitScan':return guard(()=>act('scan',{qr:$('qr').value}));
 case 'resolve':popup('Vorgang #'+p.pending,msg('Prüfe den tatsächlich simulierten Besuch. „Kein Besuch“ schreibt ein reserviertes Kartenrecht wieder gut. Beim Offenalarm zuerst die Tür schließen.','warn')+btn('resolve:used','Besuch bestätigen','accent')+(p.pending_door==='open_alarm'?'':btn('resolve:failed','Kein Besuch')));return;
 case 'finance':finance();return;
 case 'pay':{const v=$('amount');if(!v.reportValidity()||!v.value)return;return guard(()=>act('pay',{...cid,amount:Math.round(Number(v.value)*100)}))}
 case 'occupants':occupants();return;
 case 'book':case 'unbook':return guard(()=>act(k,{...cid,course_id:+$('course').value}));
 case 'exit':case 'move':case 'locker':return guard(()=>act(cmd,{member_id:inside.member_id,zone:arg}));
 case 'exitDoor':return guard(()=>act('exit'));
 case 'advance':return guard(()=>act('advance',{seconds:s.config.alarmSeconds}));
 case 'faults':faults();return;
 case 'run':case 'test':runTests(arg).catch(err=>notify(err.message,true));return;
 case 'stop':stop=true;return;
 case 'report':download('Pruefstand-'+site+'.json',{site,version:1,total:catalog.length,results:Object.values(reports)});return;
 case 'export':download('Ereignisse-'+site+'.json',{site,stats:s.stats,goals:s.goals,events:s.events});return;
 case 'exportCfg':download('Konfiguration-'+site+'.json',{version:1,config:s.config});return;
 case 'loadConfig':$('file').click();return;
 case 'defaults':settings(defaults);notify('Standardwerte geladen. Zum Anwenden speichern.');return;
 case 'group':group=arg||'';cases();return;
 case 'sync':return guard(()=>refresh(true));
 default:return guard(()=>act(cmd,cid))
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button[data-cmd]');if(!b||!s)return;
 const k=b.dataset.cmd;
 if(k.startsWith('resolve:')){const p=current();return guard(()=>act('resolve',{contract_id:p.id,event_id:p.pending,resolution:k.split(':')[1]}))}
 command(k);
});
document.addEventListener('change',e=>{
 if(page==='events')eventControls.change(e);
 if(e.target.id==='scenario'&&page==='game')guard(()=>configure({scenario:e.target.value}));
 if(e.target.id==='course'){courseId=+e.target.value;panel()}
});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){$('game').classList.remove('expanded');document.body.classList.remove('largeView');fullLabel()}
 if(page==='game'&&!e.repeat&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!$('dialog').open&&!/^(INPUT|SELECT|TEXTAREA|BUTTON)$/.test(e.target.tagName)){
  if(e.key.toLowerCase()==='f'){e.preventDefault();command('fullscreen')}
  if(e.key===' '){e.preventDefault();command(s?.game.running?'pilot:pause':'pilot:start')}
 }
 if(e.key==='Enter'&&e.target.id==='qr')command('submitScan');
 if(e.key==='Enter'&&e.target.id==='newName')command('submitNew');
});
$('mirrorBtn').onclick=()=>{
 if(!busy&&s?.site===site)window.open('/static/sim/twin.html#'+secret+'~'+site,'_blank','noopener');
};
$('site').onchange=e=>{
 const n=e.target.value;
 // Während des Wechsels bleibt auch im Auswahlfeld der bestätigte Stand sichtbar.
 $('site').value=site;
 if(busy||active||n===site)return;
 return guard(async()=>{
  const expected=stamp;
  $('mirrorBtn').disabled=true;
  try{
   const next=await api('sim.state',{},n);
   if(expected!==stamp||next.site!==n||!next.people?.length)throw Error('Standortantwort prüfen.');
   sessionStorage.setItem('sim-site',n);site=n;s=next;
   selection=0;tab='entry';zone='';gym.reset();courseId=0;reports={};logFilter='';group='';
   $('banner').hidden=true;world.zoom(0);render();
  }catch(error){
   if(error instanceof TypeError)showConnection(false);
   throw Error('Standortwechsel fehlgeschlagen. Aktiv bleibt '+site+'. '+error.message);
  }finally{
   $('site').value=site;
   $('mirrorBtn').disabled=false;
  }
 });
};
async function polling(){
 if(bridge.waiting())return;
 try{if(!document.hidden&&!busy&&!active&&(['game','simulation','board','season','events','campaign'].includes(page)||s.game.running))await refresh()}
 catch(err){showConnection(false)}
 finally{setTimeout(polling,s?.game.running&&['game','simulation'].includes(page)?Math.min(s.config.pollMs,1200):s?s.config.pollMs:3000)}
}
async function start(){
 const sample=document.createElement('div');sample.style.cssText='display:flex;flex-direction:column;row-gap:1px;position:absolute';
 sample.append(document.createElement('div'),document.createElement('div'));document.body.appendChild(sample);
 if(sample.scrollHeight!==1)document.body.classList.add('legacy');
 sample.remove();
 if(!['Nord','Sued'].includes(site))site='Nord';
 if(initialSite)sessionStorage.setItem('sim-site',site);
 $('site').disabled=true;
 if(!await bridge.start())return;
 if(bridge.version()){
  $('peerVersion').textContent=' · Verbund mit Manager '+bridge.version();
  $('manager').title='Getrennter Manager '+bridge.version()+' · Im neuen Fenster öffnen';
 }
 $('simSetup').innerHTML=icon('simulation');
 $('manager').innerHTML='<i></i>Verwaltung '+icon('arrow');
 $('pin').innerHTML=icon('pin');$('fit').innerHTML=icon('fit');$('expand').innerHTML=icon('expand');
 $('feedtitle').innerHTML=icon('pulse')+' Live-Protokoll';
 fullLabel();
 world=window.createWorld($('world'),zoneSelect,inspect);
 gym=window.createTraining({read:()=>s,api,requestID,received,guard,world,openTab:command,navigate:goto,show(target){
  $('game').classList.remove('expanded');tab='training';zone=target||'';
  if(page!=='game')goto('game');else {displayWorld();panel()}
  $('panel').scrollTop=0;
  if(innerWidth<891&&$('tabs').getBoundingClientRect().top>innerHeight-180)$('tabs').scrollIntoView({block:'start'});
 }});
 const demo=await api('info');if(!demo.simulator)throw Error('Bitte den Simulator-Starter öffnen.');
 slot=demo.slot;
 token=(await api('login',{login:'admin'})).session;
 campaign=window.createCampaign({read:()=>s,api,requestID,received,guard});
 eventControls=window.createEventControls({read:()=>s,api,requestID,received,guard,goto});
 controller=window.createPlayControls({read:()=>s,api,guard,requestID,received});
 life=window.createLifeControls({read:()=>s,api,guard,requestID,received,goto,
  showShift(target){
   closeDialog();$('game').classList.remove('expanded');tab='shift';zone=target||'';
   if(page!=='game')goto('game');else {displayWorld();panel()}
   if(zone)world.focus(zone);
   if(innerWidth<=890){
    const top=$('world').getBoundingClientRect().top-7;
    const bottom=$('panel').getBoundingClientRect().bottom+10;
    window.scrollBy(0,Math.min($('tabs').getBoundingClientRect().top-7,Math.max(top,bottom-innerHeight)));
   }
  }});
 editor=window.createEditor(await api('sim.custom_catalog'),()=>s,api,guard);
 const setup=await api('sim.catalog');catalog=setup.cases;defaults=setup.defaults;
 await refresh(true);setTimeout(polling,s.config.pollMs);
 window.addEventListener('focus',()=>{if(!bridge.waiting()&&['game','simulation','board'].includes(page)&&!busy&&!active)refresh().catch(()=>showConnection(false))});
}
start().catch(e=>{showConnection(false);$('panel').textContent='Start fehlgeschlagen. '+e.message+' Bitte die Adresse aus dem Startfenster erneut öffnen.'});
})();
