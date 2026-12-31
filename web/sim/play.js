/* Bedienung für die serverseitige Spieluhr. Nur explizite Befehle ändern den
   Spielstand. Ein Browserfenster ist kein zweiter Taktgeber. */
'use strict';
window.createPlayControls=({read,api,guard,requestID,received})=>{
 const webhooks={normal:'Normal',duplicate:'Doppelt',late:'Verspätet',lost:'Verloren'};
 const kinds={monthly:'Selbstzahler · Abo',flex:'Selbstzahler · Flex',u18:'Young · 16–17',day:'Tageskarte',
  week:'Wochenkarte',ten:'10er-Karte',epassi:'Hansefit / Epassi',wellpass:'EGYM Wellpass'};
 const traces={
  'training.wave':'Stoßzeit','training.end':'Training beendet','training.chat':'Begegnung','training.action':'Eingriff','training.decision':'Entscheidungsfolge','training.fault':'Geräteausfall',
  'season.finish':'Trainingsbilanz','season.goal':'Spielziel erreicht','season.day':'Tagesbilanz','season.cost':'Spielaufwand',
  arrival:'Ankunft',new:'Neuer Vertrag',move:'Raumwechsel',exit:'Ausgang',clock:'Spieluhr',error:'Fehler',
  'life.spawn':'Vorfall', 'life.detect':'Entdeckt', 'life.inspect':'Belegung geprüft', 'life.escalate':'Eskalation',
  'passage.scan':'Einlassprobe', 'passage.signal':'Fernmeldung',
  'life.resolve':'Entscheidung', 'life.missed':'Frist verpasst', 'life.review':'Bewertung', 'life.reply':'Antwort',
  'life.settings':'Schichtregeln', 'life.friends':'Soziale Kontakte', 'life.lead':'Empfehlung',
  'life.limit':'Obergrenze', 'life.reunion':'Trainingstreffen', 'shift.task':'Aufgabe erstellt',
  'shift.done':'Aufgabe bearbeitet','shift.lead':'Empfehlung übertragen',
  'webhook.replay':'Webhook-Abgleich', 'mail.reaction':'Reaktion auf Testpost',
  provider:'Backend-Antwort',month:'Monatsbericht',incident:'Teststörung',purchase:'Erstzahlung',
  manual:'Manueller Spielzug',manager:'Verwaltung',locker:'Spind','billing.pilot':'Mustervertrag','billing.mandate':'Testmandat',
  'billing.notice':'SEPA-Vorinformation','billing.debit':'Lastschrift','billing.scheduled':'Rückgabe vorgemerkt',
  'billing.return':'Rücklastschrift','billing.draft':'Mahnentwurf','billing.skipped':'Finanzlauf prüfen',
  'billing.run':'Tagesabrechnung','billing.settled':'Forderung ausgeglichen'
 };
 const fields={station:'Station',motivation:'Motivation',duration:'Aufenthalt',wait:'Warteminuten',sessions:'Einheiten',netCent:'Spielbilanz (Cent)',costCent:'Aufwand (Cent)',valueCent:'Modellwert (Cent)',member_id:'Mitglied',contract_id:'Vertrag',attempt_id:'Zahlversuch',invoice_id:'Beleg',
  incident_id:'Fall',source:'Quelle',count:'Personen',direction:'Richtung',confidence:'Sicherheit in %',
  unstaffed:'Ohne Personal',detection:'Erkennung',signal:'Signal',window:'Suchfenster in s',followRate:'Mitgehen in %',
  physical:'Vor Ort',booked:'Gebucht',unregistered:'Ohne Check-in',checked:'Geprüft',pending:'Offen',
  mood:'Stimmung',reputation:'Ruf',xp:'XP',load:'Teamlast',stars:'Sterne',elapsed:'Spielminute',
  detected:'Erkannt',referrals:'Empfehlungen',rate:'Häufigkeit',automatic:'Automatisch',social:'Soziale Effekte',
  event_id:'Vorgang',message_id:'Nachricht',stage:'Stufe',debits:'Einzüge',notices:'Vorinformationen',issued:'Erstellt',
  drafts:'Entwürfe',return_day:'Rückgabetag',ref:'Referenz',zone:'Bereich',op:'Aktion',code:'Code',cmd:'Befehl',
  delay:'Verzögerung in Tagen',scenario:'Störung',lead:'Vorlauf in Tagen',new:'Neu',duplicates:'Wiederholungen',action:'Aktion',method:'Zahlart',period:'Zeitraum',differences:'Differenzen',seed:'Startwert',
  incidentRate:'Störungen in %',returnRate:'Rückgaben in %',allowed:'Einlass',speed:'Min/s',minutes:'Minuten',visits:'Besuche',day:'Tag',status:'Status',amount:'Betrag'};
 const words={...scenarios,granted:'Freigabe',pending:'Ausstehend',denied:'Abgelehnt',paid:'Bezahlt',returned:'Zurückgebucht',
  sensor:'Zählsensor',video:'Videoauswertung',witness:'Gästehinweis',inspect:'Belegungsprüfung',entry:'Eingang',
  uncertain:'Unsicher',missed:'Nicht erfasst',reported:'Gemeldet',complaint:'Beschwerde',
  'incidents.ask':'Auskunft anfragen','incidents.reply':'Antwort geben','incidents.bill':'Tageskarte berechnen',
  'incidents.close':'Fall einstellen',asked:'Angefragt',named:'Gast benannt',refused:'Keine Auskunft',
  billed:'Berechnet',closed:'Abgeschlossen',manual:'Manuell',load:'Teamlast',resolve:'Entscheidung',
  ok:'OK',card:'Kreditkarte',paypal:'PayPal',sepa:'SEPA',wellpass:'EGYM Wellpass',epassi:'Hansefit / Epassi',
  pause:'Pause',settings:'Einstellungen',advance:'Zeitsprung',start:'Start',finish:'Abschluss',
  blocked:'Blockiert',review:'Prüfen',replay:'Abgleich',done:'Erledigt',ignore:'Keine Reaktion',
  pay:'Zahlung',partial:'Teilzahlung',dispute:'Widerspruch',personal:'Persönlich',short:'Kurz',
  return:'Rückgabe',refund:'Erstattung',refunded:'Erstattet',link:'Verknüpfung',checkin:'Check-in',
  statement:'Monatsbericht',admission:'Einlassprüfung',return_plan:'Rückgabeplanung',scheduled:'Vorgemerkt',
  card_error:'Kartenzahlung fehlgeschlagen',cleared:'Keine Rückgabe',missing:'Fehlend',difference:'Differenz',
  unknown:'Unklar',failed:'Fehlgeschlagen',draft:'Mahnentwurf',settled:'Ausgeglichen',...zones};
 const phases={paid:'Lastschrift gebucht',returned:'Rücklastschrift gebucht',draft:'Mahnentwurf erstellt',settled:'Ausgeglichen'};
 const speeds=[1,5,15,60],jumps={60:'1 Stunde',1440:'1 Tag',10080:'7 Tage'};
 const traceAreas={all:'Alle Bereiche',studio:'Studio',shift:'Schicht',finance:'Finanzen',backend:'Backend',controls:'Steuerung',error:'Probleme'};
 const dt=t=>(t||'').slice(0,10).split('-').reverse().join('.');
 const hm=t=>(t||'').slice(11,16);
 const n=v=>Number(v||0).toLocaleString('de-DE');
 const button=(cmd,label,c='',i='')=>btn('pilot:'+cmd,label,c,i);
 const game=()=>read().game;
 let frozen=null,site='',search='',area='all',offset=0,lastRows='',sent=false;
 const pageSize=20;
 const rendered=new WeakMap();
 const hot=(id,html)=>{const el=$(id);if(el&&rendered.get(el)!==html){el.innerHTML=html;rendered.set(el,html)}};
 function controls(prefix){
  return `<div class="sim-remote">
   <button class="sim-now" data-cmd="${prefix==='mode'?'game':'simulation'}" title="${prefix==='mode'?'Zur Karte':'Spielmodus öffnen'}"><span>${icon('dial')}</span><b id="${prefix}Time"></b><small id="${prefix}Day"></small></button>
   <div class="sim-tempo" role="group" aria-label="Spielminuten pro Sekunde">
    ${speeds.map(k=>`<button data-cmd="pilot:speed${k}" title="${k} Spielminuten pro Sekunde" aria-label="${k} Spielminuten pro Sekunde">${k}</button>`).join('')}
    <small title="Spielminuten pro Sekunde">min/s</small>
   </div>
   <button id="${prefix}Run" class="sim-run"></button>
  </div>`;
 }
 function syncBar(prefix,g){
  const go=$(prefix+'Run');if(!go)return;
  $(prefix+'Time').textContent=hm(g.at);
  $(prefix+'Day').textContent=(g.enabled?'Tag '+g.day:'Start')+' · '+dt(g.at).slice(0,6);
  go.dataset.cmd=g.running?'pilot:pause':'pilot:start';
  go.classList.toggle('running',g.running);
  hot(prefix+'Run',icon(g.running?'pause':'play')+'<span>'+(g.running?'Pause':g.enabled?'Weiter':'Start')+'</span>');
  go.setAttribute('aria-label',g.running?'Spiel pausieren':g.enabled?'Spiel fortsetzen':'Spiel starten');
  go.parentElement.querySelectorAll('.sim-tempo button').forEach((el,i)=>{
   const on=g.speed===speeds[i];el.classList.toggle('on',on);el.setAttribute('aria-pressed',String(on));
  });
 }
 function update(){
  const s=read(),g=s.game;if(!g)return;
  if(site!==s.site){site=s.site;frozen=null;offset=0;area='all';search='';lastRows=''}
  if(!$('mapRun'))$('mapControls').innerHTML=controls('map');
  syncBar('map',g);
  const others=g.others||[];
  $('otherSite').hidden=!others.length;
  $('otherSite').textContent=others.length?'Spielzeit läuft in '+others.join(', ')+'. Zum Pausieren den Standort wechseln.':'';
  $('runHint').hidden=!g.running&&!g.error;
  $('runHint').textContent=g.error?'Spielmodus prüfen · '+g.error:'Spielmodus läuft · '+site+' · '+dt(g.at)+' '+hm(g.at)+' Uhr · Zur Steuerung →';
  if(!$('modeRun'))return;
  syncBar('mode',g);
  hot('modeStatus',tag(g.error?'Angehalten':g.running?'Läuft':g.enabled?'Pausiert':'Bereit',g.error?'bad':g.running?'':'neutral'));
  $('modeClock').textContent=new Date(g.at.slice(0,10)+'T12:00Z').toLocaleDateString('de-DE',{weekday:'long',day:'2-digit',month:'2-digit',year:'numeric',timeZone:'UTC'});
  const secs=1440/g.speed;
  $('modeDuration').textContent='Bei diesem Tempo dauert ein Spieltag '+(secs>=60?Math.floor(secs/60)+' min':'')+(secs%60?(secs>=60?' ':'')+Math.round(secs%60)+' s':'')+'. Ein Zeitsprung pausiert die Schicht.';
  $('modeProblem').hidden=!g.error;$('modeProblem').textContent=g.error||'';
  hot('modeCounts',[['Ankünfte',g.counts.visits],['Neuabschlüsse',g.counts.new],['Eingetreten',g.counts.granted],
   ['Ohne Eintritt',g.counts.denied],['Rückgaben',g.counts.returns],['Mahnentwürfe',g.counts.reminders]].map(([label,count])=>
    `<div><b>${n(count)}</b><small>${label}</small></div>`).join(''));
  hot('modeStats',n(g.visits)+' Ankünfte/Tag &nbsp; · &nbsp; '+n(g.returnRate)+' % Rückgaben &nbsp; · &nbsp; Startwert '+esc(g.seed));
  hot('modeMix',mix(g));
  hot('modeCase',pilot(g));
  hot('modeBackend',backend(g,s.config));
  rows();
 }
 function mix(g){
  const sum=Object.values(g.mix).reduce((a,b)=>a+b,0)||1;
  const counts=g.counts.kinds||{};
  return '<div class="sim-mix-line labels"><span>Tarif</span><span>Gewichtung</span><span>Ankünfte</span></div>'+
   Object.entries(kinds).map(([k,label])=>{
    const pc=100*(g.mix[k]||0)/sum;
    return `<div class="sim-mix-line"><span>${label}</span><div><i><u style="width:${pc}%"></u></i><small>${pc.toLocaleString('de-DE',{maximumFractionDigits:1})} %</small></div><b>${n(counts[k])}</b></div>`;
   }).join('');
 }
 function pilot(g){
  const stage=phases[g.pilotStatus],created=g.pilotInvoice;
  if(!created&&!g.pilot)return msg('Der Musterfall ist aus. Unter „Spielregeln“ kannst du ihn für den nächsten Tageslauf aktivieren.');
  const detail=created?'Vertrag #'+g.pilotContract+' · Beleg #'+g.pilotInvoice:'Noch kein Musterbeleg';
  const after=g.pilotStatus==='settled'?'Die Forderung wurde ausgeglichen.':g.pilotStatus==='draft'?
   'Prüfe den Entwurf unter Finanzen → Mahnwesen. Du entscheidest über die Freigabe ins Testpostfach.':
   g.pilotStatus==='returned'?'Die Forderung ist offen. Prüfe Fristen und freigegebene Schreiben unter Finanzen → Mahnwesen.':
   'Beim ersten Tageslauf wird ein Beitrag eingezogen. Am Folgetag geht die Lastschrift zurück. Die Mahnregeln der Verwaltung bestimmen den Entwurf.';
  const marked=g.pilotStatus==='settled'?[true,true,true]:
   [!!stage,['returned','draft'].includes(g.pilotStatus),g.pilotStatus==='draft'];
  return `<div class="row spread">${tag(stage||'Vorgemerkt',g.pilotStatus==='returned'?'warn':stage?'':'neutral')}<small>${esc(detail)}</small></div>
   <div class="sim-steps">${['Einzug','Rückgabe',g.pilotStatus==='settled'?'Ausgleich':'Mahnentwurf'].map((l,i)=>
    `<span class="${marked[i]?'done':''}"><b>${marked[i]?icon('check'):i+1}</b>${l}</span>`).join('')}</div>
   <p>${after}</p><div class="row spread">${button('case','Im Protokoll','link','log')}${btn('manager:mahnwesen','Mahnwesen öffnen','sm','arrow')}</div>`;
 }
 function backend(g,c){
  const recent=g.trace.find(t=>t.kind==='provider');
  return `<div class="row spread">${tag(g.backend?'Lokaler Prozess aktiv':'Prozess inaktiv',g.backend?'':'warn')}${button('backend','Anfragen ansehen','link')}</div>
   <div>${kv('Hansefit / Epassi',esc(partners[c.epassi]))}${kv('EGYM Wellpass',esc(partners[c.wellpass]))}
    ${kv(c.method==='card'?'Kreditkarte':'PayPal',esc(c.payment==='pending'?'Ausstehend':words[c.payment]||c.payment))}</div>
   ${c.scenario!=='normal'?msg('Vorrangige Testbedingung · '+esc(scenarios[c.scenario]),'warn'):''}
   <small>${recent?'Letzte Antwort · '+esc(hm(recent.at)+' Uhr · '+describe(recent)):'Die Partner- und Zahlungsantworten werden lokal simuliert.'}</small>
   <p>Am Monatsersten entstehen simulierte Partnerberichte${g.discrepancy?' mit je einer Differenz pro besuchtem Netz':''}.</p>
   ${read().life&&g.webhook?`<hr><div class="row spread"><b>Webhook · ${esc(webhooks[g.webhook])}</b>${button('replay','Webhooks abgleichen','sm','refresh')}</div>
    ${g.replay?msg('Letzter Abgleich · '+n(g.replay.checked)+' geprüft · '+n(g.replay.booked)+' gebucht · '+n(g.replay.pending)+' offen',g.replay.pending?'warn':'good'):'<small>Fehlende Rückmeldungen über den lokalen Partnerdienst abgleichen.</small>'}`:''}`;
 }
 function render(){
  const s=read();
  if(site!==s.site){site=s.site;frozen=null;offset=0;area='all';search=''}
  lastRows='';
  $('page').innerHTML=`<div class="pageTop sim-head"><div><h1>Spielmodus · ${esc(s.site)}</h1>
   <p>Während das Startfenster offen bleibt, läuft die Schicht auch ohne Browser weiter.</p></div>
   <div class="row">${btn('game','Zur Karte','','game')}${button('settings','Spielregeln','accent','config')}</div></div>
   <div class="sim-grid">
    <section class="frame stack sim-hub">
     <div class="row spread"><h2>Spielzeit</h2><span id="modeClock" class="mono"></span><span id="modeStatus"></span></div>
     ${controls('mode')}
     <div class="sim-jumps">${Object.entries(jumps).map(([v,l])=>button('jump'+v,'+ '+l)).join('')}</div>
     <small id="modeDuration"></small>
     <div id="modeProblem" class="message bad" role="alert" hidden></div>
     <div class="sim-stats" id="modeCounts"></div>
    </section>
    <section class="frame stack sim-customer">
     <div class="row spread"><h2>${icon('people')} Kundenmix</h2>${button('settings','Anpassen','link')}</div>
     <small id="modeStats"></small><div class="sim-mix" id="modeMix"></div>
    </section>
    <section class="frame stack">
     <h2>${icon('coin')} Musterfall SEPA</h2>
     <div class="stack" id="modeCase"></div>
    </section>
    <section class="frame stack">
     <div class="row spread"><h2>${icon('pulse')} Partner-Backend</h2>${btn('config','Einstellungen','link')}</div>
     <div class="stack" id="modeBackend"></div>
    </section>
   </div>
   ${s.life?'<section class="frame" id="lifeMode"></section>':''}
   <section id="simLog" class="frame stack">
    <div class="row spread"><h2>${icon('log')} Ablaufprotokoll</h2><div class="row">
     ${button('history','Verlauf laden','sm','refresh')}${button('export','JSON gesamt','sm accent','save')}</div></div>
    <p>Live erscheinen die letzten 80 Einträge. „Verlauf laden“ hält bis zu 3.000 Einträge zur Suche fest. Der Export lädt den aktuellen Gesamtverlauf aus dem Speicher.</p>
    <div class="sim-filters"><input type="search" id="simSearch" value="${esc(search)}" aria-label="Ablaufprotokoll durchsuchen" placeholder="z. B. Rücklastschrift, Beleg #8, epassi">
     <select id="simCategory" aria-label="Bereich">${options(Object.fromEntries(Object.entries(traceAreas).filter(([id])=>s.life||id!=='shift')),area)}</select>
     ${button('live','Live-Ansicht','sm','pulse')}</div>
    <div class="row spread"><small id="traceCount"></small><div class="row">${button('prev','← Zurück','sm')}${button('next','Weiter →','sm')}</div></div>
    <div id="traceRows"></div>
   </section>`;
  $('simSearch').oninput=e=>{search=e.target.value;offset=0;rows()};
  $('simCategory').onchange=e=>{area=e.target.value;offset=0;rows()};
  update();
 }
 function describe(t){
  return Object.entries(t.data||{}).map(([key,v])=>{
   if(v==null||v==='')return '';
   if(key==='event_id'&&t.kind.startsWith('shift.'))return 'Aufgabe #'+v;
   if(key==='incident_id'||key==='id'&&t.data.op?.startsWith('incidents.'))return 'Fall '+incidentRef(v);
   if(key==='status'&&v==='denied'&&t.data.op?.startsWith('incidents.'))return 'Einlass bestritten';
   if(key==='id'&&(t.kind.startsWith('shift.')||t.kind==='passage.signal'))return 'Vorfall #'+v;
   if((key==='signal'||key==='status'&&t.kind==='passage.signal')&&v==='offline')return 'Auswertung ausgefallen';
   if(key==='signal'&&v==='late')return 'Signal 10 Spielminuten später';
   if(key==='event_id'&&t.kind==='life.review')return v?'Vorfall #'+v:'';
   if(key==='kind')return kinds[v]||read().life?.catalog.find(c=>c.kind===v)?.title||v;
   if(typeof v==='boolean'&&key!=='allowed'&&key!=='discrepancy')return (fields[key]||key)+' '+(v?'Ja':'Nein');
   if(key==='provider')return words[v]||v;
   if(key==='scenario')return words[v]||v;
   if(key==='discrepancy')return v?'Monatsdifferenz':'';
   if(key==='delay')return 'Verzögerung '+v+' Tage';
   if(key==='ms')return v+' ms';
   if(key==='pilot')return v?'Musterfall':'';
   if(key==='duplicate')return v?'Wiederholung':'';
   if(key==='allowed')return v?'Einlass':'Kein Einlass';
   if(key==='decision')return words[v]||v;
   if(key.endsWith('_id'))return (fields[key]||key)+' #'+v;
   return (fields[key]||key)+' '+(key==='amount'?format(v):words[v]||v);
  }).filter(Boolean).join(' · ');
 }
 function category(t){
  if(t.kind==='provider'||t.kind==='webhook.replay')return 'backend';
  if(t.kind.startsWith('life.')||t.kind.startsWith('shift.')||t.kind.startsWith('passage.')||t.data.op?.startsWith('incidents.'))return 'shift';
  if(t.kind==='mail.reaction')return 'finance';
  if(t.kind.startsWith('billing.')||t.kind==='purchase'||t.kind==='month'||t.kind==='manager'&&t.data.op?.startsWith('finance.'))return 'finance';
  if(t.kind==='error'||t.kind==='incident')return 'error';
  if(t.kind.startsWith('training.')||t.kind.startsWith('season.')||['arrival','new','move','exit','locker','manual','manager'].includes(t.kind))return 'studio';
  return 'controls';
 }
 function problem(t){
  const d=t.data||{};
  return ['error','billing.skipped','incident','life.missed','life.escalate'].includes(t.kind)||['failed','unknown','denied','error','late','lost','missing','malformed','interrupted','offline','missed','uncertain','wrong_net','wrong_site','wrong_account','difference','blocked'].includes(d.status)||d.decision==='denied'||d.allowed===false;
 }
 function rows(){
  const source=frozen||game().trace,pattern=search.toLowerCase().trim();
  const key=[source[0]?.id,source.length,site,frozen!==null,pattern,area,offset].join('~');
  if(key===lastRows)return;lastRows=key;
  const invoice=/^beleg #([0-9]+)$/.exec(pattern);
  const found=source.filter(t=>(area==='all'||category(t)===area||area==='error'&&problem(t))&&
   (invoice?t.data.invoice_id===Number(invoice[1]):!pattern||[traces[t.kind],describe(t),dt(t.at),'#'+t.id,JSON.stringify(t)].join(' ').toLowerCase().includes(pattern)));
  if(offset>=found.length)offset=0;
  $('traceCount').textContent=(frozen?'Aufnahme':'Live')+' · '+(found.length?(offset+1)+'–'+Math.min(offset+pageSize,found.length)+' von '+n(found.length):'0 Treffer');
  const disabled=(cmd,value)=>{$('simLog').querySelector('[data-cmd="pilot:'+cmd+'"]').disabled=value};
  disabled('prev',offset===0);disabled('next',offset+pageSize>=found.length);disabled('live',!frozen);
  $('traceRows').innerHTML=found.slice(offset,offset+pageSize).map(t=>
   `<button class="sim-trace" data-cmd="pilot:detail${Number(t.id)}">
     <time>${esc(dt(t.at))} <b>${esc(hm(t.at))}</b></time>
     ${tag(traceAreas[category(t)],problem(t)?'bad':category(t)==='finance'?'warn':category(t)==='studio'?'neutral':'')}
     <span><b>${esc(traces[t.kind]||t.kind)}</b> <small>${esc(describe(t))}</small></span><span class="mono">#${esc(t.id)} ›</span>
    </button>`).join('')||msg('Keine passenden Einträge im geladenen Zeitraum.');
 }
 function settings(g=game()){
  const number=(id,label,v,max,min=0)=>input(id,label,v,'number',`min="${min}" max="${max}" step="1" required`);
  popup('Spielregeln · '+site,`<form id="modeForm" class="stack">
   <div class="row"><button type="button" class="sm" id="loadGameRules">Profil laden</button>
    <button type="button" class="sm" id="saveGameRules">Profil exportieren</button>
    <input id="rulesFile" type="file" accept=".json,application/json" hidden></div>
   <div class="fields">
    ${number('visits','Ankünfte pro Tag · 0–80',g.visits,80)}
    ${number('returnRate','Rückgaben in %',g.returnRate,100)}
    ${number('incidentRate','Teststörungen in %',g.incidentRate??5,100)}
    ${number('seed','Startwert · 1–999999',g.seed,999999,1)}
    ${select('modeSpeed','Spielminuten je Sekunde',Object.fromEntries(speeds.map(v=>[v,v+' min/s'])),g.speed)}
    ${read().life&&game().webhook?select('webhook','Webhook · Rückmeldung',webhooks,g.webhook||'normal'):''}
   </div>
   <small>Teststörungen treffen einzelne normale Ankünfte. Dabei können der Leser ausfallen, die Türmeldung ausbleiben, Kartenzahlungen oder Partneranfragen scheitern.</small>
   ${check('discrepancy','Je besuchtem Netz eine Differenz im Monatsbericht erzeugen',g.discrepancy??true)}
   ${check('pilot','SEPA-Musterfall aktivieren',g.pilot)}
   <small>Die Quote gilt für reguläre Einzüge. Bereits geplante Rückgaben bleiben bestehen. Der Musterfall wird nur einmal je Standort angelegt.</small>
   <hr><h3>Tarife gewichten</h3><p>Je Tarif 0 bis 100 Punkte. Null schließt einen Tarif aus. Das Verhältnis der Punkte bestimmt den Kundenmix.</p>
   <div class="fields">${Object.keys(kinds).map(k=>number('mix-'+k,kinds[k],g.mix[k],100)).join('')}</div>
   <small>Änderungen an der Tagesplanung gelten spätestens ab dem nächsten Tageslauf. Der Startwert beeinflusst die Auswahl der Gäste.</small>
   <button class="accent save-settings" type="submit">${icon('check')} Spielregeln speichern</button>
  </form>`);
  const form=$('modeForm');
  $('loadGameRules').onclick=()=>$('rulesFile').click();
  $('rulesFile').onchange=async e=>{
   const file=e.target.files[0];if(!file)return;
   try{
    if(file.size>16384)throw Error();
    const profile=JSON.parse(await file.text()),r=profile.rules;
    const valid=(v,min,max)=>Number.isInteger(v)&&v>=min&&v<=max;
    if(profile.format!=='studio.rules/1'||!r||!valid(r.visits,0,80)||!valid(r.seed,1,999999)
     ||!valid(r.incidentRate,0,100)||!valid(r.returnRate,0,100)||!speeds.includes(r.speed)
     ||typeof r.pilot!=='boolean'||typeof r.discrepancy!=='boolean'
     ||r.webhook!==undefined&&!Object.prototype.hasOwnProperty.call(webhooks,r.webhook)
     ||!Object.keys(kinds).every(k=>valid(r.mix[k],0,100))
     ||!Object.keys(kinds).some(k=>r.mix[k]>0))throw Error();
    if(form.isConnected){settings(r);notify('Profil geladen. Zum Übernehmen Spielregeln speichern.')}
   }catch{notify('Spielprofil nicht lesbar. Bitte eine JSON-Datei aus dem Ordner Profile wählen.',true)}
  };
  function values(){
   const mix=Object.fromEntries(Object.keys(kinds).map(k=>[k,+$('mix-'+k).value]));
   if(!Object.values(mix).some(Boolean)){notify('Gib mindestens einem Tarif Punkte.',true);return}
   return {mix,seed:+$('seed').value,visits:+$('visits').value,...($('webhook')?{webhook:$('webhook').value}:{}),
    returnRate:+$('returnRate').value,incidentRate:+$('incidentRate').value,discrepancy:form.elements.discrepancy.checked,
    speed:+$('modeSpeed').value,pilot:form.elements.pilot.checked};
  }
  $('saveGameRules').onclick=()=>{
   if(!form.reportValidity())return;
   const rules=values();if(rules)download('Spielregeln-'+site+'.json',{format:'studio.rules/1',rules})
  };
  form.onsubmit=e=>{e.preventDefault();const rules=values();if(rules)send('settings',{settings:rules})};
 }
 function confirm(minutes){
  const g=game(),jump=!!minutes;
  popup(jump?'Zeitsprung · '+jumps[minutes]:'Spiel starten · '+site,
   msg('Die Spielzeit gilt auch in der gekoppelten Verwaltung. Automatische Besuche, Verträge und Buchungen verändern diesen Spielstand. Für einen unabhängigen Versuch einen freien Spielstand verwenden.','warn')+
   kv('Spielzeit',esc(dt(g.at)+' · '+hm(g.at)+' Uhr'))+kv('Ankünfte pro Tag',n(g.visits))+kv('Musterfall SEPA',g.pilot?'Aktiv':'Aus')+
   `<p>${jump?'Nach dem Sprung steht die Spieluhr. Bitte warte auf die Bestätigung.':'Die Schicht läuft auch im Hintergrund weiter, bis du pausierst oder das Startfenster schließt.'}</p>`+
   button(jump?'advance'+minutes:'begin',jump?'Um '+jumps[minutes]+' vorspulen':'Schicht starten','accent','play'));
 }
 function send(cmd,extra={}){
  if(sent)return;
  return guard(async()=>{
   sent=true;
   const payload={cmd,request_id:requestID(),...extra};
   const note=setTimeout(()=>notify('Spielstand wird berechnet …'),650);
   try{
    let next;
    try{next=await api('sim.play',payload)}
    catch(err){
     if(!(err instanceof TypeError||err instanceof SyntaxError))throw err;
     // Eine verlorene Antwort kann nach dem Commit auftreten. Derselbe
     // Schlüssel liefert den aktuellen Stand ohne einen zweiten Zeitsprung.
     try{next=await api('sim.play',payload)}
     catch(retry){
      if(!(retry instanceof TypeError||retry instanceof SyntaxError))throw retry;
      throw new TypeError('Keine Bestätigung erhalten. Spielstand vor einem weiteren Befehl neu laden.');
     }
    }
    closeDialog();received(next);
    if(cmd==='advance')notify('Zeitsprung beendet · '+dt(next.game.at)+' '+hm(next.game.at)+' Uhr');
    if(cmd==='settings')notify('Spielregeln gespeichert.');
    if(cmd==='replay'&&next.game.replay)notify('Webhooks abgeglichen · '+n(next.game.replay.booked)+' gebucht · '+n(next.game.replay.pending)+' offen.');
   }finally{clearTimeout(note);sent=false}
  });
 }
 async function load(save=false){
  const report=await api('sim.trace');
  if(report.site!==site)throw Error('Standort hat sich geändert. Bitte neu laden.');
  if(save)download('Spielverlauf-'+site+'.json',report);
  else {frozen=report.trace;offset=0;rows()}
 }
 function command(arg){
  const g=game(),v=Number(arg.replace(/^\D+/,''));
  if(arg.startsWith('speed')&&speeds.includes(v))return send('settings',{settings:{speed:v}});
  if(arg.startsWith('jump')&&jumps[v])return confirm(v);
  if(arg.startsWith('advance')&&jumps[v])return send('advance',{minutes:v});
  if(arg.startsWith('detail')){
   const t=(frozen||g.trace).find(e=>e.id===v);
   if(!t){notify('Eintrag nicht mehr im Live-Fenster. Bitte den Verlauf laden.');return}
   popup('Eintrag #'+v,`<h3>${esc(traces[t.kind]||t.kind)}</h3><p>${esc(describe(t))}</p>${t.support?kv('Support-ID','<code>'+esc(t.support)+'</code>'):''}<pre class="trace-raw">${esc(JSON.stringify(t,null,2))}</pre>`);return;
  }
  switch(arg){
   case 'settings':return settings();
   case 'start':return g.enabled?send('start'):confirm(0);
   case 'begin':return send('start');
   case 'pause':return send('pause');
   case 'replay':return send('replay');
   case 'export':return guard(()=>load(true));
   case 'history':return guard(()=>load());
   case 'live':frozen=null;offset=0;return rows();
   case 'prev':offset=Math.max(0,offset-pageSize);return rows();
   case 'next':offset+=pageSize;return rows();
   case 'case':case 'backend':
    return guard(async()=>{
     area=arg==='case'?'finance':'backend';
     search=arg==='case'&&g.pilotInvoice?'Beleg #'+g.pilotInvoice:'';
     $('simCategory').value=area;$('simSearch').value=search;
     await load();$('simLog').scrollIntoView({block:'start'});
    });
  }
 }
 return {command,update,render};
};
