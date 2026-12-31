(()=>{
'use strict';
const {esc:E,badge,call,caught,toast,token,site,dialog,form,close}=window.ui;
const stamp=v=>v?new Date(v).toLocaleString('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit',day:'2-digit',month:'2-digit'}):'Ausstehend';
const num=v=>v.toLocaleString('de-DE',{maximumFractionDigits:1});
const parts={storage:'Datenträger',backup:'Sicherung',remote:'Ferndienst','payment.Nord':'Zahlung Nord','payment.Sued':'Zahlung Sued'};
const row=(label,v)=>`<div class="srv-field"><span>${label}</span><strong>${v}</strong></div>`;
const uid=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const date=v=>v?new Date(v*1000).toLocaleString('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit'}):'–';
const linked=(on,ok)=>!on?badge('Aus'):ok?badge('Verbunden','good'):badge('Keine Verbindung','warn');
const signals=(d,loc)=>{
 const a=d.alarm||{},e=d.edge||{},t=d.team||{};
 return `<div class="srv-lines"><section class="card stack">
  <div class="row between"><h3>Standortdienst</h3>${linked(e.enabled,e.online)}</div>
  <div><strong>${E(loc)}</strong><p class="small muted">${e.seen?'Letzter Kontakt · '+stamp(e.seen):'Kein Lesersignal'}</p></div>
  <span class="small">${e.enabled?((e.pending===1?'1 Kontaktprüfung offen':e.pending+' Kontaktprüfungen offen')+(e.alarm?' · Störung prüfen':'')+(e.deferred?.active?' · Ohne Fallplatz '+e.deferred.active:'')+(e.deferred?.review?' · Zur Nachsicht '+e.deferred.review:'')):'Im Testverbund verfügbar'}</span>
 </section><section class="card stack">
  <div class="row between"><h3>Alarmempfänger</h3>${linked(a.enabled,a.connected)}</div>
  <div><strong>${a.enabled?a.pending+' ausstehend':'Separater Testprozess'}</strong>
  <p class="small muted">${a.last?'Letzte Bestätigung · '+stamp(a.last):'Noch keine Bestätigung'}</p></div>
  <span class="small">${a.oldest?'Älteste Meldung · '+stamp(a.oldest):'Lokale Übung ohne Notruf'}</span>
 </section><section class="card stack">
  <div class="row between"><h3>Teamzugang</h3>${t.enabled?badge('TLS aktiv','good'):badge('Aus')}</div>
  <div><strong>${t.count===1?'1 Gerät':(t.count||0)+' Geräte'} freigegeben</strong>
  <p class="small muted">${t.enabled?'Nur Ferndienst · Port '+t.port:'Start mit eigenem Zertifikat'}</p></div>
  <button class="sm" data-srv-team>Geräte verwalten</button>
 </section></div>`
};
const stateTitle={running:'Läuft',waiting:'Neustart',checking:'Prüfung',blocked:'Gesperrt'};
const labels={Manager:'Verwaltung',Alarm:'Alarmempfänger',Nord:'Leser Nord',Sued:'Leser Sued'};
const reason={unresponsive:'Antwort fehlt',exit:'Prozess beendet',offline:'Verbindung fehlt',config:'Start prüfen',limit:'Neustartgrenze erreicht',start:'Start läuft'};
const bootChecks={center:'Zentrale',manager:'Verwaltung',supervision:'Aufsicht',maintenance:'Sicherungsbetrieb',monitor:'Prüfdienst',profile:'Bestand'};
function startup(b,detail=false){
 if(!b)return '';
 const keys=Object.keys(bootChecks),missing=keys.filter(k=>b.checks?.[k]!==true);
 const ready=b.ready&&b.phase==='ready'&&!missing.length&&b.age!=null;
 const title=ready?'Betriebsbereit':b.age==null?'Startmeldung fehlt':b.phase==='waiting'?'Start läuft':'Betrieb prüfen';
 const mode=b.age==null?'Status unbekannt':b.resume?'Wiederanlauf':'Regulärer Start';
 const hint=b.age==null?'Kein aktueller Nachweis. Zentrale und Aufsicht am Server prüfen.':missing.length?'Zu prüfen · '+missing.map(k=>bootChecks[k]).join(', '):'Alle sechs lokalen Prüfungen bestanden.';
 return `<section class="smg-startup ${ready?'':'smg-start-warn'}"><div class="row between"><strong>${mode}</strong>${badge(title,ready?'good':'warn')}</div>
  <p class="small">${hint}${b.age==null?'':' · vor '+num(b.age)+' s'}</p>
  ${detail?`<div class="smg-start-grid">${keys.map(k=>row(bootChecks[k],b.age==null?'Unbekannt':missing.includes(k)?'Prüfen':'OK')).join('')}</div>
  <p class="small">Der lokale Prüfdienst und eine verbundene externe Kontrollstelle sind getrennte Nachweise. Den Empfang am zweiten Rechner prüfen.</p>`:''}</section>`
}
function capacity(label,c,short=false){
 if(!c||short&&c.state==='normal')return '';
 const status={normal:'Im Rahmen',warning:'90 % erreicht · Aufteilung planen',full:'Grenze erreicht',blocked:'Vollständige Archivprüfung gesperrt'};
 const space=c.freeMiB==null?'Freier Platz unbekannt':num(c.freeMiB/1024)+' GiB frei';
 return `<p class="small ${c.state==='normal'?'muted':'smg-hint'}"><strong>${label} · ${status[c.state]}</strong><br>
   ${c.count} von ${c.limit} Archiven · ${space} · ca. ${num(c.seconds/3600)} h bis zur Dateigrenze im 15-Minuten-Takt</p>`
}
function operations(o){
 if(!o)return '';
 const {watch:w,monitor:m,rehearsal:r,archive:a}=o;
 const old=!o.active||!w.fresh, online=!old&&w.ok;
 const restored=r&&r.fresh&&r.ok&&r.ready&&!r.fallback;
 const seen=m.enabled&&m.connected;
 const copying=o.mirror&&o.task==='copy',run=o.task==='restore';
 const recovering=run?'Prüfung läuft':!r?'Ausstehend':r.reportFresh===false?'Prüfbericht veraltet':r.ok&&r.dataFresh===false?'Archiv zu alt':!r.fresh?'Prüfung fällig':r.fallback?'Stand prüfen':r.ok?'Start bestätigt':r.code==='BACKUP_EMPTY'?'Noch leer':'Fehler';
 const copyState=copying?'Kopiert':o.copyDue?'Pausiert':!o.mirror?'Optional':!a?'Ausstehend':a.reportFresh===false?'Prüfbericht veraltet':a.ok&&a.dataFresh===false?'Kopie zu alt':!a.fresh?'Prüfung fällig':!a.ok?'Ziel prüfen':a.sameDevice?'Selbes Laufwerk':'Geprüft';
 const copyGood=a&&a.ok&&a.fresh&&!a.sameDevice;
 const jobs=w.services.map(v=>{
   const live=!old&&v.state==='running';
   const hint=old?'Stand unklar':live?(v.restarts===1?'1 Neustart':v.restarts+' Neustarts'):
    v.retry?'In '+v.retry+' s':reason[v.reason]||stateTitle[v.state];
   return `<div class="smg-job ${live?'':'smg-attn'}"><i aria-hidden="true"></i><div><strong>${E(labels[v.name])}</strong>
    <small>${old?'':E(stateTitle[v.state])+' · '}${E(hint)}</small></div></div>`
 }).join('');
 const rejected=a?.rejected||0;
 const name=o.task==='failure'?'Hintergrundprüfung fehlgeschlagen':old?'Aufsicht prüfen':online?'Alle vier Dienste aktiv':'Dienste prüfen';
 return `<section class="smg-ops card" aria-label="Betriebsprüfung">
 <div class="row between"><h3>Betriebsprüfung</h3>${badge(name,online&&o.task!=='failure'?'good':'warn')}</div>
 ${o.center?(o.center.active?`<p class="small ${o.center.due?'smg-hint':'muted'}">${o.center.lan?'Privates Netz · '+o.center.peers+(o.center.peers===1?' zugelassene Adresse':' zugelassene Adressen'):'Nur dieser Rechner'} · Zertifikate bis ${stamp(o.center.expiresAt)} · ${o.center.maintenance?'Wechsel ab 03 Uhr bei Fälligkeit':'Wechsel bei Fälligkeit zum Start'}${o.center.due?' · Erneuerung fällig':''}${o.center.renewed?' · Geräte neu koppeln':''}</p>`:'<p class="smg-hint">Aktueller Prüfstand der Zentrale fehlt. Zertifikate und Startfenster prüfen.</p>'):''}
 ${o.center?.prepared?'<p class="small smg-hint">Profilwechsel vorgemerkt. Vor dem Stopp alle Folgeprofile verteilen und mit Starter 59 den Stand prüfen.</p>':''}
 ${startup(o.startup)}
 ${capacity('Quelle',o.sourceCapacity,true)}${capacity('Zweitziel',o.mirrorCapacity,true)}
 <div class="smg-jobs">${jobs||'<p class="muted small">Aufsicht startet …</p>'}</div>
 <div class="smg-detail">
 <article><span>Kontrollstelle</span>
 <strong class="${seen?'smg-ok':'smg-warn'}">${seen?'Verbunden':m.enabled?'Kontakt fehlt':'Prüfdienst aus'}</strong>
 <small>${m.last?'Letzte Abfrage · '+stamp(m.last):m.enabled?(o.center?'Kontrollplatz starten':'Starter 44 separat öffnen'):'Profil und Prüfport prüfen'}</small></article>
 <article><span>Wiederherstellung</span><strong class="${run?'':restored?'smg-ok':'smg-warn'}">${recovering}</strong>
 <small>${r?.createdAt?'Archiv · '+stamp(r.createdAt):'Nach Einrichtung und Sicherung'}</small></article>
 <article><span>Zweitkopie</span><strong class="${copyGood?'smg-ok':o.mirror||o.copyDue?'smg-warn':''}">${copyState}</strong>
 <small>${a?.latest?'Letzter Stand · '+stamp(a.latest):o.mirror?'Kopierziel kontrollieren':o.copyDue?'Mit Ziel neu starten':'Kein Ziel eingerichtet'}</small></article></div>
 ${r?.fallback?'<p class="smg-hint">Ein Archiv war unbrauchbar oder zweifelhaft. Die Probe startete einen geprüften Stand. Den Zeitpunkt vor einer Übernahme abgleichen.</p>':''}
 ${rejected?'<p class="smg-hint">Abgewiesene Archive am Zweitziel · '+rejected+'</p>':''}
 <div class="row between"><small>Nur Testbetrieb · Aktiver Bestand bleibt erhalten</small>
 <button class="sm" data-ops-info>Prüfdetails</button></div></section>`
}
function details(o){
 const r=o.rehearsal,a=o.archive;
 const texts={BACKUP_EMPTY:'Zuerst die Leitung einrichten und eine neue Sicherung abwarten.',BACKUP_FALLBACK:'Möglicher Rückfall. Die letzte verwendbare Sicherung mit dem laufenden Stand abgleichen.',BACKUP_OK:'Beide Studios sind im getrennten Prüfbestand gestartet. Der Prüfserver wurde beendet.'};
 const msg=r?(texts[r.code]||'Sicherungen und Rechte prüfen. Weitere Hinweise im Handbuch unter Rückspiel.'):'Das Prüfergebnis steht aus.';
 dialog('Betriebsprüfung · Beide Studios',`<div id="ops-info" class="stack">
  ${startup(o.startup,true)}
  <h3>Wiederherstellung</h3><p>${msg}</p>
  ${capacity('Quelle',o.sourceCapacity)}
  ${row('Zuletzt geprüft',stamp(r?.at))}${row('Verwendeter Stand',stamp(r?.createdAt))}
  ${r?row('Geprüft / übersprungen',r.checked+' / '+r.rejected)+row('Prüfdauer',num(r.durationMs/1000)+' s')+row('Ergebnis',E(r.code)):''}
  <p class="small muted">Bei der Ersteinrichtung kann das erste Archiv noch leer sein. Jede neue Sicherung löst eine Probe aus. Der laufende Server wird dabei nicht umgeschaltet.</p>
  <h3>Zweitkopie</h3>
  ${capacity('Zweitziel bei letzter Kopierprüfung',o.mirrorCapacity)}
  ${a?row('Neu / bereits vorhanden',a.copied+' / '+a.unchanged)+row('Leer / fehlerhaft',a.empty+' / '+a.rejected)+row('Zeitgruppen der Quelle',a.kept+' Archive')+row('Frei am Ziel',a.freeMiB===null?'Unbekannt':num(a.freeMiB/1024)+' GiB')+row('Ergebnis',E(a.code)):'<p>Für das Zweitziel einen eigenen privaten Ordner zuordnen. Anleitung im Handbuch.</p>'}
  <p class="small muted">Die Zweitkopie enthält verschlüsselte Archive ohne Schlüssel und Hinweisfotos. Bei gleichem Laufwerk können Original und Kopie gemeinsam ausfallen. Es wird nichts automatisch gelöscht.</p>
  ${o.center?'<p class="small">Mit <strong>58_Archivvorschau.cmd</strong> die letzten tatsächlich gestarteten Sicherungen prüfen. Für den Vergleich beider Ablagen das zugeordnete Zweitziel mit --target angeben. Mit <strong>62_Uebernahme.cmd</strong> Beträge und offene Vorgänge je Studio mit der Rückspielkopie vergleichen. Starter 63 zeigt eine Übung mit zwei Archivständen.</p>':''}
  <h3>Kontrollstelle</h3>${row('Prüfport',o.port||'Aus')}${row('Letzte Abfrage',stamp(o.monitor.last))}
  <p class="small muted">Eine Verbindung bestätigt die technische Abfrage. Für die Überwachung eines Rechnerausfalls die Kontrollstelle auf einem zweiten Gerät testen.</p>
 </div>`)
}
async function manage(loc,current){
 const list=await call('team.list');
 if(!current()||list.site!==loc)return;
 const existing=list.devices.map(d=>`<article class="srv-unit">
 <div><strong>${E(d.user)}</strong> ${d.app?badge("App","good"):""} · <span class="mono">${E(d.device.slice(0,12))}…</span>
 <p class="small muted">${d.active?'Bis '+date(d.until):'Abgelaufen oder gesperrt'}</p></div>
 <button class="sm" type="button" data-revoke="${E(d.id)}">Sperren</button></article>`).join('');
 const choices=list.catalog.filter(c=>!list.devices.some(d=>d.device===c.device));
 const options=choices.map(c=>`<option value="${E(c.device)}">${E(c.label)} · ${E(c.device.slice(0,12))}…</option>`).join('');
 const users=Object.keys(list.users).map(v=>`<option>${E(v)}</option>`).join('');
 const modal=dialog('Teamzugang · '+loc,`<div class="stack" id="srv-team">
 <p>Jede Freigabe gilt für ein Gerät und genau ein Konto im Ferndienst von ${E(loc)}.</p>
 ${existing||'<p class="small muted">Für diesen Standort ist noch kein Gerät eingetragen.</p>'}
 ${list.enabled?`<form id="grant-team" class="stack"><h3>Neue Freigabe</h3>
 <label>Gerät<select name="selected">${options}<option value="">Kennung eingeben</option></select></label>
 <label>SHA-256 des Gerätezertifikats<input name="device" required pattern="[0-9a-f]{64}" maxlength="64" autocomplete="off"></label>
 <p class="small muted">Vor der Freigabe alle Zeichen mit der Kennung am Teamgerät vergleichen.</p>
 <div class="fields"><label>Konto<select name="user" required><option value="">Auswählen</option>${users}</select></label>
 <label>Freigabe<select name="hours"><option value="1">1 Stunde</option><option value="8" selected>8 Stunden</option><option value="24">24 Stunden</option></select></label></div>
 <label class="check"><input type="checkbox" name="app">Mitglieder-App am Testplatz zulassen</label>
 <p class="small muted">Mit eigenem Mitgliedskonto oder Einmalcode, nur für diesen Standort.</p>
 <button class="primary" type="submit">Für ${E(loc)} freigeben</button></form>`:
 '<div class="notice warn">Für neue Freigaben muss der Server mit Teamprofil gestartet werden. Hinweise unter Teamzugang im Handbuch.</div>'}</div>`);
 const box=modal.querySelector('#srv-team'),f=box.querySelector('form');
 async function send(b,op,data){
   if(!current()||!box.isConnected||!modal.open||b.disabled)return;
   b.disabled=true;
   try{
    await call('team.'+op,{...data,request_id:uid()});
    if(current()&&box.isConnected&&modal.open){
     close();toast(op==='grant'?'Teamgerät freigegeben.':'Zugang gesperrt.');await manage(loc,current)
    }
   }catch(e){if(current())caught(e)}
   finally{b.disabled=false}
 }
 if(f){
   const el=f.elements;
   el.selected.onchange=()=>{el.device.value=el.selected.value;el.device.readOnly=!!el.selected.value};
   el.selected.onchange();
   f.onsubmit=e=>{e.preventDefault();const {device,hours,user}=form(f);
     send(f.querySelector('[type=submit]'),'grant',{device,hours:Number(hours),user,...(el.app.checked?{app:true}:{})})}
 }
 for(const b of box.querySelectorAll('[data-revoke]')){
   const {device,id}=list.devices.find(d=>d.id===b.dataset.revoke);
   b.onclick=()=>send(b,'revoke',{device,id});
 }
}
const text=(d,loc)=>{
 const healthy=d.ready&&d.enabled, last=d.lastBackup, active=d.running||d.queued;
 const due=d.pending.uncertain;
 const daily=d.daily;
 return `<header class="srv-top">
 <div><p>SHAPEMYGYM  /  LOKALER DIENST</p><h2>${healthy?'Dienst läuft':!d.ready?'Dienst prüfen':'Sicherung einrichten'}</h2>
 <small>Letzte Prüfung · ${stamp(d.checked)} Uhr</small></div>
 <div><strong>${Math.floor(d.uptime/3600)} h ${Math.floor(d.uptime/60)%60} min</strong><small>Laufzeit seit dem Start</small></div>
 <div><strong>${num(d.freeMiB/1024)} GiB</strong><small>Frei im Datenordner</small></div></header>
 ${operations(d.operations)}
 ${signals(d,loc)}
 ${Object.entries(d.failures).map(([k,v])=>`<div class="notice warn">${E(parts[k]||k)} prüfen · Support-ID ${E(v)}</div>`).join('')}
 <div class="grid two"><section class="card stack">
 <div class="row between"><h2>Standorte</h2><button class="sm" data-go="remote">Ferndienst öffnen</button></div>
 <p class="small muted">Letzter erfolgreicher Prüflauf je Studio · Berliner Zeit</p>
 ${['Nord','Sued'].map(n=>row(n,stamp(d.siteChecks[n]))).join('')}
 <p class="small muted">Die Hintergrundaufgaben laufen auch bei geschlossenem Browser. Eine Kontaktprüfung am Leser kann einen Ferndienstfall auslösen.</p></section>
 <section class="card stack"><div class="row between"><h2>Datensicherung</h2>${badge(!d.enabled?'Aus':active?'In Arbeit':d.backupStale?'Ausstehend':'Geprüft',d.enabled&&!d.backupStale?'good':'warn')}</div>
 ${d.enabled?row('Letzte Prüfung',stamp(last?.at))+row('Intervall',num(d.interval/60)+' Minuten')+
 `<p class="small muted">Verschlüsselt · Beide Studios und Testpartner. Fotos sind ausgenommen.</p>
 <button type="button" class="primary" data-srv-save ${active?'disabled':''}>${active?'Sicherung angefordert':'Jetzt sichern'}</button>`:
 '<div class="notice warn">Keine automatische Kopie. Für den Sicherungsbetrieb die Voraussetzungen im Handbuch prüfen und den Dienst mit Schlüssel starten.</div>'}</section>
 <section class="card stack"><h2>Tageslauf · ${E(loc)}</h2>
 ${row('Zuletzt ausgeführt',stamp(daily?.at))}${row('Neue Belege',daily?.issued??'–')}${row('Mahn­entwürfe',daily?.drafts??'–')}
 <p class="small muted">Kein automatischer Einzug, kein Versand.</p></section>
 <section class="card stack"><div class="row between"><h2>Zahlungen · ${E(loc)}</h2><button class="sm" data-go="finance">Finanzen öffnen</button></div>
 ${row('In Klärung',d.pending.n)}${row('Davon unklar',due)}${d.pending.n?row('Ältester Auftrag',stamp(d.pending.oldest)):''}
 <p class="small muted">${due?'Unklare Zahlungen zuerst abgleichen. Keine erneute Belastung auslösen.':'Der Dienst fragt bekannte Vorgänge regelmäßig beim Testpartner ab.'}</p></section></div>`;
};
function bind(s){
 const node=document.getElementById('srv-board'), session=token(), loc=s.ctx.site;
 const current=()=>node.isConnected&&session===token()&&loc===site();
 let saving=false,latest=s.server.operations;
 async function update(){
   if(!current())return;
   const focused=node.contains(document.activeElement)?document.activeElement:null;
   try{
     const d=await call('server.status');
     if(!current()||saving)return;
     latest=d.operations;node.innerHTML=text(d,loc);
     if(focused)Array.from(node.querySelectorAll('button')).find(b=>['go','srvSave','srvTeam','opsInfo'].some(key=>key in focused.dataset&&b.dataset[key]===focused.dataset[key]))?.focus({preventScroll:true});
   }catch(e){if(current()){node.innerHTML='<div class="notice warn">Dienst nicht erreichbar. Bitte aktualisieren.</div>';caught(e)}return}
   finally{if(current())setTimeout(update,5000)}
 }
 node.onclick=async e=>{
   if(e.target.closest('[data-ops-info]')&&current()&&latest){details(latest);return}
   if(e.target.closest('[data-srv-team]')&&current()){try{await manage(loc,current)}catch(err){caught(err)}return}
   const b=e.target.closest('[data-srv-save]');
   if(!b||saving||!current())return;
   b.disabled=saving=true;
   try{
     await call('server.backup',{request_id:Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')});
     if(current()){b.textContent='Sicherung angefordert';toast('Sicherung vorgemerkt. Der Status aktualisiert sich automatisch.')}
   }catch(e){if(current()){caught(e);b.disabled=false}}
   finally{saving=false}
 };
 setTimeout(update,5000);
}
window.modules.server={render:s=>`<div id="srv-board" class="stack">${text(s.server,s.ctx.site)}</div>`,bind};
})();
