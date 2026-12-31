/* Das Labor sendet nur Befehle und zeigt die vom Standort bestätigten Daten. */
'use strict';
window.createEventControls=({read,api,requestID,received,guard,goto})=>{
 const model=()=>read().events36;
 const presets=[
  ['game','Spielbetrieb','20 Besuche · soziale Effekte','game'],
  ['test','Einzeltest','Nur gezielte Auslöser','cases'],
  ['inbox','Post & Technik','3 Mails · Gerätemeldungen','log'],
  ['rush','Stresstest','60 Besuche · Störungen','pulse']
 ];
 const faults={offline:'Leser offline',card_error:'Kartenzahlung abgelehnt',no_contact:'Türkontakt fehlt',denied:'Partner lehnt ab',lost:'Antwort fehlt',late:'Partner verspätet'};
 const status={received:'Empfangen',ok:'In Ordnung',dirty:'Verschmutzt',broken:'Defekt',blocked:'Blockiert',unsupported:'Kein Empfänger',cancelled:'Entfernt',planned:'Geplant',opened:'Geöffnet'};
 const sections={scenes:'Studiowelt',tech:'Technik & Zahlung',letters:'Kundenpost'};
 const fire=(key,name,c='',i='')=>btn('ev:'+key,name,c,i);
 const cp=data=>JSON.parse(JSON.stringify(data));
 let draft,revision,site,dirty=false,active='',area='scenes',key='',delay=0;
 const selection=(m)=>[...m.letters.map(x=>['mail:'+x.kind,x.title]),...m.scenes.filter(x=>!x.onsite||!read().life.unstaffed).map(x=>['scene:'+x.kind,x.title])];
 function reset(){
  const m=model();
  if(site!==read().site){delay=0;key='';area='scenes'}
  draft=cp(m.settings);revision=m.revision;dirty=false;active='';site=read().site;
  const list=selection(m);
  if(!list.some(x=>x[0]===key)||!m.supported&&key.startsWith('mail:'))key=list.find(x=>m.supported||x[0].startsWith('scene:'))[0];
 }
 function use(name){
  const m=model(),quiet=name==='test'||name==='inbox',rush=name==='rush';
  if(name==='inbox'&&!m.supported)return notify('Für Post und Technik ist ein Manager mit Betriebsmodul erforderlich.',true);
  draft={...draft,mode:quiet?'test':'game',automatic:!quiet,social:!quiet,rate:quiet?0:rush?65:12,
   visits:quiet?0:rush?60:20,followRate:quiet?0:rush?18:4,incidentRate:quiet?0:rush?30:5,returnRate:quiet?0:rush?40:15,
   pilot:!quiet,discrepancy:!quiet,webhook:'normal',counter:m.supported&&name!=='test',telemetry:m.supported&&name==='inbox',reviews:!quiet,
   perDay:!m.supported||name==='test'?0:name==='inbox'?3:1,wear:!quiet,scenes:m.scenes.map(x=>x.kind),
   letters:m.letters.map(x=>x.kind),faults:Object.keys(faults)};
  active=name;dirty=true;area=name==='inbox'?'letters':rush?'tech':'scenes';draw();reveal()
 }
 const field=(k,title,min,max)=>`<label class="evNum">${esc(title)}<input type="number" min="${min}" max="${max}" required step="1" data-ev="${k}" value="${esc(draft[k])}"></label>`;
 const tick=(k,title,info='')=>`<label class="evTick"><input type="checkbox" data-ev="${k}" ${draft[k]?'checked':''}><span>${esc(title)}${info?'<small>'+esc(info)+'</small>':''}</span></label>`;
 const pick=(k,id,title,detail='',off=false)=>`<label class="evPick"><input type="checkbox" data-list="${k}" value="${esc(id)}" ${draft[k].includes(id)?'checked':''}><span>${esc(title)}${detail?'<small>'+esc(detail)+'</small>':''}</span>${off?'<i>inaktiv</i>':''}</label>`;
 function sceneMenu(){
  const scenes=model().scenes,groups=[...new Set(scenes.map(x=>x.group))];
  return `<div class="evOptions">${tick('automatic','Automatische Vorfälle','Stündlich und bei Ankunft') }${tick('social','Soziale Effekte','Gespräche und Empfehlungen') }${tick('reviews','Bewertungen','Neue Stimmen am Board') }${tick('wear','Geräteverschleiß','Bei aktiven Vorfällen und Quote über 0')}</div>
  <div class="evNumbers">${field('visits','Besuche / Tag',0,80)}${field('rate','Vorfallquote %',0,100)}${field('followRate','Mitgehen %',0,100)}${field('seed','Startwert',1,999999)}</div>
  <div class="row spread"><h3>Automatische Auswahl</h3><div class="row">${fire('all','Alle','sm') }${fire('none','Keine','sm')}</div></div>
  <p>Die Auswahl gilt für zufällige Vorfälle. Einzelne Proben rechts sind unabhängig davon. Die Mitgehquote wirkt im Ferndienst.</p>
  ${groups.map(g=>`<div><div class="eyebrow">${esc(g)}</div><div class="evPicks">${scenes.filter(x=>x.group===g).map(x=>pick('scenes',x.kind,x.title,'',!draft.automatic||(x.onsite&&read().life.unstaffed)||(x.social&&!draft.social))).join('')}</div></div>`).join('')}`
 }
 function deviceMenu(){
  return `<div class="evOptions">${tick('telemetry','Gerätezustand an Verwaltung','Sperren bleiben bis zur Freigabe wirksam.') }${tick('counter','Anonymer Personenzähler','Erfasst auch Gäste ohne Scan für die Auslastung.') }${tick('pilot','SEPA-Musterfall','Einzug, Rückgabe und Mahnentwurf') }${tick('discrepancy','Abweichungen im Monatsabgleich')}</div>
  <div class="evNumbers evShort">${field('incidentRate','Störungsquote %',0,100)}${field('returnRate','Rückgaben %',0,100)}
    <label>Zahlungsrückmeldung<select data-ev="webhook">${Object.entries({normal:'Normal',late:'Verzögert',lost:'Fehlend',duplicate:'Doppelt'}).map(([v,n])=>`<option value="${v}" ${draft.webhook===v?'selected':''}>${n}</option>`).join('')}</select></label></div>
  <div><h3>Störungen beim Einlass</h3><div class="evPicks">${Object.entries(faults).map(([k,v])=>pick('faults',k,v)).join('')}</div></div>
  <p>Nur kompatible Störungen werden ausgelost. Eine feste Vorgabe in den Schnittstelleneinstellungen hat Vorrang. Bereits erteilte Aufträge, Rückgaben und offene Fälle laufen weiter.</p>
  <div class="evExplain">${icon('config')}<div><b>Vom Defekt zur Freigabe</b><p>Geräteübertragung einschalten und speichern. Auf der Karte ein Gerät auswählen, Defekt auslösen und reparieren. Im Manager das Gerät prüfen und freigeben. Der Status kommt zur Spielwelt zurück.</p></div></div>
  <div class="row">${btn('gym:list:stations','Geräte testen','accent','training')}${btn('manager:geraete','Geräteverwaltung','', 'arrow')}</div>`
 }
 function mailMenu(){
  return `<div class="evNumbers evShort">${field('perDay','Post pro Tag',0,3)}<div class="evTimes"><b>Ortszeit</b><p>10, 14 und 18 Uhr · der Reihe nach</p></div></div>
   <div><h3>Welche Anliegen sollen eintreffen?</h3><div class="evPicks">${model().letters.map(x=>pick('letters',x.kind,x.title,x.kind==='trial'?'Unbekannter Kontakt':'Adresse aus dem Testbestand')).join('')}</div></div>
   <div class="evExplain">${icon('log')}<div><b>Nur im lokalen Posteingang</b><p>Die Verwaltung schlägt eine Zuordnung vor. Öffne dort die Nachricht, prüfe das Anliegen und erzeugte Aufgaben. Kein externer Versand und keine automatische Vertragsänderung.</p></div></div>
   <div class="row">${btn('manager:posteingang','Zum Posteingang','accent','arrow')}${btn('manager:kalender','Kalender','','dial')}</div>`
 }
 function side(){
  const m=model(), old=m.settings, entries=selection(m);
  function title(entry){
   const k=entry.kind,type=entry.source||entry.type;
   if(type==='signal')return read().training.stations.find(v=>v.id===k)?.name||k;
   if(type==='scene')return m.scenes.find(v=>v.kind===k)?.title||k;
   return m.letters.find(v=>v.kind===k)?.title||m.scenes.find(v=>v.kind===k)?.title||k
  }
  return `<section class="frame evRail"><div class="row spread"><h2>Einzelereignis</h2>${tag(old.mode==='test'?'Test':'Spiel')}</div>
   <small>Aktiv · ${esc(read().site)} · Tag ${read().game.day} · ${esc(read().game.at.slice(11,16))} Uhr</small>
   <label>Ereignis wählen<select id="evTrigger">${['mail','scene'].map(group=>`<optgroup label="${group==='mail'?'Kundenmail':'Studiovorfall'}" ${group==='mail'&&!m.supported?'disabled':''}>${entries.filter(x=>x[0].startsWith(group+':')).map(([id,t])=>`<option value="${esc(id)}" ${key===id?'selected':''}>${esc(t)}</option>`).join('')}</optgroup>`).join('')}</select></label>
   <label>In wie vielen Spielminuten?<input id="evDelay" type="number" min="0" max="10080" step="1" value="${delay}" required></label>
   <div class="evDelay">${[0,5,30,60,1440].map(x=>fire('delay:'+x,x===0?'Jetzt':x===1440?'+ 1 Tag':'+'+x,x===delay?'on sm':'sm')).join('')}</div>
   ${fire('launch',delay?'Termin einplanen':'Jetzt auslösen','primary stretch','play')}
   <small>Verwendet den gespeicherten Stand. Vorfälle können Aufgaben in der Verwaltung anlegen.</small>
   <hr><div class="row spread"><h3>Vorgemerkt</h3>${tag(m.queue.length+' / 32','neutral')}</div>
   ${m.queue.map(x=>`<div class="evOrder"><div><b>${esc(title(x))}</b><small>${esc(x.at.slice(0,16).replace('T',' · '))}</small></div>${fire('cancel:'+x.seq,'Entfernen','sm')}</div>`).join('')||'<p>Keine Einzeltermine.</p>'}
   </section>
   <section class="frame evRail"><div class="row spread"><h2>Verwaltung</h2>${tag(m.supported?'Verbunden':'Basisprofil',m.supported?'':'warn')}</div>
    ${m.supported?`<div class="evShortcuts">${[['posteingang','Posteingang'],['geraete','Geräte'],['kalender','Kalender'],['kennzahlen','Kennzahlen']].map(([k,n])=>btn('manager:'+k,n,'sm','arrow')).join('')}</div>`:msg('Für Kundenpost und Gerätemeldungen wird ein Manager mit Betriebsmodul benötigt.')}
    <div class="row spread"><h3>Letzte Ereignisse</h3>${fire('refresh','Aktualisieren','link','refresh')}</div>
    <div class="evJournal">${m.receipts.map(x=>`<div class="evOrder"><div><b>${esc(title(x))}</b><small>${esc(x.at.slice(5).replace('T',' · '))}${x.id?' · #'+x.id:''}</small></div>${tag(status[x.status]||x.status,['broken','dirty','blocked','unsupported'].includes(x.status)?'warn':'neutral')}</div>`).join('')||'<p>Hier erscheinen Meldungen und Zustellbestätigungen.</p>'}</div>
   </section>`
 }
 function mark(){
   dirty=true;active='';const b=$('evChanged');
   if(b)b.textContent='Ungespeichert';
   document.querySelectorAll('.evPreset').forEach(e=>e.classList.remove('selected'))
 }
 function draw(){
  const m=model();
  $('page').innerHTML=`<div class="evRoot">
  <div class="pageTop"><div><div class="eyebrow">${esc(read().site)} · Ereignissteuerung</div><h1>Was passiert im Studio?</h1></div>
  <div class="row">${fire('load','Importieren','sm') }${fire('export','Exportieren','sm','save') }${btn('game','Zur Karte','accent','game')}</div></div>
  <input hidden type="file" id="evFile" accept=".json,application/json">
  <div class="evModes">${presets.map(([k,t,d,i])=>`<button class="evPreset ${k===active?'selected':''}" data-cmd="ev:preset:${k}"><i>${icon(i)}</i><span><b>${t}</b><small>${d}</small></span></button>`).join('')}</div>
  <div class="evLayout"><div class="frame evMain">
    <div class="evTabs">${Object.entries(sections).map(([k,v])=>fire('area:'+k,v,k===area?'on':'')).join('')}</div>
    <div class="evPane">
    <div class="evApply"><div><b>${draft.mode==='game'?'Spielprofil':'Testprofil'}</b><small id="evChanged">${dirty?'Ungespeichert':'Aktive Einstellungen'}</small></div>
    <div class="row">${fire('reset','Verwerfen','sm') }${read().game.running?fire('pause','Uhr anhalten','accent sm','pause'):fire('apply','Übernehmen','accent sm','check')}</div></div>
    ${area==='scenes'?sceneMenu():area==='tech'?deviceMenu():mailMenu()}
    <div class="row spread"><small>Nur für diesen Standort und Spielstand</small>${fire('apply','Einstellungen übernehmen','accent sm','check')}</div>
    </div></div><div id="evSide">${side()}</div></div></div>`;
  $('evFile').onchange=importProfile;
 }
 function reveal(){if(innerWidth<1050)document.querySelector('.evMain')?.scrollIntoView({block:'start'})}
 function change(e){
  const t=e.target;
  if(t.id==='evTrigger'){key=t.value;return}
  if(t.id==='evDelay'){delay=Number(t.value);const b=document.querySelector('[data-cmd="ev:launch"]');b.innerHTML=icon('play')+(delay?'Termin einplanen':'Jetzt auslösen');return}
  if(t.dataset.ev){draft[t.dataset.ev]=t.type==='checkbox'?t.checked:t.type==='number'?t.valueAsNumber:t.value;mark();if(['automatic','social'].includes(t.dataset.ev))draw()}
  if(t.dataset.list){const k=t.dataset.list;draft[k]=draft[k].filter(id=>id!==t.value);if(t.checked)draft[k].push(t.value);mark()}
 }
 function valid(){
  for(const [k,min,max] of [['seed',1,999999],['rate',0,100],['followRate',0,100],['perDay',0,3],['visits',0,80],['returnRate',0,100],['incidentRate',0,100]]){
   if(!Number.isInteger(draft[k])||draft[k]<min||draft[k]>max){notify('Eingaben prüfen · '+k+' von '+min+' bis '+max,true);return false}
  }
  if(!model().supported&&(draft.perDay||draft.telemetry||draft.counter)){notify('Für Post, Geräte und Zähler ist ein Manager mit Betriebsmodul erforderlich.',true);return false}
  if(draft.perDay&&!draft.letters.length){notify('Mindestens ein Mailthema auswählen.',true);return false}
  return true
 }
 async function importProfile(){
  const input=$('evFile'),f=input.files[0];if(!f)return;
  try{
   if(f.size>24000)throw Error();
   const x=JSON.parse(await f.text()),m=model(),p=x.settings;
   if(input!==$('evFile')||site!==read().site)return;
   if(x.format!=='studio.events/1'||!p||Object.keys(m.settings).sort().join()!==Object.keys(p).sort().join())throw Error();
   for(const [k,v] of Object.entries(m.settings)){
    if(Array.isArray(v)){
     const allowed=k==='scenes'?m.scenes.map(x=>x.kind):k==='letters'?m.letters.map(x=>x.kind):Object.keys(faults);
     if(!Array.isArray(p[k])||!p[k].every(t=>allowed.includes(t))||new Set(p[k]).size!==p[k].length)throw Error()
    }else if(typeof p[k]!==typeof v)throw Error()
   }
   if(!['game','test'].includes(p.mode)||!['normal','late','lost','duplicate'].includes(p.webhook))throw Error();
   draft=p;active='';area='scenes';dirty=true;draw();reveal();valid()
  }catch{notify('Ereignisprofil konnte nicht gelesen werden.',true)}
 }
 function send(body,confirmation,op='sim.life'){
  guard(async()=>{
   closeDialog();
   const result=await api(op,{request_id:requestID(),...body});received(result);
   if(body.cmd==='event_settings')reset();
   draw();notify(confirmation);
  })
 }
 function command([op,id]){
  if(op==='preset')return use(id);
  if(op==='area'){area=id;return draw()}
  if(op==='reset'){reset();return draw()}
  if(op==='all'||op==='none'){draft.scenes=op==='all'?model().scenes.map(x=>x.kind):[];dirty=true;active='';return draw()}
  if(op==='delay'){delay=Number(id);$('evSide').innerHTML=side();return}
  if(op==='pause')return send({cmd:'pause'},'Spieluhr angehalten.','sim.play');
  if(op==='refresh')return guard(async()=>{received(await api('sim.state'));draw()});
  if(op==='apply'){
   if(!valid())return;
   if(read().game.running)return popup('Uhr läuft',msg('Vor dem Wechsel die Uhr anhalten.')+fire('pause','Uhr anhalten','accent'));
   const n=model().arrivals;
   return popup('Profil übernehmen',`<p>${esc(site)} · ${draft.visits} geplante Besuche pro Tag · ${draft.perDay} Kundenmails am Tag · ${draft.telemetry?'Geräte verbunden':'Geräte getrennt'} · Zähler ${draft.counter?'aktiv':'aus'}</p>
   ${draft.telemetry&&!model().settings.telemetry?msg('Beim ersten Verbinden müssen vorhandene Gerätekennungen und Gerätenamen zur Studiokarte passen.'):''}
   <p>Die neuen Regeln gelten ab dem Speichern. Die Besuchsplanung für einen bereits begonnenen Tag wird erst zum nächsten Tageswechsel neu erzeugt.</p>
   ${n?`<label class="evTick"><input id="evClear" type="checkbox" ${draft.mode==='test'&&!draft.visits?'checked':''}>${n} noch ausstehende Ankünfte für heute entfernen</label>`:''}
   ${!draft.telemetry&&model().settings.telemetry?msg('Die Karte folgt den lokalen Gerätewerten. Sperren in der Verwaltung bleiben erhalten.','warn'):''}
   <small>Bestehende Buchungen, Fälle und einzeln vorgemerkte Ereignisse bleiben erhalten.</small>${fire('save','Jetzt übernehmen','accent stretch','check')}`)
  }
  if(op==='save')return send({cmd:'event_settings',revision,settings:draft,cancelArrivals:!!$('evClear')?.checked},'Ereignisprofil übernommen.');
  if(op==='launch'){
   if(!$('evDelay').reportValidity())return;
   const [type,kind]=key.split(':');return send({cmd:'event_fire',type,kind,delay},delay?'Ereignis eingeplant.':type==='mail'?'Testmail im Posteingang.':'Vorfall eröffnet.')
  }
  if(op==='cancel')return send({cmd:'event_cancel',seq:+id},'Termin entfernt.');
  if(op==='export'&&valid())return download('Ereignisse-'+site+'.json',{format:'studio.events/1',settings:draft});
  if(op==='load')$('evFile').click()
 }
 function refresh(){
  if(!$('evSide')||site!==read().site)return;
  if($('evChanged')&&dirty&&revision!==model().revision)$('evChanged').textContent='Regeln extern geändert · Verwerfen zum Neuladen';
  if(!dirty&&revision!==model().revision){reset();draw();return}
  if(!document.activeElement?.closest('#evSide')){
   const scroll=document.querySelector('.evJournal')?.scrollTop||0;
   $('evSide').innerHTML=side();
   document.querySelector('.evJournal').scrollTop=scroll
  }
 }
 return {command,change,refresh,render(){reset();draw()}};
};
