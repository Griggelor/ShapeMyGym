/* Virtueller Eingang, lokale Firmenfitness und ausdrücklich gewählter EGYM-Testserver. */
(() => {
  "use strict";
  const {esc, money, badge, toast, call, refresh, download, dialog, close} = window.ui;
  const front = s => ["service","admin"].includes(s.ctx.role);
  const sandbox = s => s.partnerProfile?.mode==="sandbox";
  const mayScan = s => !sandbox(s)||front(s);
  function blocked(s,c){
    if(!s.partnerProfile||!c)return "";
    if(c.kind==="epassi"&&!s.partnerProfile.aggregator)return "Epassi / Hansefit ist hier gesperrt. Die technische Partnerschnittstelle für dieses Studio ist noch offen. Das dreiteilige Labor kann die Abläufe lokal simulieren.";
    if(c.kind==="wellpass"&&!s.partnerProfile.wellpass)return "Wellpass ist für dieses Profil an diesem Standort nicht eingerichtet.";
    return "";
  }
  const billing = s => ["finance","admin"].includes(s.ctx.role);
  const time = iso => new Date(iso).toLocaleString("de-DE",{timeZone:"Europe/Berlin",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"});
  const partner = k => ({wellpass:"Wellpass",epassi:"Epassi"})[k] || "Privat";
  const move = d => ({opened:"geöffnet",open_alarm:"Offenalarm",no_contact:"Kontakt fehlt",stuck:"geschlossen",none:"kein Impuls"})[d];
  const state = d => d==="granted"?badge("Freigabe","good"):d==="unclear"?badge("Unklar","warn"):badge("Abgelehnt","bad");
  const names = (s,id) => (s.members||[]).find(m=>m.id===id)?.name || (id?"Mitglied #"+id:"–");
  const stat = (title,n,t) => `<div class="stat"><span>${esc(title)}</span><strong>${esc(n)}</strong><small>${esc(t)}</small></div>`;
  const msg = (line,warn=false) => `<div class="notice${warn?" warn":""}">${esc(line)}</div>`;
  const columns="standort;partner;monat;besuche;ausgeschlossen;gutgeschrieben;satz_cent;gutschrift_cent;auszahlung_cent";
  const sample=s=>columns+"\r\n"+s.ctx.site+";wellpass;2026-11;87;2;85;500;42500;42500\r\n";
  const title = (s,c) => `#${c.id} · ${s.ctx.role==="member"?"":names(s,c.member_id)+" · "}${c.tariff_name}`;
  function options(s){
    const rank=c=>(c.valid&&c.paid?0:2)+(c.kind==="monthly"?0:1);
    return (s.contracts||[]).filter(c=>c.status!=="revoked").sort((a,b)=>
      rank(a)-rank(b)||a.id-b.id).map(c=>
      `<option value="${esc(c.id)}">${esc(title(s,c))}</option>`).join("");
  }
  function chooser(s){
    const choices=options(s);
    return `<section class="card stack"><h2>${s.ctx.role==="member"?"Mein Zutritt":"Zutrittsrecht wählen"}</h2>
      ${choices?`<label>Vertrag<select id="acc-contract">${choices}</select></label><div id="acc-network" class="stack"></div>
        <div class="row"><button id="acc-issue" class="primary">QR-Code anzeigen</button><small class="muted">60 Sekunden · einmalig</small></div>`:
        '<p class="muted">Kein Vertrag vorhanden.</p>'}
      <p class="small muted">${sandbox(s)?"Verwende ausschließlich freigegebene Testdaten. Nur Studioleitung und Service können den Testleser bedienen.":"Für Firmenfitness zuerst das Testkonto verknüpfen und den App-Check-in nachbilden. Private Karten werden dabei nicht belastet."}</p></section>`;
  }
  function wellpass(s,c,a){
    if(c.kind!=="wellpass"||!s.partnerProfile?.wellpass||!front(s))return "";
    if(!a.linked)return `<details><summary>Konto schon beim Partner angelegt?</summary>
       <p class="small muted">Bei einem abgebrochenen Verknüpfungsversuch das bestehende Testkonto anhand der Mitgliedsnummer prüfen. Dies legt kein neues Konto an.</p>
       <button id="acc-recover">Zuordnung prüfen</button></details>`;
    return `<details class="stack" id="acc-wp"><summary>Wellpass-Konto und Testkarte</summary>
      <div class="stack"><div class="row"><button id="acc-lookup">Kontostatus abrufen</button><button id="acc-ends">Leistungsenden suchen</button></div>
        <div id="acc-result" aria-live="polite"></div>
        <div id="acc-write" hidden><div class="fields">
          <label>Kartentyp<select id="acc-format"><option>MIFARE</option><option>HITAG1</option><option>LEGIC</option></select></label>
          <label>Testkennung<input id="acc-rfid" autocomplete="off" placeholder="0x1234" maxlength="130"></label>
        </div><button id="acc-assign">Testkarte zuordnen</button></div>
        ${sandbox(s)?"":`<label>Leistungsstatus simulieren<select id="acc-benefit">
          <option value="active">Aktiv</option><option value="ending">Endet in 14 Tagen</option>
          <option value="expired">Gestern abgelaufen</option><option value="future">Erst ab morgen</option>
          <option value="network">Studio außerhalb des Netzwerks</option><option value="plus1">Netzwerk für Plus 1 fehlt</option>
        </select></label><div><button id="acc-apply">Testfall übernehmen</button></div>`}
      </div></details>`;
  }
  function bindWellpass(s,contract_id,sync){
    const confirmTest=label=>!sandbox(s)||confirm(label+" · "+s.ctx.site+" über den externen EGYM-Testserver? Nur freigegebene Testdaten verwenden.");
    const result=by("result"), write=by("write");
    async function read(op,params){
      write.hidden=true;result.innerHTML=msg("Konto wird geprüft …");
      try{
        const r=await call("access."+op,{contract_id,...params});
        result.innerHTML=msg("Leistungsbeginn "+(r.start||"offen")+" · Ende "+(r.end||"offen")+" · Testkarten "+r.rfidCount);
        write.hidden=r.rfidCount!==0;
      }catch(err){
        result.innerHTML=msg("Konto konnte nicht bestätigt werden.",true);throw err;
      }
    }
    listen("lookup",()=>confirmTest("Konto zu Vertrag #"+contract_id+" abrufen")&&read("wpLookup",{}));
    listen("apply",()=>read("wpBenefit",{scenario:by("benefit").value}));
    listen("assign",async()=>{
      const f=by("rfid"),rfid=f.value.trim(),tagFormat=by("format").value;
      if(!/^0x(?:[0-9a-fA-F]{2}){1,64}$/.test(rfid))return toast("Testkennung mit 0x und Hexadezimalziffern eingeben.",true);
      if(!confirm("Neue "+tagFormat+"-Testkarte für Vertrag #"+contract_id+" in "+s.ctx.site+(sandbox(s)?" beim externen EGYM-Testserver":" beim lokalen Testdienst")+" speichern? Bestehende Karten bleiben unverändert."))return;
      f.value="";await read("wpRfid",{rfid,tagFormat});
    });
    listen("recover",async()=>{
      const d={contract_id};
      if(sandbox(s)){
        for(const el of by("profile").querySelectorAll("input:not(#acc-proof),select")){
          if(!el.reportValidity())return;
          d[el.name]=el.value.trim();
        }
        by("proof").value="";
      }
      if(!confirm("Vorhandenes Testkonto für Vertrag #"+contract_id+" in "+s.ctx.site+(sandbox(s)?" über EGYM":" lokal")+" prüfen und bei Übereinstimmung verknüpfen?"))return;
      await call("access.wpRecover",d);await sync();toast("Zuordnung wiederhergestellt.");
    });
    listen("ends",()=>{
      const start=s.today, end=new Date(Date.parse(start+"T12:00:00Z")+21*86400000).toISOString().slice(0,10);
      dialog("Auslaufende Wellpass-Mitgliedschaften",`<div class="stack">
        <p>Zeitraum in Berlin für ${esc(s.ctx.site)} wählen. Verträge im Studio bleiben unverändert.</p>
        <div class="fields"><label>Von<input type="date" id="acc-from" required value="${esc(start)}"></label>
        <label>Bis<input type="date" id="acc-to" required value="${end}"></label></div>
        <button id="acc-search" class="primary">Enddaten abrufen</button><div id="acc-expiring" aria-live="polite"></div></div>`);
      listen("search",async()=>{
        const box=by("expiring");
        box.textContent="";
        if(!confirmTest("Enddaten abrufen"))return;
        const r=await call("access.wpExpiring",{endDateFrom:by("from").value,endDateTo:by("to").value});
        box.innerHTML=msg(r.contracts.length+" zugeordnet · "+r.unmatched+" ohne Zuordnung")+
          r.contracts.map(x=>`<p>Vertrag #${esc(x.contract_id)} · ${esc(x.end)}</p>`).join("");
      });
    });
  }
  async function kapriProbe(s){
    const r=await call("access.kapriProbe");
    dialog("Kapri Online · "+s.ctx.site,`<div class="stack">
       <div class="row">${badge(r.passed?"Bestanden":"Prüfen",r.passed?"good":"warn")}<strong>${r.messages} lokale HTTP-Nachrichten</strong></div>
       <p class="small muted">Isolierter virtueller Leser. Der Studiobestand und die reale Tür bleiben unverändert.</p>
       ${r.checks.map(x=>`<div class="row between"><span>${esc(x.name)}<br><small class="muted">${esc(x.detail)}</small></span>${badge(x.passed?"OK":"Fehler",x.passed?"good":"bad")}</div>`).join("")}</div>`);
  }
  function showNetwork(s,id){
    const c=s.contracts.find(c=>c.id===Number(id));
    const a=s.access.networks.find(x=>x.contract_id===c?.id);
    if(!c) return "";
    const detail=`<div class="row"><span class="small muted">${esc(c.open_from)} bis ${esc(c.open_to)} Uhr · ${c.visits>=0?esc(c.visits)+" Besuche übrig":"ohne Besuchslimit"}</span>
      ${!c.valid?badge("Heute nicht gültig","warn"):!c.paid?badge("Erstzahlung offen","warn"):""}</div>`;
    const reason=blocked(s,c);
    if(reason)return detail+msg(reason,true);
    if(!a)return detail;
    if(sandbox(s)){
      const header=detail+`<div class="row">${badge("Wellpass · EGYM-Testserver")}${badge(a.linked?"Verknüpft":"Erstbesuch",a.linked?"good":"warn")}</div>`;
      if(a.linked)return header+msg("Für den App-Check-in die externe Wellpass-Testapp verwenden. Beim Scan kann EGYM einen Besuch im Testkonto erfassen.");
      if(!front(s))return header+msg("Für die Verknüpfung des Testkontos bitte die Studioleitung oder den Service ansprechen.");
      return header+`<div class="stack" id="acc-profile">
        <p class="small muted">Nur erfundene Kontodaten verwenden, die für den EGYM-Testserver freigegeben sind.</p>
        <div class="fields">
          <label>Testvorname<input id="acc-first" name="firstName" required maxlength="80" autocomplete="off"></label>
          <label>Testnachname<input id="acc-last" name="lastName" required maxlength="80" autocomplete="off"></label>
          <label class="full">Test-E-Mail<input id="acc-email" name="email" type="email" required maxlength="240" autocomplete="off" spellcheck="false"></label>
          <label>Geschlecht im Testkonto<select id="acc-gender" name="gender" required>
            <option value="">Bitte wählen</option><option value="FEMALE">Weiblich</option><option value="MALE">Männlich</option><option value="NON_BINARY">Nichtbinär</option>
          </select></label>
          <label>Test-TAN · 9 Ziffern<input type="password" id="acc-proof" name="code" inputmode="numeric" pattern="[0-9]{9}" required maxlength="9" autocomplete="off"></label>
        </div>
        <div><button id="acc-link" class="primary">Mit EGYM-Testserver verknüpfen</button></div></div>`;
    }
    const wp=c.kind==="wellpass", active=a.valid_until*1000>Date.now();
    return `<div class="stack">${detail}<div class="row">${badge(partner(c.kind))}${badge(a.linked?"Verknüpft":"Erstbesuch",a.linked?"good":"warn")}</div>
      ${!wp&&s.partnerProfile?.aggregator?msg("Epassi / Hansefit als Testfall über das Magicline-Format. Die Prüfung bleibt lokal."):""}
      ${a.linked?`<div class="row"><button id="acc-checkin">App-Check-in simulieren</button>
        ${active?badge("Gültig bis "+time(a.valid_until*1000),"good"):badge("Check-in fehlt","warn")}</div>`:
        `<label>${wp?"Test-TAN 123456789":"Testnachweis TEST-EP"}<input id="acc-proof" maxlength="12" autocomplete="off" placeholder="Nur den Testwert verwenden"></label>
          <div><button id="acc-link">Testkonto verknüpfen</button></div>`}
      </div>`;
  }
  function log(s,short=false){
    const data=short?s.access.events.slice(0,5):s.access.events;
    return `<section class="card stack"><div class="row between"><h2>${short?"Letzte Einlassversuche":"Leserprotokoll"}</h2><button class="sm" id="acc-refresh">Aktualisieren</button></div>
      ${!data.length?'<p class="muted">Keine Scans an diesem Standort.</p>':`<div class="table-wrap"><table><thead><tr><th>Vorgang</th><th>Zeit · Berlin</th>
      ${front(s)?"<th>Mitglied</th>":""}<th>Prüfung</th><th>Türkontakt</th></tr></thead><tbody>${data.map(e=>
      `<tr><td>#${esc(e.id)}<br><small>${esc(e.reader)}</small></td><td>${esc(time(e.created))}</td>
        ${front(s)?`<td>${e.member_id?`<button class="ghost sm" data-member="${esc(e.member_id)}">${esc(names(s,e.member_id))}</button>`:"–"}<br><small>${esc(e.kind?partner(e.kind):"")}</small></td>`:""}
        <td>${state(e.decision)}<br><small>${esc(e.reason)}</small>
          ${e.decision==="unclear"&&e.first_visit!=null?"<br><small>Partnerregistrierung bestätigt</small>":""}</td>
        <td>${esc(move(e.door))}<br>${e.pending?badge("Prüfen","warn"):e.resolution==="used"?
          badge("Besuch bestätigt","good"):e.resolution==="failed"?badge("Kein Besuch","neutral"):""}</td></tr>`).join("")}</tbody></table></div>`}
      </section>`;
  }
  function portal(s){
    return `<div class="stack">${chooser(s)}${log(s,true)}</div>`;
  }
  function reader(s){
    if(!mayScan(s))return msg("Nur Studioleitung und Service dürfen im externen Testprofil einen Scan auslösen.");
    const cases={normal:"Normalbetrieb",offline:"Netzausfall",stuck:"Tür bleibt geschlossen",no_contact:"Keine Rückmeldung",open_alarm:"Offenalarm",
      lost:"Partner antwortet nicht",late:"Partner antwortet zu spät",malformed:"Unklare Partnerantwort",denied:"Partner lehnt ab",wrong_site:"Anderer Standort",wrong_account:"Fremdes Partnerkonto",wrong_net:"Falsches Netzwerk"};
    return `<section class="card stack"><h2>Virtueller QR-Leser</h2>
      ${sandbox(s)&&s.partnerProfile.wellpass?msg("Bei einer Freigabe über Wellpass kann EGYM einen Testbesuch erfassen. Die Tür bleibt virtuell.",true):""}
      <div class="fields"><label>Leser<select id="acc-reader"><option>Eingang</option><option>Zweitleser</option></select></label>
      ${s.partnerProfile?"":`<label>Testfall<select id="acc-scenario">${Object.entries(cases).map(([v,n])=>`<option value="${v}">${n}</option>`).join("")}</select></label>`}
      ${!s.partnerProfile&&front(s)?'<label class="full">Tarifzeit simulieren · leer für Echtzeit<input type="time" id="acc-clock"></label>':""}</div>
      <form class="stack" id="acc-manual"><label>QR-Inhalt vom Scanner<input name="code" autocomplete="off" required maxlength="32" spellcheck="false" placeholder="SMG-…"></label>
      <div class="row"><button class="primary">Einlesen</button><button type="button" class="sm" id="acc-camera">Kamera</button>
      <button type="button" class="ghost sm" id="acc-kapri">Kapri-JSON</button></div></form></section>`;
  }
  function pending(s){
    return s.access.pending.length?`<section class="card stack"><h2>Offene Zutrittsfälle</h2>
      ${msg("Bis zur Klärung bleibt der nächste Versuch für dieses Mitglied gesperrt. Kein verspäteter Türimpuls.")}
      ${s.access.pending.map(e=>`<div class="row between"><span>#${esc(e.id)} · ${esc(names(s,e.member_id))} · ${esc(e.reason)}</span><button data-acc-case="${e.id}">Prüfen</button></div>`).join("")}</section>`:"";
  }
  function partners(s){
    const rs=s.access.reports;
    const open=rs.filter(r=>r.status==="open");
    const fmt = r => r.pendingVisits?badge("Vorläufig · "+r.pendingVisits+" offen","warn"):
      r.status==="open"?badge("Prüfen","warn"):(r.amendments||[]).some(a=>!a.reviewed)?
      badge("Nachtrag prüfen","warn"):r.status==="resolved"?badge("Geklärt","good"):badge("Stimmt","good");
    const notes = r => (r.amendments||[]).map(a=>`<div class="stack">
      <small>Besuch #${esc(a.event)} nachträglich bestätigt · ${esc(time(a.at))}</small>
      ${a.reviewed?badge("Nachtrag geprüft","good"):billing(s)?
        `<button class="sm" data-acc-settle="${r.id}" data-acc-event="${esc(a.event)}">Nachtrag prüfen</button>`:""}</div>`).join("");
    return `<div class="stack"><div class="grid three">${stat("Monatsberichte",rs.length,s.ctx.site)}
      ${stat("Abweichende Berichte",open.length,"Noch ungeklärt")}${stat("Offene Einheiten",s.access.summary.difference,"Absolute Abweichungen")}</div>
      <section class="card stack"><div class="row between"><h2>Gutschriften je Netzwerk</h2>${billing(s)?`<div class="row"><button id="acc-download">CSV exportieren</button><button class="primary" id="acc-import">Berichte importieren</button></div>`:""}</div>
      ${msg("Die Abrechnung basiert auf den importierten Berichten. Eine Differenz ist ein Partnerfall und löst keine Mahnung an das Mitglied aus.")}
      ${rs.length?`<div class="table-wrap"><table><thead><tr><th>Partner</th><th>Erwartet</th><th>Gutgeschrieben</th><th>Differenz</th>
      ${billing(s)?"<th>Gutschrift</th><th>Auszahlung</th>":""}<th>Status</th></tr></thead><tbody>
      ${rs.map(r=>`<tr><td>${esc(partner(r.partner))}<br><small>${esc(r.period)} · #${r.id}</small></td><td>${r.expected}<br><small>${r.visits} − ${r.excluded}</small></td>
      <td>${r.credited}</td><td>${r.difference}</td>${billing(s)?`<td>${money(r.credit)}<br><small>Soll ${money(r.unit*r.credited)}</small></td><td>${money(r.payout)}</td>`:""}
      <td>${fmt(r)}${r.resolution?`<br><small>${esc(r.resolution)}</small>`:""}${r.status==="open"&&billing(s)?`<button class="sm" data-acc-settle="${r.id}">Klären</button>`:""}${notes(r)}</td></tr>`).join("")}</tbody></table></div>`:"<p>Noch keine Berichte.</p>"}</section>
      <section class="card stack"><h2>Lokale Zutritte zum Vergleich</h2>
      <p class="muted">Besuche umfassen auch manuelle Bestätigungen. Diese ändern weder das Türsignal noch die Vergütung.</p>
      ${s.access.visits.length?s.access.visits.map(v=>`<div class="row between"><strong>${esc(partner(v.partner))} · ${esc(v.period)}</strong><span>${v.approved} ${v.approved===1?"Freigabe":"Freigaben"} · ${v.moved} ${v.moved===1?"Öffnung":"Öffnungen"}${Number.isInteger(v.visits)?" · "+v.visits+(v.visits===1?" Besuch":" Besuche"):""}</span></div>`).join(""):"<p>Keine bestätigten Partnerzutritte.</p>"}</section></div>`;
  }
  function render(s){
    if(s.page==="partners") return partners(s);
    const a=s.access.summary;
    return `<div class="stack"><div class="grid three">${stat("Scans heute",a.scans,s.ctx.site)}
      ${stat("Freigegeben",a.scans-a.denied,"Virtueller Einlass")}${stat("Ohne Freigabe",a.denied,"Abgelehnt oder unklar")}</div>
      ${s.partnerProfile?"":msg("Virtueller Eingang. Der QR-Code lässt sich scannen. Keine reale Türöffnung und kein externer Check-in.")}
      ${front(s)?`<div class="grid two">${chooser(s)}${reader(s)}</div>`:reader(s)}
      ${s.ctx.role==="admin"||s.ctx.role==="tech"?`<section class="card"><div class="row between"><div><h2>Kapri Online</h2><p class="muted small">Lesegerät, Kontakte und Zeit mit einem virtuellen Terminal testen.</p></div><button id="acc-kapri-probe">Kapri-Prüfstand</button></div></section>`:""}
      ${pending(s)}${log(s)}</div>`;
  }
  const {matrix}=window.modules.access;
  const by = id => document.getElementById("acc-"+id);
  function listen(id,fn){ const el=by(id); if(el)el.onclick=async ev=>{ev.preventDefault();el.disabled=true;try{await fn(ev)}catch(err){ui.caught(err)}finally{el.disabled=false}} }
  function args(s){
    const reader=by("reader")?.value||"Eingang";
    if(s.partnerProfile)return {reader};
    return {reader,scenario:by("scenario")?.value||"normal",clock:by("clock")?.value||""};
  }
  function denialHelp(s,reason){
    if(reason.includes("Code"))return "Bitte den Standort prüfen und einen neuen QR-Code anzeigen.";
    if(reason.includes("Check-in"))return sandbox(s)?"In der externen Wellpass-Testapp einchecken. Danach einen neuen QR-Code anzeigen.":"Zuerst den App-Check-in simulieren. Danach einen neuen QR-Code anzeigen.";
    if(reason.includes("Doppelscan"))return "Offene Zutrittsfälle prüfen. Nach einer Freigabe mindestens zehn Sekunden warten.";
    if(reason.includes("Erstzahlung"))return "Den ersten Beleg unter Finanzen prüfen.";
    if(reason.includes("Zeitfenster")||reason.includes("Tarifzeit"))return "Die im Vertrag angegebenen Zutrittszeiten prüfen.";
    return "Bitte Vertragsstatus und Zutrittsprotokoll mit dem Studioteam prüfen.";
  }
  let scanNumber=0,cameraNumber=0;
  function readerView(s){
    const stamp=ui.viewStamp(),session=ui.token(),site=s.ctx.site;
    const view=document.getElementById("view"),page=view?.dataset.page;
    const reader=by("reader"),contract=by("contract"),test=args(s),choice=contract?.value;
    const active=()=>session===ui.token()&&site===ui.site()&&
      document.getElementById("view")?.dataset.page===page;
    const same=()=>{
      const current=args(s);
      return active()&&view===document.getElementById("view")&&reader===by("reader")&&
        test.reader===current.reader&&test.scenario===current.scenario&&test.clock===current.clock&&
        choice===by("contract")?.value;
    };
    return {stamp,active,same,test,choice,valid:()=>ui.viewStamp()===stamp&&same()};
  }
  async function check(s,payload,op="scan",replay=null){
    const origin=readerView(s),number=++scanNumber;
    if(!mayScan(s)||!origin.valid())return;
    if(sandbox(s)&&s.partnerProfile.wellpass&&!confirm("Testcode in "+s.ctx.site+" prüfen? Bei einem Wellpass-Vertrag wird der EGYM-Testserver angesprochen. Ein erfolgreicher Zutritt kann dort einen Testbesuch auslösen.")){
      if(by("video"))close();
      return;
    }
    const modal=()=>document.querySelector("#modal[open] .modal-inner"),source=modal();
    const valid=()=>number===scanNumber&&origin.valid()&&modal()===source;
    const test=replay||origin.test,r=await call("access."+op,{...test,...payload},valid);
    if(!valid())return;
    if(source)close();
    const redraw=()=>number===scanNumber&&origin.same()&&!modal();
    if(!await window.fitRefresh(redraw)||ui.viewStamp()!==origin.stamp+1||!origin.active()||
       number!==scanNumber||modal())return;
    for(const field of ["reader","scenario","clock"]){
      if(by(field)&&test[field]!==undefined)by(field).value=test[field];
    }
    if(origin.choice&&by("contract")){by("contract").value=origin.choice;by("contract").onchange()}
    const reader=ui.readerAt(r.id)||r.reader||(op==="scan"?test.reader:"im Protokoll prüfen");
    const scenario=by("scenario")?.selectedOptions?.[0]?.textContent;
    dialog("Einlassprüfung",`<div class="stack"><div class="row">${state(r.decision)}<span>Vorgang #${r.id}</span></div>
      <p>Standort ${esc(s.ctx.site)} · Leser ${esc(reader)}${scenario?" · "+esc(scenario):""}</p>
      <h2>${esc(r.reason)}</h2>${test.clock?msg("Tarifzeit im Test "+test.clock+" Uhr"):""}<p>Türkontakt · ${esc(move(r.door))}</p>
      ${r.pending?msg("Den Vorgang unter „Offene Zutrittsfälle“ prüfen und erst nach Abgleich einen neuen Versuch starten.",true):""}
      ${r.decision==="denied"&&!r.pending?msg(denialHelp(s,r.reason),true):""}
      ${r.ref?`<p class="small">${esc(ui.support(r))}</p>`:""}
      <p class="small muted">Simulation ohne Wirkung auf eine reale Tür.</p>
      <div class="row"><button class="primary" data-close>Fertig</button>${payload.token&&!sandbox(s)?'<button id="acc-replay">Doppelscan testen</button>':""}</div></div>`);
    listen("replay",()=>check(s,payload,op,test));
  }
  async function camera(s){
    if(!window.BarcodeDetector || !navigator.mediaDevices?.getUserMedia){
      ui.browserIssue("CAMERA","Dieser Browser unterstützt keine QR-Kamera. Bitte Code einfügen oder USB-Leser nutzen.");return;
    }
    const origin=readerView(s),number=++cameraNumber;
    if(!origin.valid())return;
    const detector=new BarcodeDetector({formats:["qr_code"]});
    const modal=dialog("Testcode scannen",'<video id="acc-video" muted playsinline style="width:100%"></video><p class="muted">Nur SMG-Testcodes werden ausgewertet.</p>');
    const video=by("video");
    const active=()=>cameraNumber===number&&modal.open&&video===by("video")&&origin.valid();
    let media;
    const stop=()=>{
      if(!media)return;
      media.getTracks().forEach(t=>t.stop());
      video.srcObject=null;media=null;
    };
    // Ein vorheriger Dialog kann sein close-Ereignis erst nach dem Öffnen
    // dieses Fensters verschicken. Nur die eigene Aufnahme beenden.
    const closed=()=>{if(!active())stop()};
    modal.addEventListener("close",closed);
    try{
      media=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}}});
      if(!active())return;
      video.srcObject=media;
      await video.play();
      while(active()){
        const found=await detector.detect(video);
        if(!active())break;
        const qr=found.find(x=>/^SMG-[A-Z2-7]{26}$/.test(x.rawValue));
        if(qr){stop();return check(s,{token:qr.rawValue})}
        await new Promise(resolve=>setTimeout(resolve,220));
      }
    }catch(error){
      if(!active())return;
      close();
      if(["NotFoundError","NotAllowedError","NotReadableError"].includes(error.name)){
        return ui.browserIssue("CAMERA","Keine Kamera verfügbar oder freigegeben. Bitte Code einfügen oder USB-Leser nutzen.");
      }
      throw error;
    }finally{modal.removeEventListener("close",closed);stop()}
  }
  function importDialog(s){
    dialog("Monatsberichte importieren",`<div class="stack">
      <p class="muted">Kanonische UTF-8-CSV mit Semikolon. Beide Netzwerke mit „epassi“ oder „wellpass“ angeben. Beträge in Cent. Keine Mitgliedsdaten hochladen.</p>
      <div class="row"><button id="acc-template">Vorlage</button><button id="acc-example">Beispieldaten einsetzen</button></div>
      <label>Datei auswählen<input type="file" id="acc-file" accept=".csv,text/csv"></label>
      <label>CSV-Inhalt<textarea id="acc-content" rows="6"></textarea></label>
      <div class="row"><button id="acc-preview">Vorschau</button><button class="primary" id="acc-submit" disabled>Übernehmen</button></div>
      <p id="acc-preview-note"></p></div>`);
    const content=by("content"), button=by("submit"), note=by("preview-note");
    let checked=null;
    const reset=()=>{checked=null;button.disabled=true;note.textContent=""};
    content.oninput=reset;
    listen("template",()=>download("Partner-Vorlage.csv",sample(s)));
    listen("example",()=>{content.value=sample(s);reset()});
    by("file").onchange=async e=>{
      const f=e.target.files[0];if(!f)return;
      reset();content.value="";const text=await ui.readCSV(e.target,150000);
      if(text!==null&&e.target.files[0]===f)content.value=text;
    };
    listen("preview",async()=>{
      reset();const csv=content.value;
      const r=await call("access.preview",{csv});
      if(content.value!==csv)return;
      checked=csv;button.disabled=r.new===0;
      note.textContent=`${r.new} neue Berichte · ${r.duplicates} bereits gespeichert`;
    });
    listen("submit",async()=>{
      if(content.value!==checked)return;
      const r=await call("access.import",{csv:checked});
      close();await refresh();toast(r.new+(r.new===1?" Bericht übernommen.":" Berichte übernommen."));
    });
  }
  function bind(s){
    const select=by("contract");
    const chosen=()=>Number(select.value);
    const sync=async()=>{
      const c=chosen();await refresh();
      if(by("contract")){by("contract").value=String(c);by("contract").onchange()}
    };
    if(select){
      select.onchange=()=>{
        const current=s.contracts.find(c=>c.id===chosen());
        const membership=s.access.networks.find(x=>x.contract_id===current?.id);
        by("network").innerHTML=showNetwork(s,chosen())+(membership?wellpass(s,current,membership):"");
        if(membership)bindWellpass(s,chosen(),sync);
        by("issue").disabled=Boolean(blocked(s,current))||
          Boolean(s.partnerProfile&&["wellpass","epassi"].includes(current?.kind)&&!s.access.networks.some(x=>x.contract_id===current.id&&x.linked));
        listen("link",async()=>{
          const contract_id=chosen();
          if(sandbox(s)){
            if(!front(s)||!by("profile"))return;
            for(const control of by("profile").querySelectorAll("input,select")){
              if(!control.reportValidity())return;
            }
            if(!confirm("Vertrag #"+contract_id+" in "+s.ctx.site+" mit dem EGYM-Testserver verknüpfen? Testname, E-Mail, Geschlecht, Mitgliedskennung, Vertragsbeginn und Test-TAN werden extern übertragen. Ich bestätige, dass alle Angaben synthetische, freigegebene Testdaten sind."))return;
            const data={contract_id,firstName:by("first").value.trim(),lastName:by("last").value.trim(),
              email:by("email").value.trim(),gender:by("gender").value,code:by("proof").value};
            by("proof").value="";
            await call("access.link",data);
          }else{
            await call("access.link",{contract_id,code:by("proof").value});
          }
          await sync();toast("Testkonto verknüpft.");
        });
        listen("checkin",async()=>{
          await call("access.checkin",{contract_id:chosen()});await sync();toast("App-Check-in simuliert.");
        });
      };
      select.onchange();
      listen("issue",async()=>{
        const contract_id=chosen(),r=await call("access.issue",{contract_id});
        const modal=dialog("Testcode · "+s.ctx.site,`<div class="stack">
          <div class="row between"><strong>Vertrag #${contract_id}</strong><span id="acc-left"></span></div>
          <div id="acc-code" style="text-align:center">${matrix(r.qr)}</div>
          <label>Für den virtuellen Leser<input id="acc-token" class="mono" readonly value="${esc(r.token)}"></label>
          <div class="row">${mayScan(s)?'<button id="acc-active" class="primary">Jetzt testen</button>':""}<button id="acc-copy">Kopieren</button></div>
          <p class="small muted">Ein erfolgreicher Test kann ein Kartenrecht im Testbestand verbrauchen. Keine reale Türöffnung.</p>
          ${args(s).clock?msg("Simulierte Tarifzeit "+args(s).clock+" Uhr"):""}</div>`);
        const until=Date.now()+1000*r.ttl;
        const tick=()=>{
          if(!modal.open||!by("left")){clearInterval(timer);return}
          const left=Math.max(0,Math.ceil((until-Date.now())/1000));
          by("left").textContent=left?left+" s verbleibend":"Abgelaufen";
          if(!left){by("code").innerHTML="";by("token").value="";if(by("active"))by("active").disabled=true;by("copy").disabled=true;clearInterval(timer)}
        };
        const timer=setInterval(tick,250);
        modal.addEventListener("close",()=>clearInterval(timer),{once:true});
        tick();
        listen("active",()=>check(s,{token:r.token}));
        listen("copy",async()=>{
          by("token").select();
          if(navigator.clipboard){await navigator.clipboard.writeText(r.token);toast("Testcode kopiert.")}
          else toast("Markierten Code mit Strg+C kopieren.");
        });
      });
    }
    listen("refresh",()=>refresh());
    if(by("manual"))by("manual").onsubmit=async ev=>{
      ev.preventDefault();const button=ev.currentTarget.querySelector(".primary");
      button.disabled=true;try{await check(s,{token:by("manual").elements.code.value.trim()})}catch(err){ui.caught(err)}finally{button.disabled=false}
    };
    listen("kapri-probe",()=>kapriProbe(s));
    listen("camera",()=>camera(s));
    listen("kapri",()=>{
      const code=by("manual").elements.code.value.trim();
      dialog("Kapri-Ereignis simulieren",`<div class="stack"><p>Nur synthetische Nachrichten eingeben. Keine echten Gerätekennungen oder Schlüssel verwenden.</p>
          <label>Testnachricht<textarea id="acc-kapri-input" rows="10"></textarea></label>
          <div><button id="acc-kapri-send" class="primary">Überprüfen</button></div></div>`);
      const number=args(s).reader==="Eingang"?1:2;
      const sEUI64="020000000000"+(s.ctx.site==="Nord"?"01":"02")+"0"+number;
      const sToken="nur-test-"+s.ctx.site+"-"+number;
      by("kapri-input").value=JSON.stringify({msgType:"on_uart_receive",msgArg:{sEUI64,sPosition:"main",sToken,sData:code||"SMG-…"}},null,2);
      listen("kapri-send",()=>check(s,{raw:by("kapri-input").value},"kapri"));
    });
    document.querySelectorAll("[data-acc-case]").forEach(b=>b.onclick=()=>{
      const e=s.access.pending.find(x=>x.id===Number(b.dataset.accCase));
      dialog("Vorgang #"+e.id,`<div class="stack"><p>${esc(e.reason)}</p>
        ${e.called?msg("Bestätige den tatsächlichen Besuch vor Ort. Eine Registrierung beim Partner allein zählt nicht als Besuch."):""}
        ${msg("Nur nach Abgleich entscheiden. Bei nachgewiesenem Fehlschlag wird ein verbrauchtes Kartenrecht einmalig zurückgegeben.",true)}
        <div class="row"><button id="acc-used">${e.door==="open_alarm"?"Türschluss bestätigt":"Besuch bestätigt"}</button>
        ${e.door!=="open_alarm"?'<button id="acc-failed">Kein Besuch</button>':""}</div></div>`);
      for(const resolution of ["used","failed"])listen(resolution,async()=>{
        await call("access.resolve",{id:e.id,resolution});close();await refresh();toast("Vorgang geklärt.");
      });
    });
    listen("import",()=>importDialog(s));
    listen("download",()=>{
      const csv=s.access.reports.map(r=>[r.site,r.partner,r.period,r.visits,r.excluded,r.credited,r.unit,r.credit,r.payout].join(";"));
      download("Abgleich-"+s.ctx.site+".csv",[columns,...csv].join("\r\n")+"\r\n");
    });
    document.querySelectorAll("[data-acc-settle]").forEach(b=>b.onclick=()=>{
      const id=Number(b.dataset.accSettle),event=Number(b.dataset.accEvent);
      dialog(event?"Nachtrag zu Besuch #"+event:"Partnerfall #"+id,`<div class="stack"><p>Der Abgleich dokumentiert das Ergebnis. Die importierten Zahlen bleiben unverändert.</p>
        <label>Ergebnis<select id="acc-reason"><option>Nachzahlung gebucht</option><option>Differenz bestätigt</option><option>Manuell abgeglichen</option></select></label>
        <div><button class="primary" id="acc-resolved">Als geklärt markieren</button></div></div>`);
      listen("resolved",async()=>{
        await call("access.settle",{id,...(event?{event}:{}),reason:by("reason").value});close();await refresh();toast(event?"Nachtrag geprüft.":"Fall abgeschlossen.");
      });
    });
  }
  window.modules.access={render,portal,bind,matrix};
})();
