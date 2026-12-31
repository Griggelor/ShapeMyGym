/* Schicht und Bewertungsboard. Alle Kennzahlen, Entscheidungen und Folgen
   kommen aus dem Spielstand. Der Browser steuert keine eigene Spielzeit. */
'use strict';
window.createLifeControls=({read,api,guard,requestID,received,goto,showShift})=>{
 const model=()=>read().life;
 const button=(cmd,label,c='',i='')=>btn('life:'+cmd,label,c,i);
 const at=t=>esc(t.slice(8,10)+'.'+t.slice(5,7)+'. · '+t.slice(11,16));
 const score=l=>l.ratings?Number(l.stars).toFixed(1).replace('.',','):'–';
 const signed=v=>(v>0?'+':'')+String(v).replace('-','−');
 const filters={all:'Alle',open:'Unbeantwortet',low:'1–2 Sterne',high:'4–5 Sterne'};
 let site='',selected=0,filter='all',limit=8;
 const rendered=new WeakMap();
 function hot(id,html){
  const el=$(id);
  if(!el||rendered.get(el)===html)return;
  // Die Schaltflächen bleiben bei einem Takt ohne Änderung im DOM.
  const key=el.contains(document.activeElement)?document.activeElement.dataset.cmd:'';
  el.innerHTML=html;rendered.set(el,html);
  if(key)Array.from(el.querySelectorAll('button')).find(b=>b.dataset.cmd===key)?.focus({preventScroll:true});
 }
 // Kleine eigenständige Pixelmotive für Spielleiste, Rang und Punkte.
 const palette={k:'#1b2b45',y:'#ffdc60',o:'#ff922f',w:'#fffde8',p:'#ff776e',
  r:'#ce404d',m:'#63e6b3',g:'#239681',a:'#b5edfd',b:'#6588c2'};
 const tiles={
  star:['......k......','.....kyk.....','.....kyk.....','....kwyyk....','kkkkwyyyykkkk','kyyyyyyyyyyyk','.koyyyyyyyok.','..koyyyyyok..','...kyyyyyk...','..kyyyoyyyk..','..kyokkkoyk..','..kkk...kkk..'],
  heart:['..kkk...kkk..','.kpppk.kpppk.','kpppppkpppppk','kpwwppppppppk','kpwpppppppprk','kpppppppppprk','.kpppppppprk.','..kpppppprk..','...kpppprk...','....kpprk....','.....krk.....','......k......'],
  alert:['....kkkkk....','..kkwwwwpkk..','.kwppppppprk.','.kpppkkkpprk.','.kpppkkkpprk.','.kpppkkkpprk.','.kpppkkkpprk.','.kpppppppprk.','.kpppkkkpprk.','.krppkkkprrk.','kwwwwwwwwwwwk','kkkkkkkkkkkkk'],
  check:['......k......','....kkmkk....','..kkmmmmmkk..','.kmmmmmmmmmk.','.kwmmmmmkkmk.','.kwmmmmkkmgk.','.kmmkmkkmmgk.','.kgmkkkmmggk.','..kgmkmmggk..','..kggmmgggk..','...kkgggkk...','.....kkk.....'],
  cup:['..kkkkkkkkk..','kkkyyyyyyykkk','kwkwwyyyyokwk','kykwyyyyyokyk','kokwyyyyyokok','.kkwyyyyyokk.','...kyyyyok...','....kkokk....','.....kyk.....','....kkykk....','...kbbabbk...','..kkkkkkkkk..'],
  chat:['..kkkkkkkkk..','.kwwwwwwwwak.','kwawawawawwak','kwwwwwwwwwwak','kwwkwwkwwkwak','kwwkwwkwwkwak','kwwwwwwwwwwak','kaaaaaaaaaaak','.kkkaabkkkkk.','..kwwbk......','..kbkk.......','..kk.........'],
  people:['........kkk..','..kkkk.kaaak.','.kwwaakkaaak.','.kwaabkkabbk.','.kaabbk.kkk..','..kkkk.kyyyk.','..kaakkyyoyyk','.kkaaakkooook','kmmkkaamkkkkk','kwmmkkmmgk...','kmmmmmgggk...','kkkkkkkkkk...']
 };
 function pixel(name){
  const paths={};
  tiles[name].forEach((row,y)=>[...row].forEach((key,x)=>{
   if(palette[key])paths[key]=(paths[key]||'')+'M'+x+' '+y+'h1v1h-1Z';
  }));
  return '<svg class="lifePixel" aria-hidden="true" viewBox="0 0 13 12" shape-rendering="crispEdges">'+
   Object.entries(paths).map(([k,d])=>'<path fill="'+palette[k]+'" d="'+d+'"/>').join('')+'</svg>';
 }
 const stars=n=>'<span class="lifeStars" aria-label="'+n+' von 5 Sternen">'+
  [1,2,3,4,5].map(i=>'<i class="'+(n>=i?'':'empty')+'">'+pixel('star')+'</i>').join('')+'</span>';
 function bar(l){
  const alert=!!l.open;
  return `<button data-cmd="life:shift" class="${alert?'lifeHot':''}">
    ${pixel(alert?'alert':'check')}<span>Vorfälle <b id="lifeOpen">${l.open}</b><small>${l.unregistered?l.unregistered+' ohne Check-in':l.unstaffed?'Ferndienst':'Schicht öffnen'}</small></span></button>
   <button data-cmd="occupants" title="Mitglieder und zusätzliche Personen">
    ${pixel('people')}<span>Vor Ort <b id="lifePhysical">${l.physical}</b><small>Check-ins <b id="lifeBooked">${l.booked}</b></small></span></button>
   <button data-cmd="life:goals" title="Rang, Stimmung, Teamlast und Spielziele">
    ${pixel('heart')}<span>Stimmung <b>${l.mood}</b><small>Level ${l.level} · ${l.xp} XP</small></span></button>
   <button data-cmd="life:board" aria-label="Bewertungsboard öffnen">
    ${pixel('star')}<span><span class="lifeLong">Bewertungsboard</span><span class="lifeShort">Board</span> <b>${score(l)}</b><small>${l.ratings} ${l.ratings===1?'Stimme':'Stimmen'} →</small></span></button>`;
 }
 function mode(){
  const l=model();
  if(!l||!$('lifeMode'))return;
  hot('lifeMode',`<div class="row"><h2>${pixel('alert')} ${l.unstaffed?'Ferndienst':'Schicht'}</h2>
   ${l.unstaffed?tag(sourceLabel(l),'neutral'):''}
   ${tag(l.open+' offen',l.open?'warn':'')}${tag(l.automatic?'Automatik · '+l.rate+' %':'Nur manuell','neutral')}
   ${tag('Soziale Effekte '+(l.social?'an':'aus'),l.social?'':'neutral')}</div>
   <div class="row">${button('settings','Schichtregeln','sm','config')}${button('board','Bewertungsboard','sm','board')}
   ${l.unstaffed?button('remote','Einlass testen','sm','entry'):''}
   ${button('shift',l.unstaffed?'Zum Ferndienst':'Zur Schicht','accent sm','shift')}</div>`);
 }
 const meter=(title,value,c)=>`<div class="lifeMeter"><span>${title}</span><b>${value} %</b>
  <div><i class="${c}" style="width:${value}%"></i></div></div>`;
 const meters=l=>`<div class="lifeMeters">${meter('Stimmung',l.mood,'mood')}${meter('Ruf',l.reputation,'rep')}${meter('Teamlast',l.load,l.load>=75?'heavy':'load')}</div>`;
 function goals(l){
  return `<div class="lifeRank">${pixel('cup')}<div><div class="eyebrow">Level ${l.level} · ${l.xp} XP</div>
    <h2>${esc(l.rank)}</h2></div></div>${meters(l)}
    <div class="row spread lifeBadges">${tag(l.solved+' gelöst')}${tag(l.streak+' in Folge','neutral')}${tag(l.missed+' verpasst',l.missed?'warn':'neutral')}</div>
    <hr><h3>Spielziele · ${l.goals.filter(x=>x.done).length} / ${l.goals.length}</h3>
    <div class="lifeGoals">${l.goals.map(x=>`<div class="${x.done?'achieved':''}">${icon(x.done?'check':'cases')}<span>${esc(x.title)}</span></div>`).join('')}</div>`;
 }
 function focusCase(l){
  return l.cases.find(x=>x.id===selected)||l.cases[0];
 }
 // Ein Meldesignal und die sichtbare Belegung sind zwei verschiedene Dinge.
 // Selbst der Fehlalarm kann einen Verwaltungsfall ohne Spielperson erzeugen.
 const sourceNames={witness:'Gästehinweis',sensor:'Zählsensor',video:'Videoauswertung'};
 const signalNames={normal:'Normal',missed:'Nicht erfasst',uncertain:'Unsicher',late:'10 Spielminuten später',offline:'Ausfall'};
 const evidence={
  waiting:'Ein Gast kann die Abweichung anonym melden.',
  missed:'Die Technik hat den Zutritt übersehen. Ein Gast kann ihn melden.',
  late:'Die Meldung folgt nach 10 Spielminuten. Alternativ kann ein Gast den Vorfall jetzt melden.',
  offline:'Die Auswertung ist ausgefallen. Ein Gast kann den Vorfall melden.'
 };
 const managerCases=()=>btn('manager:faelle','Fälle in der Verwaltung','sm','arrow');
 const reportDate=new Intl.DateTimeFormat('de-DE',{timeZone:'Europe/Berlin',day:'2-digit',month:'2-digit',year:'numeric',
  hour:'2-digit',minute:'2-digit',second:'2-digit'});
 function sourceLabel(l){
  const scenario=l.detection==='witness'||l.signal==='normal'?'':' · '+signalNames[l.signal];
  return sourceNames[l.detection]+scenario;
 }
 function reportLine(r){
  return `<b>${esc(incidentRef(r.incident_id))} · ${esc(sourceNames[r.source])}${r.false_alarm?' · Fehlalarm':''}</b>
   <small>${esc(reportDate.format(new Date(r.at)))} · ${esc(r.confidence)} %</small>`;
 }
 function reports(){
  popup('Fernmeldungen · '+site,`<p>Die letzten 20 Meldungen am Standort. Die Zeit bezieht sich auf den Durchgang in deutscher Ortszeit. Der Prozentwert ist eine simulierte Einschätzung des Signals. Er sagt nichts über die Identität einer Person aus.</p>
   ${managerCases()}<div id="lifeReportList"></div>`);
  reportList(model());
 }
 function reportList(l){
  hot('lifeReportList',(l.reports||[]).map(r=>`<article class="lifeFeed">${reportLine(r)}
   <p>${r.false_alarm?'Keine zusätzliche Person':esc(l.catalog.find(c=>c.kind===r.kind)?.title||'Zutritt')+' · Spielvorfall #'+esc(r.id)}</p>
   <p>${esc(r.reader)} · ±${esc(r.window)} s · ${esc(r.count)} gezählt · ${r.direction==='entry'?'Eintritt':'Richtung unklar'}</p>
   ${btn('manager:fall-'+r.incident_id,'Fall '+incidentRef(r.incident_id)+' öffnen','sm','arrow')}</article>`).join('')
    ||msg('Noch keine Meldung eingegangen.'));
 }
 function station(l){
  const latest=l.reports?.[0];
  return `<section class="lifeStation stack">
   <div class="row spread"><h3>${icon('pulse')} Ohne Personal</h3>${button('reports','Meldungen','link','log')}</div>
   <div id="lifeReport" role="status">${latest?reportLine(latest):'<b>Keine Fernmeldung</b><small>Hinweise werden anonym übermittelt.</small>'}</div>
   <small>Aktiv · ${esc(sourceLabel(l))}</small>
   <div class="${latest?'cols':'stack'}">${button('remote','Einlass testen','accent sm','entry')}${latest?btn('manager:faelle','Fälle prüfen','sm','arrow'):''}</div>
  </section>`;
 }
 function remote(){
  const s=read(),l=s.life;
  if(!l.unstaffed)return settings();
  const inside=p=>s.inside.some(i=>i.member_id===p.member_id);
  const ready=p=>p.active&&!p.pending&&!inside(p)&&p.paid&&p.visits!==0;
  const first=s.people.find(p=>p.kind==='ten'&&ready(p))||s.people.find(ready)||s.people[0];
  const contracts=Object.fromEntries(s.people.map(p=>[p.id,`#${p.id} · ${p.name} · ${p.tariff}${inside(p)?' · vor Ort':''}`]));
  popup('Einlass testen · '+site,`<div class="row spread">${tag(sourceLabel(l),'neutral')}${button('settings','Regeln ändern','link','config')}</div>
   <h3>Eine Karte, zwei Personen</h3>
   <p>Der Leser prüft den Vertrag. Bei einer Freigabe wird ein Besuch gebucht und eine zweite Person geht ohne Check-in mit. Bei einer 10er-Karte wird ein Besuch abgezogen.</p>
   ${select('lifeContract','Vertrag für den Scan',contracts,first?.id)}
   ${button('passage','Eine Karte, zwei Personen','primary','qr')}
   ${l.detection==='witness'?msg('Ein Gast meldet den Vorfall auf deinen Klick. Wähle dafür nach dem Scan „Anonym melden“.'):
    msg('Die Auswertung ist simuliert. Sie liefert ein Signal ohne Bild, Gesicht oder Namen.')}
   <hr><h3>Weitere Proben</h3>
   ${button('catalog','Vorfall ohne neuen Scan auslösen','','add')}
   ${l.detection!=='witness'?button('false_alarm','Fehlalarm ohne weitere Person','','shift'):''}
   <small>Über jeden Hinweis entscheidet die Verwaltung. Auskunft und Abrechnung bleiben dort getrennt vom Spiel.</small>`);
 }
 function actionCard(item,l){
  const picker=l.cases.length>1?button('queue','Alle '+l.cases.length+' →','link'):'';
  const inspect=l.unstaffed?button('inspect','Anonym melden','primary','board'):button('inspect','Rundgang machen','primary','search');
  const last=l.feed[0];
  if(!item){
   if(l.unstaffed)return last?`<div class="lifeCalm lifeSummary"><h3>${esc(last.title)}</h3><p>${esc(last.text)}</p></div>`:
    '<p>Der Empfang ist unbesetzt. Teste einen Durchgang oder starte die Spieluhr für automatische Besuche.</p>';
   return `<div class="lifeCalm">${pixel(last?.tone==='bad'?'alert':'check')}<h3>${esc(last?.title||'Alles im Blick')}</h3>
    <p>${esc(last?.text||'Wähle einen Vorfall oder starte die Spieluhr. Klicke auf eine Sprechblase im Studio, um einzugreifen.')}</p></div>
    <div class="cols">${button('inspect','Rundgang','','search')}${button('goals','Spielziele','','trophy')}</div>`;
  }
  const decisions=item.choices.map(ch=>`<button class="lifeChoice" data-cmd="life:resolve:${item.id}:${esc(ch.id)}">
   <b>${esc(ch.label)}</b><small>${esc(ch.hint)}</small></button>`).join('');
  const fallback=l.unstaffed?'Eine zusätzliche Person ist im Studio. Ein Gast kann den Vorfall anonym melden.':
   'Du zählst mehr Menschen als Check-ins. Mach einen Rundgang, um die Abweichung zu klären.';
  const description=item.detected?item.detail:evidence[item.evidence]||fallback;
  return `<article class="lifeCase stack">
    <div class="row spread"><span class="eyebrow">${esc(zones[item.zone])} · #${item.id}</span>
     <span id="lifeDeadline"></span>${picker}</div>
    <h3>${esc(item.detected?item.title:'Die Belegung stimmt nicht')}</h3>
    ${item.detected&&item.late?'<b class="lifeLate">Eine Beschwerde ist eingegangen.</b>':''}
    <p>${esc(description)}</p>
    ${item.incident_id?msg(`${item.evidence==='uncertain'?'Signal unsicher. ':''}Fall ${esc(incidentRef(item.incident_id))} bleibt nach dem Verlassen in der Verwaltung.`,item.evidence==='uncertain'?'warn':''):''}
    ${!item.detected&&l.unstaffed&&l.cases.filter(c=>!c.detected).length>1?'<small>Der Hinweis umfasst alle unentdeckten Personen.</small>':''}
    ${item.detected?decisions:inspect}
   </article>`;
 }
 function shift(){
  const l=model(),item=focusCase(l);
  selected=item?.id||0;
  if(!$('lifeShift'))$('panel').innerHTML='<div id="lifeShift" class="stack"></div>';
  hot('lifeShift',`<div class="row spread"><h2>${l.unstaffed?'Ferndienst':'Schicht'}</h2>${button('settings','Regeln','link','config')}
   ${button('history','Verlauf','link','log')}</div>
   ${l.unstaffed?station(l):meters(l)}
   ${l.unregistered?msg(`<b>${l.physical} vor Ort · ${l.booked} mit Check-in</b>${l.unregistered} ohne Check-in ${item?.detected&&l.cases.some(x=>!x.detected)?button('inspect',l.unstaffed?'Anonym melden →':'Rundgang →','link'):''}`,'warn'):''}
   ${item&&read().game.running?btn('pilot:pause','Spieluhr anhalten','sm warn','pause'):''}
   ${actionCard(item,l)}
   ${button('catalog','Vorfall auslösen',item||l.unstaffed?'sm':'primary','add')}
   ${!l.unstaffed?button('settings','Ohne Personal testen','sm','config'):''}
   ${!l.unstaffed&&l.reports?.length?button('reports','Frühere Fernmeldungen','sm','log'):''}
   <div class="row spread">${button('board','Bewertungsboard','link','board')}
   ${button('goals',l.xp+' XP','link','trophy')}</div>`);
  if(item)hot('lifeDeadline',tag(item.remaining+' min',item.late||item.remaining<=10?'bad':'warn'));
 }
 function queue(){
  popup('Offene Vorfälle',model().cases.map(c=>button('show:'+c.id,
   zones[c.zone]+' · '+(c.detected?c.title:'Belegung prüfen')+' · '+c.remaining+' min','lifeQueue','shift')).join(''));
 }
 function history(){
  const l=model();
  popup('Schichtverlauf',`<p>Letzte Meldungen in Spielzeit. Das Ablaufprotokoll im Spielmodus enthält weitere Details.</p>
   <div>${l.feed.map(f=>`<div class="lifeFeed">${tag(at(f.at),f.tone==='good'?'':f.tone)}
    <h3>${esc(f.title)}</h3><p>${esc(f.text)}</p></div>`).join('')||msg('Noch keine Meldungen in dieser Schicht.')}</div>
    ${btn('simulation','Zum Spielmodus','sm','simulation')}`);
 }
 function catalog(){
  const l=model(),groups=[...new Set(l.catalog.map(c=>c.group))];
  popup('Vorfall auslösen',`<p>Ein Klick erzeugt einen Vorfall im aktuellen Spielstand. Die Frist läuft mit der Spieluhr.</p>
   ${l.unstaffed?button('remote','Eine Karte, zwei Personen testen','accent','qr'):''}
   ${select('lifeGroup','Thema',Object.fromEntries(['Alle',...groups].map(g=>[g,g])),'Alle')}
   <div id="lifeCatalog"></div>`);
  const draw=()=>hot('lifeCatalog',l.catalog.filter(c=>$('lifeGroup').value==='Alle'||$('lifeGroup').value===c.group)
   .map(c=>`<button data-cmd="life:spawn:${esc(c.kind)}" class="lifeQueue">
    <span><small>${esc(c.group)} · ${esc(zones[c.zone])} · ${c.minutes} min ${c.hidden&&!l.unstaffed?'· verdeckt':''}</small><b>${esc(c.title)}</b></span>${icon('add')}</button>`).join(''));
  $('lifeGroup').onchange=draw;draw();
 }
 function settings(){
  const l=model();
  popup('Schichtregeln · '+site,`<form id="lifeRules" class="stack">
   <section class="lifeSetup stack">
    <label><input id="lifeUnstaffed" type="checkbox" ${l.unstaffed?'checked':''}>Studio ohne Personal</label>
    <p>Der Ferndienst nimmt anonyme Hinweise an. Namen, Tageskarte und Mahnung prüfst du in der Verwaltung.</p>
    <div id="lifeRemoteRules" class="stack">
     ${select('lifeVideo','Wie wird eine zusätzliche Person gemeldet?',sourceNames,l.detection||'sensor')}
     ${select('lifeSignal','Technisches Signal',signalNames,l.signal||'normal')}
     <small id="lifeSourceHint"></small>
     <div class="cols">
      ${input('lifeWindow','Suchfenster in Sekunden',l.window??45,'number','min="1" max="300" step="1" required')}
      ${input('lifeFollowRate','Mitgehen in %',l.followRate??5,'number','min="0" max="100" step="1" required')}
     </div>
     <small>Das Fenster gilt vor und nach dem Durchgang. Die Chance fürs Mitgehen gilt je erfolgreichem automatischen Besuch.</small>
     ${read().game.enabled||read().game.primed?'':'<small>Die erste Aktivierung stellt die Spieluhr auf 09:00 Uhr. Sie bleibt bis zum Start stehen.</small>'}
    </div>
   </section>
   <label class="lifeToggle"><input id="lifeAutomatic" type="checkbox" ${l.automatic?'checked':''}>Vorfälle automatisch erzeugen</label>
   ${input('lifeRate','Chance je Spielstunde in %',l.rate,'number','min="0" max="100" step="1" required')}
   <small>Von 06 bis 21 Uhr zieht das Spiel stündlich ein Los. Andrang und Ablehnungen können zusätzliche Beschwerden auslösen. Offene Vorgänge behalten ihre Fristen.</small>
   <hr><label><input id="lifeSocial" type="checkbox" ${l.social?'checked':''}>Soziale Effekte aktivieren</label>
   <p>Ruf, Stimmung und Trainingsduos beeinflussen die Gästezahl am nächsten Spieltag. Beim Abschalten lösen sich bestehende Duos auf.</p>
   ${msg('Bei aktiven sozialen Effekten reagieren virtuelle Gäste auf eine manuell freigegebene Testmahnung. Am nächsten Spieltag können sie automatisch ganz oder teilweise zahlen, widersprechen oder die Nachricht ignorieren.','warn')}
   ${msg('Alle Bewertungen und Antworten bleiben im lokalen Spielstand. Die Vorgaben gelten nur für diesen Standort.')}
   <div class="lifeSaveRow"><button id="lifeSave" type="submit" class="accent">${icon('check')}Schichtregeln speichern</button></div></form>`);
  function changeSource(){
   const enabled=$('lifeUnstaffed').checked,source=$('lifeVideo').value;
   $('lifeRemoteRules').hidden=!enabled;
   $('lifeWindow').disabled=!enabled;
   $('lifeFollowRate').disabled=!enabled;
   $('lifeSignal').parentElement.hidden=source==='witness';
   $('lifeSourceHint').textContent={
    witness:'Ein virtueller Gast gibt über „Anonym melden“ einen Hinweis. Die Technik bleibt aus.',
    sensor:'Ein fiktiver Zählsensor meldet zusätzliche Durchgänge ohne Namen.',
    video:'Die Simulation erzeugt ausschließlich Hinweise zum Durchgang. Sie verwendet weder Kameras noch Bilder und erkennt keine Gesichter.'
   }[source];
  }
  $('lifeUnstaffed').onchange=$('lifeVideo').onchange=changeSource;
  changeSource();
  $('lifeRules').onsubmit=e=>{
   e.preventDefault();
   const unstaffed=$('lifeUnstaffed').checked;
   const settings={social:$('lifeSocial').checked,automatic:$('lifeAutomatic').checked,rate:+$('lifeRate').value,unstaffed};
   if(unstaffed)Object.assign(settings,{detection:$('lifeVideo').value,signal:$('lifeSignal').value,
    window:+$('lifeWindow').value,followRate:+$('lifeFollowRate').value});
   send('settings',{settings});
  };
 }
 function board(){
  $('page').innerHTML=`<div class="pageTop lifeHead"><div><h1>Bewertungsboard · ${esc(site)}</h1>
   <p>Die letzten 40 Gästestimmen aus deinem Studio. Alle Beiträge und Antworten bleiben im Spielstand.</p></div>
   <div class="row">${button('settings','Schichtregeln','','config')}${button('shift','Zur Schicht','accent','game')}</div></div>
   <div class="lifeBoard">
    <div class="stack">
     <section class="frame lifeHero stack" id="lifeHero"></section>
     <section class="frame stack lifeProfile" id="lifeProfile"></section>
    </div>
    <section class="frame lifeWall">
     <div class="section-title"><h2>${pixel('chat')} Gästestimmen</h2><span id="lifeCount"></span></div>
     <div class="lifeFilters" id="lifeFilters"></div>
     <div id="lifeReviews"></div>
    </section>
   </div>`;
  updateBoard();
 }
 function review(r){
  const id=[...r.alias].reduce((n,x)=>n+x.charCodeAt(0),0);
  return `<article class="lifeReview">
    <div class="lifeBy">${avatar({member_id:id})}<div><h3>${esc(r.alias)}</h3><small>${at(r.at)} Uhr</small></div>${stars(r.stars)}</div>
    <p>${esc(r.text)}</p>
    ${r.reply?`<div class="lifeReply"><b>Antwort des Studios</b><p>${esc(r.reply)}</p></div>`:
     `<div class="lifeActions">${r.choices.map(c=>`<button class="sm" title="${esc(c.text)}" data-cmd="life:reply:${r.id}:${esc(c.id)}">${esc(c.label)}</button>`).join('')}
      ${button('preview:'+r.id,'Vorschau','link')}</div>`}
   </article>`;
 }
 function updateBoard(){
  const l=model();
  if(!$('lifeHero'))return;
  const reviews=l.reviews,visible=reviews.filter(r=>filter==='open'?!r.reply:filter==='low'?r.stars<=2:filter==='high'?r.stars>=4:true);
  hot('lifeHero',`<div class="lifeScore">${pixel('star')}<div><strong>${score(l)}</strong> / 5
    <small>${l.ratings} ${l.ratings===1?'Bewertung':'Bewertungen'} insgesamt</small></div></div>
    <div class="lifeSocial"><div class="row spread"><h3>Soziale Effekte</h3>${button('settings',l.social?'Aktiv':'Aus','sm','config')}</div>
    ${l.social?`<p>${l.referrals} ${l.referrals===1?'Empfehlung':'Empfehlungen'} · ${signed(l.demand)} ${Math.abs(l.demand)===1?'Ankunft':'Ankünfte'} pro Tag</p>
     ${l.friends.length?`<div class="lifeDuo"><b>Trainingsduos · ${l.friends.length}</b><p>${l.friends.map(pair=>esc(pair.name)).join(' · ')}</p></div>`:''}`:
     '<p>Aktiviere die sozialen Effekte, damit der Ruf die Nachfrage beeinflusst.</p>'}</div>`);
  hot('lifeProfile',goals(l)+button('history','Schichtverlauf','sm','log'));
  hot('lifeCount',tag(visible.length+' von '+reviews.length,'neutral'));
  hot('lifeFilters',Object.entries(filters).map(([key,title])=>button('filter:'+key,title,filter===key?'on':'')).join(''));
  hot('lifeReviews',visible.length?
   visible.slice(0,limit).map(review).join('')+(limit<visible.length?button('more','Weitere Stimmen anzeigen','lifeMore'):''):
   reviews.length?'<div class="lifeCalm"><h3>Keine passenden Stimmen</h3>'+button('filter:all','Alle Bewertungen','sm')+'</div>':
   `<div class="lifeCalm">${pixel('chat')}<h3>Wer schreibt die erste Bewertung?</h3>
    <p>Reagiere auf einen Vorfall im Studio. Hier kannst du die Folgen deiner Entscheidung sehen und antworten.</p>
    ${button('catalog','Vorfall auslösen','accent','add')}</div>`);
 }
 function preview(id){
  const review=model().reviews.find(r=>r.id===Number(id));
  if(!review||review.reply)return notify('Die Bewertung ist bereits beantwortet oder wurde archiviert.');
  popup('Antwort an '+review.alias,stars(review.stars)+`<p>${esc(review.text)}</p>`+
   review.choices.map(c=>'<hr><p>'+esc(c.text)+'</p>'+button('reply:'+id+':'+c.id,c.label)).join(''));
 }
 function update(page,tab){
  const s=read(),l=s.life;
  $('lifeBar').hidden=!l;
  $('game').classList.toggle('hasLife',!!l);
  if(!l)return;
  if(site!==s.site){site=s.site;filter='all';limit=8;selected=0}
  if($('lifeReportList'))reportList(l);
  if(page==='game'){
   hot('lifeBar',bar(l));
   if(tab==='shift'&&$('lifeShift'))shift();
  }
  if(page==='board')updateBoard();
  if(page==='simulation')mode();
 }
 function send(cmd,data={}){
  return guard(async()=>{
   const before=model(),request={cmd,request_id:requestID(),...data};
   let next;
   try{next=await api('sim.life',request)}
   catch(error){
    if(!(error instanceof TypeError||error instanceof SyntaxError))throw error;
    // Eine Antwort kann nach der Buchung ausfallen. Nie mit neuer ID wiederholen.
    next=await api('sim.life',request);
   }
   const l=next.life;
   if(cmd==='spawn'||cmd==='passage')selected=l.cases.find(c=>!before.cases.some(x=>x.id===c.id)&&c.kind===(data.kind||'tailgate'))?.id||0;
   closeDialog();received(next,cmd==='passage'&&selected?{id:selected,contract:data.contract_id}:null);
   if(['spawn','inspect','passage','false_alarm'].includes(cmd))showShift(focusCase(l)?.zone||'desk');
   if(cmd==='settings'){
    if(l.unstaffed&&!before.unstaffed)showShift(focusCase(l)?.zone||'desk');
    notify('Schichtregeln gespeichert.');
   }
   if(cmd==='inspect')notify(before.unstaffed?'Gästehinweis abgegeben. Prüfe die Fernmeldungen.':
    before.cases.some(x=>!x.detected)?'Rundgang beendet. Prüfe die Vorfälle.':'Rundgang beendet.');
   if(cmd==='false_alarm')notify('Fehlalarm ausgelöst. Die Belegung bleibt gleich.');
   if(cmd==='resolve'||cmd==='reply'){
    const changes=[cmd==='resolve'?'Entscheidung getroffen':'Antwort gespeichert'];
    for(const [k,text] of [['xp','XP'],['mood','Stimmung'],['reputation','Ruf']]){
     if(l[k]!==before[k])changes.push(signed(l[k]-before[k])+' '+text);
    }
    if(l.level>before.level)changes.push('Level '+l.level+' erreicht!');
    notify(changes.join(' · '));
   }
  });
 }
 function command([cmd,id,choice]){
  switch(cmd){
   case 'staffing':return send('settings',{settings:{unstaffed:id==='remote'}});
   case 'shift':case 'show':
    if(id)selected=Number(id);
    return showShift(focusCase(model())?.zone||(model().unstaffed?'desk':''));
   case 'board':filter='all';limit=8;return goto('board');
   case 'filter':filter=id;limit=8;return updateBoard();
   case 'more':limit+=8;return updateBoard();
   case 'settings':return settings();
   case 'history':return history();
   case 'remote':return remote();
   case 'reports':return reports();
   case 'passage':return send(cmd,{contract_id:Number($('lifeContract').value)});
   case 'false_alarm':return send(cmd);
   case 'preview':return preview(id);
   case 'goals':return popup('Spielziele',goals(model())+btn('goals','Weitere Schichtziele','sm','trophy'));
   case 'queue':return queue();
   case 'catalog':return catalog();
   case 'spawn':return send(cmd,{kind:id});
   case 'inspect':return send(cmd);
   case 'resolve':case 'reply':return send(cmd,{id:Number(id),choice});
  }
 }
 return {update,command,board,shift,mode,zone:()=>model()&&focusCase(model())?.zone};
};
