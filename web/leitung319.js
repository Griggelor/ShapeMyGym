(()=>{
'use strict';
const {esc:E,day,money,badge,call,go,auth,token,site,dialog,form,close,caught,toast,icon}=ui;
const uid=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const options=(items,selected)=>items.map(([v,n])=>`<option value="${E(v)}" ${selected===v?'selected':''}>${E(n)}</option>`).join('');
const stat=(label,value,note)=>`<div><span>${label}</span><strong>${value}</strong><small>${note}</small></div>`;
const arrow=(where,page,label)=>`<button class="sm ghost" data-loc="${E(where)}" data-area="${page}">${label} ${icon('chev')}</button>`;
function panel({site:loc,label:name,values:v,trend},days,peak){
 const delta=v.week-v.previous;
 const plot=trend.map((n,i)=>`<div title="${day(days[i])} · ${n} Zutritte"><b>${n}</b><div style="height:${Math.round(n/peak*40)}px"></div><small>${['So','Mo','Di','Mi','Do','Fr','Sa'][new Date(days[i]+'T12:00Z').getUTCDay()]}</small></div>`).join('');
 const link=(page,label,count,more='')=>`<button data-loc="${E(loc)}" data-area="${page}"><span>${label}</span><strong>${count}</strong>${more?'<small>'+more+'</small>':''}</button>`;
 return `<section class="card l-site">
 <div class="row between"><h2>${E(name||loc)}</h2>${arrow(loc,'home','Studio öffnen')}</div>
 <div class="l-chart"><div><p class="muted small">Zutritte · 7 Tage</p><strong>${v.week}</strong>
 <p class="small">${delta>0?'+':''}${delta} zur Vorwoche</p></div>
 <div class="l-bars" aria-label="Zutritte für die letzten sieben Tage">${plot}</div></div>
 <div class="l-links">
 ${link('members','Aktive Mitglieder',v.active,v.ending+' Vertragsenden in 30 Tagen')}
 ${link('finance','Forderungen',money(v.outstanding),v.overdue+' überfällig · '+v.checkPayment+' zu prüfen')}
 ${link('access','Zutritt klären',v.unresolved)}
 ${link('operations','Geräte / Post',v.assets+' / '+v.mail)}
 ${'remote' in v?link('remote','Ferndienst',v.remote):''}
 ${link('tasks','Offene Aufgaben',v.tasks)}
 </div></section>`
}
function page(b,q){
 const v=b.totals,d=b.days[6],max=Math.max(1,...b.sites.flatMap(r=>r.trend));
 const sites=[['','Beide Standorte'],...b.sites.map(s=>[s.site,s.label||s.site])];
 const filter=[['open','Offen'],['late','Überfällig'],['urgent','Dringend'],['free','Ohne Zuständigkeit'],['mine','Meine Aufgaben'],['closed','Erledigt']];
 const rows=b.tasks.map(t=>{
   const studio=b.sites.find(r=>r.site===t.site);
   const disabled=t.owner&&!studio.team.includes(t.owner);
   return `<div class="l-task"><div><span class="small muted">${E(studio.label||t.site)} · A-${t.id} · ${disabled?'Konto inaktiv':E(t.owner||'Nicht zugewiesen')}</span>
   <h3>${E(t.title)}</h3></div><div class="row">
   ${t.locked319?badge('Gerät gesperrt','warn'):''}${t.urgent319?badge('Dringend','bad'):''}
   ${badge(t.status==='Erledigt'?'Erledigt':t.due===d?'Heute':day(t.due),t.status==='Erledigt'?'good':t.due<d?'bad':'neutral')}
   <button class="sm" data-handle="${t.id}">Bearbeiten</button></div></div>`
 }).join('');
 return `<section class="l-total"><div class="row between"><h2>Beide Standorte</h2>
 <button class="sm" data-reload>Stand ${day(d)} · ${b.time} ↻</button></div>
 <div class="l-figures">
 ${stat('Aktive Mitglieder',v.active,'von '+v.members+' Mitgliedskonten')}
 ${stat('Zutritte heute',v.today,v.week+' in 7 Tagen')}
 ${stat('Offene Forderungen',money(v.outstanding),v.overdue+' Posten überfällig')}
 ${stat('Offene Aufgaben',v.tasks,v.late+' überfällig · '+v.free+' ohne Zuständigkeit')}
 </div></section>
 <div class="grid two">${b.sites.map(r=>panel(r,b.days,max)).join('')}</div>
 <section class="card l-work">
 <div class="row between"><h2>Aufgaben steuern</h2><button class="primary" data-create>${icon('plus')} Aufgabe anlegen</button></div>
 <div class="row l-filter"><select aria-label="Standort filtern" id="l-loc">${options(sites,q.location)}</select>
 <select aria-label="Aufgaben filtern" id="l-filter">${options(filter,q.filter)}</select><span class="small muted">${b.count} Treffer</span></div>
 ${rows||'<p class="muted">Keine Aufgaben für diese Auswahl.</p>'}
 ${b.count>12?`<div class="row between l-nav"><button data-turn="-1" ${!b.page?'disabled':''}>Zurück</button>Seite ${b.page+1} von ${Math.ceil(b.count/12)}<button data-turn="1" ${(b.page+1)*12>=b.count?'disabled':''}>Weiter</button></div>`:''}
 </section>
 <details class="card small"><summary>So werden die Werte berechnet</summary>
 <p>Ein aktives Konto hat mindestens einen laufenden Vertrag ohne Pause mit verfügbarem oder unbegrenztem Kontingent. Zahlungsstatus und Sperren prüft der Zutritt separat. Konten zählen je Standort einmal.</p>
 <p>Die Grafik zeigt ausgeführte Zutritte wie im Betriebsbericht, einschließlich Offenalarm und nachträglich bestätigter Nutzung bei erteilter Freigabe. Heute ist ein angebrochener Tag. Vergleich mit den sieben Tagen davor, jeweils Berliner Zeit.</p>
 <p>Positive Restsalden je Rechnung, inklusive künftiger Fälligkeiten, ohne Verrechnung mit Erstattungsguthaben. „Zu prüfen“ zählt Widersprüche, Prüfvermerke und unklare Zahlungen. Geräte und Post zeigen offene Störungen und offene Nachrichten. Offene Fachvorgänge bleiben bis zur jeweiligen Bearbeitung bestehen.</p></details>`
}
function bind(s){
 const host=document.getElementById('l-board'),session=token(),here=site();
 const current=()=>host.isConnected&&token()===session&&here===site();
 let q={filter:'open',location:'',page:0},serial=0;
 async function load(){
   const turn=++serial;
   host.setAttribute('aria-busy','true');
   try{
    const b=await call('leitung.board',q);
    if(turn!==serial||!current())return;
    host.innerHTML=page(b,q);q.page=b.page;
    const find=sel=>host.querySelector(sel);
    find('#l-loc').onchange=e=>{q.location=e.target.value;q.page=0;load()};
    find('#l-filter').onchange=e=>{q.filter=e.target.value;q.page=0;load()};
    for(const a of host.querySelectorAll('[data-turn]'))a.onclick=()=>{q.page=b.page+Number(a.dataset.turn);load()};
    for(const a of host.querySelectorAll('[data-area]'))a.onclick=async()=>{
      if(!current())return;
      try{auth(session,a.dataset.loc);await go(a.dataset.area)}
      catch(e){if(token()===session&&host.isConnected)auth(session,here);caught(e)}
    };
    find('[data-reload]').onclick=load;
    find('[data-create]').onclick=()=>edit(b);
    for(const a of host.querySelectorAll('[data-handle]'))a.onclick=()=>edit(b,b.tasks.find(t=>t.id===+a.dataset.handle));
   }catch(e){if(current()&&turn===serial){host.innerHTML='<button data-retry>Standorte erneut laden</button>';host.firstChild.onclick=load;caught(e)}}
   finally{if(turn===serial)host.removeAttribute('aria-busy')}
 }
 function edit(b,t){
   if(!current())return;
   const loc=t?.site||q.location||here;
   const modal=dialog(t?'Aufgabe A-'+t.id:'Aufgabe anlegen',`<form id="l-form" class="stack">
   ${t?'<h3>'+E(t.title)+'</h3>':'<label>Aufgabe<input name="title" maxlength="200" required></label>'}
   <div class="fields">
    <label>Standort<select name="location" ${t?'disabled':''}>${options(b.sites.map(x=>[x.site,x.label||x.site]),loc)}</select></label>
    <label>Zuständig<select name="owner"></select></label>
    <label>Fällig am<input type="date" name="due" required value="${E(t?.due||b.days[6])}"></label>
    ${t?`<label>Status<select name="status" ${t.locked319?'disabled':''}>${options([['Offen','Offen'],['Erledigt','Erledigt']],t.status)}</select></label>`:''}
   </div>
   <label class="check"><input type="checkbox" name="urgent" ${t?.urgent319?'checked':''}>Dringend</label>
   ${t?.locked319?'<p class="notice warn">Bitte die Störung im Studiobetrieb prüfen. Erst die Gerätefreigabe schließt diese Aufgabe.</p>':''}
   <div class="row between"><button data-close type="button">Abbrechen</button><button type="submit" class="primary">Speichern</button></div></form>`);
   const f=modal.querySelector('#l-form'),el=f.elements,req=uid();
   const team=()=>{const group=b.sites.find(x=>x.site===el.location.value);
    el.owner.innerHTML=options([['','Nicht zugewiesen'],...group.team.map(x=>[x,x])],t?.owner||'')};
   team();el.location.onchange=team;
   f.onsubmit=async e=>{
     e.preventDefault();
     const save=f.querySelector('[type=submit]');
     if(save.disabled||!current())return;
     const data={...form(f),request_id:req,urgent:el.urgent.checked,location:el.location.value};
     if(t)Object.assign(data,{id:t.id,revision:t.version319,status:el.status.value});
     save.disabled=true;
     try{
       const r=await call(t?'leitung.update':'leitung.create',data);
       if(!current())return;
       if(f.isConnected&&modal.open)close();
       if(!t)q={location:'',filter:'open',page:0};
       await load();
       if(current())toast('Aufgabe A-'+r.id+' in '+(b.sites.find(x=>x.site===data.location)?.label||data.location)+' gespeichert.')
     }catch(err){if(current())caught(err)}
     finally{save.disabled=false}
   }
 }
 load()
}
modules.leitung={render:()=>'<div id="l-board" aria-live="polite">Standorte laden …</div>',bind};
})();
