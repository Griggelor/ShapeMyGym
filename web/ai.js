(() => {
  "use strict";
  const {esc, money, badge, toast, call, refresh, dialog} = window.ui;
  const roles = {admin: "Leitung", service: "Service", finance: "Finanzen"};
  const questions = {
    studio_status: "Wie läuft der heutige Tag?",
    zutritt_erklaeren: "Warum wurde zuletzt ein Scan abgelehnt?",
    partner_abgleich: "Fehlen Partnergutschriften?",
    offene_beitraege: "Welcher Beitrag ist am längsten offen?"
  };
  const phases = {pending: "Zur Prüfung", accepted: "Übernommen", rejected: "Abgelehnt", done: "Erledigt", expired: "Verfallen"};
  const tabs = {chat: "Assistent", cases: "Freigaben", settings: "KI-Verwaltung", keys: "MCP-Zugänge", log: "Protokoll"};
  let selected = 'chat', scope = '';
  const stamp = value => new Date(typeof value === 'number' ? value*1000 : value)
    .toLocaleString('de-DE',{dateStyle:'short',timeStyle:'short',timeZone:'Europe/Berlin'});
  const checked = v => v ? ' checked' : '';
  const empty = text => '<div class="a-empty">'+esc(text)+'</div>';
  const op = (name,d) => call("ai."+name, d);
  const admin = s => s.ctx.role === 'admin';
  const visible = s => s.ai && s.ai.tools && Object.keys(s.ai.tools).length;
  function usage(a) {
    const rows = [["Aufträge heute",a.usage.daily,a.settings.daily],["Aufträge im Monat",a.usage.monthly,a.settings.monthly],["Modellbudget",a.usage.cost,a.settings.max_cost]];
    return '<div class="card stack" data-a-usage><h3>Nutzung am Standort</h3>'+rows.map(([t,v,m],i)=>
      '<div class="a-tight"><div class="a-balance"><span class="muted small">'+t+'</span><b>'+esc(i===2 ? money(v)+" / "+money(m) : v+" / "+m)+'</b></div><progress aria-label="'+t+'" value="'+v+'" max="'+Math.max(m,1)+'"></progress></div>'
    ).join('')+'<small class="muted">Budget auf Basis eurer kalkulierten Kosten je Modellanfrage.</small></div>';
  }
  function showUsage(el,s,r) {
    const target=el.querySelector("[data-a-usage]");
    if(r.usage&&target)target.outerHTML=usage({...s.ai,usage:r.usage});
  }
  function chat(s) {
    const a=s.ai, on=visible(s), tools=Object.keys(a.tools);
    const count=a.cases.filter(f=>f.status==="pending").length;
    return `<div class="a-layout">
       <div class="stack"><div class="a-welcome">
       <span class="a-tag">${esc(s.brand?.name||"ShapeMyGym")} · ${esc(s.brand?.label||s.ctx.site)}</span>
       <h2>${on ? "Was möchtest du prüfen?" : "Keine Werkzeuge freigegeben"}</h2>
       <p>${on ? "Direktabfragen lesen die aktuellen Studiodaten. Die Antwort zeigt jeweils die Quelle und den Zeitpunkt." : "Die normale Studioverwaltung bleibt verfügbar. Die Leitung kann den Zugriff im Rollenprofil anpassen."}</p>
       ${on ? `<div class="a-choice">${tools.map(n=>`<button class="a-item" data-a-read="${n}"><b>${esc(a.labels[n])}</b><small>${esc(questions[n])}</small></button>`).join('')}</div>` : ""}</div>
       ${on ? `<div class="card stack">
         <div class="a-head"><h3>Frage stellen</h3>${badge(a.model ? "Lokal · "+esc(a.model) : "Offline · Stichwörter", "good")}</div>
         <form class="row a-compose" id="a-ask"><input aria-label="Frage" name="query" required maxlength="400" autocomplete="off" placeholder="z. B. Wie lief der Tag?"><button class="primary">Fragen</button></form>
         <small class="muted">${a.model ? "Nur die eingegebene Frage und Werkzeugnamen gehen an das konfigurierte lokale Modell. Keine Personendaten eingeben." : "Ohne Sprachmodell ordnen Stichwörter deine Frage einer freigegebenen Direktabfrage zu."} Aufgaben benötigen eine gesonderte Freigabe.</small>
         <div class="a-history" aria-live="polite" id="a-history"></div>
       </div>` : ""}
       </div><aside class="stack">
       <div class="card stack"><div class="a-head"><h3>Zur Prüfung</h3>${badge(String(count),count?"warn":"neutral")}</div>
       ${count ? a.cases.filter(f=>f.status==="pending").slice(0,3).map(f=>`<div class="a-report"><b>#${f.id} · ${esc(a.tasks[f.tool])}</b><p class="muted small">Gültig bis ${stamp(f.expires)}</p></div>`).join('') : empty("Keine offenen Vorschläge.")}
       <button data-a-tab="cases">Freigaben ansehen</button></div>
       ${admin(s) ? usage(a) : ""}
       ${a.reports.length ? `<div class="card stack"><h3>Tagesberichte</h3>${a.reports.slice(0,3).map(r=>`<div class="a-report"><small class="muted">Entwurf · ${stamp(r.created)}</small><p>${esc(r.body)}</p></div>`).join('')}</div>`:""}
       <div class="notice"><b>Geschützter Betrieb</b><p>Die Assistenz öffnet keine Tür, versendet keine Nachrichten und führt keine Zahlungen aus.</p></div>
       </aside></div>`;
  }
  function cases(s) {
    const a=s.ai;
    return `<section class="card"><div class="a-head"><h2>Vorschläge und Aufgaben</h2><button class="sm" data-a-refresh>Aktualisieren</button></div>
      <p class="muted">Eine Übernahme legt eine interne Aufgabe an. Vor der Übernahme werden Berechtigung und Datenstand erneut geprüft.</p>
      ${a.cases.map(f=>`<div class="a-listitem">
        <div class="a-head"><b>#${f.id} · ${esc(a.tasks[f.tool])}</b>${badge(phases[f.status], f.status==="pending"?"warn":f.status==="accepted"?"good":"neutral")}</div>
        <p>${esc(f.summary)}</p>
        <p class="muted small">${esc(a.labels[f.tool])} #${f.ref} · ${esc(f.login)} · ${stamp(f.created)}${f.status==="pending"?" · Gültig bis "+stamp(f.expires):""}${f.reviewer?" · Entscheidung "+esc(f.reviewer)+" "+stamp(f.reviewed):""}${f.task_id?" · Aufgabe #"+f.task_id:""}</p>
        ${admin(s) && f.status==="pending" ? `<div class="row"><button class="primary sm" data-a-case="${f.id}" data-v="accepted">Aufgabe übernehmen</button><button class="sm" data-a-case="${f.id}" data-v="rejected">Ablehnen</button></div>` : ""}
        ${admin(s) && f.status==="accepted" ? `<button class="sm" data-a-case="${f.id}" data-v="done">Erledigt markieren</button>`:""}
      </div>`).join('') || empty("Für deine Rolle gibt es noch keine sichtbaren Vorgänge.")}
    </section>`;
  }
  function settings(s) {
    const a=s.ai, c=a.settings;
    const input=(key,title,min,max)=>`<label>${title}<input type="number" step="1" name="${key}" value="${c[key]}" required min="${min}" max="${max}"></label>`;
    return `<form id="a-settings" class="stack"><div class="grid two">
      <section class="card stack"><h2>Modell und Grenzen</h2>
        <label class="a-tick"><input name="enabled" type="checkbox"${checked(c.enabled)}>Assistenz und MCP aktivieren</label>
        <div class="fields">
          <label class="full">Lokale Modell-ID<input name="model" value="${esc(c.model)}" maxlength="100" placeholder="Leer lassen für Offlinebetrieb"></label>
          ${input('port','Port auf 127.0.0.1',1024,65535)}${input('timeout','Zeitlimit in Sekunden',1,45)}
          ${input('daily','Aufträge pro Tag',1,100000)}${input('monthly','Aufträge pro Monat',1,3000000)}
          ${input('unit_cost','Cent je Modellaufruf',0,100000)}${input('max_cost','Monatsbudget in Cent',0,10000000)}
        </div>
        <small class="muted">Pro Auftrag höchstens ein Werkzeug. Das Modell muss über /v1/chat/completions lokal ohne Schlüssel erreichbar sein und Werkzeugaufrufe unterstützen. Verwende keinen Proxy zu externen Diensten.</small>
        ${c.enabled && c.model ? '<button type="button" data-a-test>Gespeichertes Modell testen</button>' : ''}
      </section>
      <section class="card stack"><h2>Rollen und Werkzeuge</h2>
      ${Object.entries(a.base).map(([role,tools])=>`<div class="a-rights"><b>${roles[role]}</b>${tools.map(n=>`<label>${esc(a.labels[n])}<select name="${role}_${n}">${Object.entries({off:"Gesperrt",read:"Nur lesen",suggest:"Lesen + vorschlagen"}).filter(([id])=>id!=="suggest"||n!=="studio_status").map(([id,l])=>`<option value="${id}"${c.modes[role][n]===id?' selected':''}>${l}</option>`).join("")}</select></label>`).join("")}</div>`).join("")}
      </section>
      <section class="card stack"><h3>Tagesbericht</h3>
        <label class="a-tick"><input name="daily_report" type="checkbox"${checked(c.daily_report)}>Interner Entwurf</label>
        ${input('hour','Ab dieser Stunde · Europe/Berlin',0,23)}
        <small class="muted">Erstellung beim ersten Abruf der Leitung nach dieser Uhrzeit. Der Bericht erfordert das Recht „Standortbericht“ und läuft ohne Sprachmodell.</small>
      </section>${usage(a)}
    </div><div class="notice warn">Beim Speichern verfallen offene Vorschläge und alle bisher ausgestellten MCP-Zugänge dieses Standorts.</div>
    <div class="row"><button class="primary">Profil speichern</button>${c.enabled?'<button type="button" class="danger" data-a-stop>Zugriff jetzt stoppen</button>':''}</div></form>`;
  }
  function keys(s) {
    const a=s.ai;
    return `<div class="grid two"><section class="card stack"><h2>Lokalen Client verbinden</h2>
      <p class="muted">Der Zugang ist an Benutzer, Standort und Rollenprofil gebunden. Der Schlüssel wird nur bei der Ausstellung angezeigt.</p>
      ${a.enabled?`<form id="a-issue" class="stack"><label>Benutzerkonto<select name="login">${a.users.map(u=>`<option value="${esc(u.login)}">${esc(u.login)} · ${roles[u.role]}</option>`).join("")}</select></label>
       <label>Laufzeit in Tagen<input name="days" type="number" value="7" min="1" max="30" required></label>
       <button class="primary">Neuen Zugang erstellen</button></form>`:empty("Profil ist ausgeschaltet.")}
      <p class="small muted">Den Server mcp_stdio.py im lokalen MCP-Host mit dem mitgelieferten Interpreter starten. Den Schlüssel als SHAPEMYGYM_MCP_TOKEN nur in diesem Prozess setzen. Details in docs/ai.md.</p>
      </section><section class="card stack"><h2>Ausgestellte Zugänge</h2>
      ${a.keys.map(k=>`<div class="a-listitem"><div class="a-head"><b>#${k.id} · ${esc(k.login)}</b><button class="danger sm" data-a-revoke="${k.id}">Widerrufen</button></div><small class="muted">${roles[k.role]} · bis ${stamp(k.expires)}</small></div>`).join('')||empty("Keine offenen Zugänge.")}</section></div>`;
  }
  function log(s) {
    return `<section class="card stack"><div class="a-head"><h2>Letzte 40 Aufrufe</h2><button class="sm" data-a-refresh>Aktualisieren</button></div>
      <div class="table-wrap"><table><thead><tr><th>Nr.</th><th>Zeit</th><th>Konto</th><th>Werkzeug</th><th>Quelle</th><th>Ergebnis</th></tr></thead><tbody>
      ${s.ai.log.map(e=>`<tr><td>${e.id}</td><td>${stamp(e.created)}</td><td>${esc(e.login)}</td><td>${esc(s.ai.labels[e.action]||e.action)}</td><td>${esc(e.source)} ${esc(e.model)}</td><td>${esc(phases[e.result]||e.result)}</td></tr>`).join("")}
      </tbody></table></div>${s.ai.log.length?"":empty("Noch keine Aufrufe am Standort.")}</section>`;
  }
  function render(s) {
    if(!s.ai || !s.ai.tools) return empty("Zugriff nicht freigegeben.");
    const id=[s.ctx.user,s.ctx.site,s.ctx.role].join("/");
    if(id!==scope){scope=id;selected="chat";}
    const contents={chat,cases,settings,keys,log};
    return `<div class="smg-ai stack" id="a-root"><div class="a-head">
      <div class="a-tabs">${Object.entries(tabs).filter(([k])=>admin(s)||k==="chat"||k==="cases").map(([k,t])=>`<button data-a-tab="${k}" class="${selected===k?'chosen':''}" aria-pressed="${selected===k}">${t}</button>`).join("")}</div>
      ${badge(s.ai.enabled ? "Profil aktiv":"Ausgeschaltet",s.ai.enabled ? "good":"neutral")}</div>
      ${contents[selected](s)}</div>`;
  }
  function answer(s, r, current) {
    return `<div class="a-answer"><div class="a-head"><b>${esc(s.ai.labels[r.tool])}</b><small>${stamp(r.time)}</small></div>
      <p>${esc(r.answer)}</p><small class="muted">${esc(r.site)} · ${esc(r.source)}</small>
      ${r.ref && s.ai.tools[r.tool]==="suggest"?`<div class="row"><button class="sm" data-a-propose="${current}">Prüfaufgabe vorschlagen</button></div>`:""}</div>`;
  }
  async function propose(s,r) {
    const result=await op("propose",{rev:s.ai.rev,tool:r.tool,ref:r.ref,stamp:r.stamp});
    toast("Vorschlag #"+result.id+" · "+phases[result.status]);
    selected="cases";
  }
  function classify(text) {
    if(/beitrag|beiträg|zahlung|rechnung|mahn|lastschrift|posten|saldo/i.test(text))return "offene_beitraege";
    if(/gutschrift|partner|epassi|hansefit|wellpass|abrechn/i.test(text))return "partner_abgleich";
    if(/ablehn|abgelehnt|einlass|zutritt|verweig|tür|gescheit|scan/i.test(text))return "zutritt_erklaeren";
    if(/studio|status|heute|überblick|tag|bericht|vertrag|verträge/i.test(text))return "studio_status";
    return "";
  }
  async function ask(el,s,history,name,query) {
    const out=el.querySelector("#a-history");
    const holder=document.createElement("div");
    holder.textContent="Daten werden geprüft …";
    out.prepend(holder);
    try {
      const r=name ? await op("read",{tool:name,rev:s.ai.rev}) : await op("infer",{query,rev:s.ai.rev});
      if(!el.isConnected)return;
      showUsage(el,s,r);
      if(r.error){holder.textContent=r.error+" · "+ui.support(r);return;}
      history.push(r);
      holder.innerHTML=answer(s,r,history.length-1);
      while(out.children.length>5)out.lastElementChild.remove();
    } catch(e) {holder.textContent="Anfrage nicht abgeschlossen."; throw e;}
  }
  function bind(s) {
    const el=document.getElementById("a-root"); if(!el)return;
    const history=[];
    el.onclick=async ev=>{
      const b=ev.target.closest("button"); if(!b||b.type==="submit"&&b.form&&!b.dataset.aRead)return;
      const d=b.dataset;
      b.disabled=true;
      try{
        if(d.aTab){selected=d.aTab;await refresh();}
        else if("aRefresh" in d)await refresh();
        else if(d.aRead)await ask(el,s,history,d.aRead);
        else if("aPropose" in d){await propose(s,history[Number(d.aPropose)]);await refresh();}
        else if(d.aCase){await op('review',{id:d.aCase,status:d.v});await refresh();}
        else if(d.aRevoke){await op("revoke",{id:d.aRevoke});await refresh();}
        else if("aStop" in d){await op("stop",{});await refresh();}
        else if("aTest" in d){const r=await op("infer",{check:true,rev:s.ai.rev});showUsage(el,s,r);if(r.ok)toast("Modell hat ein gültiges Werkzeug gewählt.");else ui.issue(r);}
      }catch(e){ui.caught(e)}finally{b.disabled=false;}
    };
    el.onsubmit=async ev=>{
      ev.preventDefault();const f=ev.target, values=Object.fromEntries(new FormData(f)),b=f.querySelector('button:not([type=button])');
      b.disabled=true;
      try{
        if(f.id==="a-settings"){
          const modes={};
          for(const [role,names] of Object.entries(s.ai.base))modes[role]=Object.fromEntries(names.map(n=>[n,values[role+"_"+n]]));
          if(!confirm("Profil speichern? Offene Vorschläge und bestehende MCP-Zugänge dieses Standorts verfallen."))return;
          await op("configure",{...values,enabled:!!values.enabled,daily_report:!!values.daily_report,modes,rev:s.ai.rev});
          toast("Profil aktualisiert.");await refresh();
        }else if(f.id==="a-ask"){
          const n=s.ai.model?null:classify(values.query.trim());
          if(!s.ai.model&&!s.ai.tools[n]){toast("Bitte eine der freigegebenen Auswertungen auswählen.",true);return;}
          await ask(el,s,history,n,values.query);f.reset();
        }else if(f.id==="a-issue"){
          const r=await op("issue",{...values,rev:s.ai.rev});
          if(!el.isConnected)return;
          await refresh();
          dialog("MCP-Zugang #"+r.id,`<div class="stack"><p>Einmalige Anzeige. Im lokalen Host als SHAPEMYGYM_MCP_TOKEN hinterlegen und nicht weitergeben.</p><textarea readonly rows="3" aria-label="Zugangsschlüssel">${esc(r.token)}</textarea><button data-close>Schließen</button></div>`);
        }
      }catch(e){ui.caught(e)}finally{b.disabled=false;}
    };
  }
  function member(id,s){
    if(!visible(s))return toast("Assistent nicht freigegeben.",true);
    const choices=["zutritt_erklaeren","offene_beitraege"].filter(n=>s.ai.tools[n]);
    const box=dialog("Assistenz · Akte #"+Number(id),`<div class="smg-ai stack"><div class="row">${choices.map(n=>`<button data-a-detail="${n}">${esc(s.ai.labels[n])}</button>`).join("")||"Keine Aktenwerkzeuge verfügbar."}</div><div id="a-detail"></div></div>`);
    const target=box.querySelector("#a-detail");
    for(const btn of box.querySelectorAll("[data-a-detail]"))btn.onclick=async()=>{
      try{
        const r=await op("read",{rev:s.ai.rev,tool:btn.dataset.aDetail,member_id:Number(id)});
        target.innerHTML=answer(s,r,0);
        const b=target.querySelector("button");
        if(b)b.onclick=async()=>{try{await propose(s,r);window.ui.close();await window.ui.go("ai");}catch(e){ui.caught(e)}};
      }catch(e){ui.caught(e)}
    };
  }
  window.modules.ai={render,bind,member};
})();
