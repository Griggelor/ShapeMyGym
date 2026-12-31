/* Die bisherige Einladung gilt je Portal-Anmeldung. Die Verlustansicht umfasst das eigene Konto. */
(()=>{
'use strict';
const {esc:E,icon:I,call,dialog,caught}=window.ui;
window.devicePanel=async()=>show(await call('devices.list'));
function show(result,all=false,confirm=false){
 const pending=result.items.some(x=>x.pending);
 const now=Date.now();
 const msg=result.code?`<section class="pair-card">
   <small>Einmalcode · <span data-until="${result.ttl}"></span></small>
   <strong>${result.code.slice(0,5)} ${result.code.slice(5)}</strong>
   <a href="${E(result.url)}" rel="noopener noreferrer" target="_blank">App in neuem Fenster öffnen ↗</a>
   <small>${E(result.url)}</small>
 </section>`:'';
 const list=result.items.map(x=>`<div class="pair-row"><i class="${x.pending?'open':''}">${I(x.pending?'access':'user')}</i>
   <div><b>${E(x.label)}</b><small>${x.pending?'Code ausgestellt':'Verbunden'} · <span data-until="${x.ttl}"></span></small>
   ${all?'<small>'+(x.current?'Diese Anmeldung':'Weitere Anmeldung')+'</small>':''}</div>
   <button class="sm" data-unlink="${x.id}">${x.pending?'Verwerfen':'Trennen'}</button></div>`).join('');
 const options=`<div class="pair-tabs"><button type="button" aria-pressed="${!all}" data-list>Gerät koppeln</button>
    <button type="button" aria-pressed="${all}" data-account>Alle Geräte</button></div>`;
 const warning=`<section class="pair-danger stack">
   <h3>Alle App-Verbindungen trennen?</h3>
   <p>Alle Geräte dieses Kontos verlieren den Zugang. Offene Einmalcodes und noch gültige, unbenutzte QR-Ausweise aller eigenen Verträge werden sofort ungültig.</p>
   <p>Die Anmeldung im Portal und gespeicherte Trainings bleiben erhalten. Zum Fortsetzen die App erneut koppeln.</p>
   <button data-confirm-block>Alle trennen und Ausweise sperren</button>
   <button data-account>Zurück zur Geräteliste</button></section>`;
 const body=confirm?warning:options+(all?`<p>Diese Geräte sind über deine Anmeldungen an diesem Manager verbunden. Eine Verbindung gilt bis zu einer Stunde.</p>
   ${result.tickets!=null?`<p class="pair-result" role="status">Anfrage bestätigt · ${result.tickets} QR-Ausweise zurückgezogen.</p>`:''}`:
   `<p>Öffne die App auf diesem Rechner. Beim Abmelden im Portal enden die per Code gekoppelten Verbindungen.</p>
   ${msg}
   <form id="pair-form" class="stack">
    <label>Name des Testgeräts<input required maxlength="36" name="label" value="Testgerät ${1+result.items.filter(x=>!x.pending).length}"></label>
    <button class="primary" type="submit">${pending?'Bisherigen Code ersetzen':'Einmalcode erstellen'}</button>
   </form>
   ${!result.url?'<button type="button" data-open>App-Zugang ohne Code prüfen</button>':
    result.url.startsWith('https://')?`<section class="pair-card"><b>Direkte Anmeldung · HTTPS</b>
    <a href="${E(result.url)}" rel="noopener noreferrer" target="_blank">App-Zugang öffnen ↗</a>
    <small>${E(result.url)}</small><p>Für registrierte Mitglieder mit Kennwort. Bleibt nach der Portalabmeldung verbunden. Unter „Mein Konto“ trennen.</p></section>`:
    '<small>Ohne lokales HTTPS ist ausschließlich die Kopplung per Code verfügbar.</small>'}`)+`<div><div class="row between"><b>${all?'Mein Konto':'Diese Anmeldung'} · ${result.items.length}</b><button class="ghost sm" data-reload>${I('refresh')} Aktualisieren</button></div>
     ${list||'<p>Keine aktiven Geräte.</p>'}</div>
   ${all?`<section class="pair-danger stack"><b>Gerät verloren?</b><p>Beim einzelnen Trennen bleiben QR-Ausweise noch bis zu 60 Sekunden gültig. Im Verlustfall kannst du auch alle offenen Codes sperren.</p><button data-lost>Verlust absichern</button></section>`:
     list?'<button data-unlink="all">Diese Verbindungen beenden</button>':''}`;
 const modal=dialog(confirm?'Geräteverlust':'Geräte koppeln',`<div class="stack" id="pairing">${body}</div>`);
 const panel=modal.querySelector('#pairing');
 function countdown(){
    if(!panel.isConnected||!modal.open){clearInterval(timer);return}
    const elapsed=Math.floor((Date.now()-now)/1000);
    for(const node of panel.querySelectorAll('[data-until]')){
      const n=Number(node.dataset.until)-elapsed;
      node.textContent=n>0?'noch '+Math.floor(n/60)+':'+String(n%60).padStart(2,'0')+' min':'abgelaufen';
      if(n<=0&&node.closest('.pair-card'))node.closest('.pair-card').remove()
    }
 }
 const timer=setInterval(countdown,1000);countdown();
 async function run(op,data){
    if(panel.dataset.busy)return;
    panel.dataset.busy='1';
    try{
       const result=await call('devices.'+op,data);
       if(panel.isConnected&&modal.open)show(result,op==='account'||op==='block')
    }catch(e){caught(e)}
    finally{delete panel.dataset.busy}
 }
 const bind=(sel,fn)=>{const b=panel.querySelector(sel);if(b)b.onclick=fn};
 const form=panel.querySelector('form');
 if(form)form.onsubmit=e=>{e.preventDefault();run('pair',{label:e.target.elements.label.value})};
 bind('[data-open]',()=>run('open'));
 bind('[data-list]',()=>run('list'));
 bind('[data-account]',()=>run('account'));
 bind('[data-reload]',()=>run(all?'account':'list'));
 bind('[data-lost]',()=>show(result,true,true));
 const id=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
 bind('[data-confirm-block]',()=>run('block',{confirmed:true,id:'all',request_id:id}));
 for(const b of panel.querySelectorAll('[data-unlink]'))b.onclick=()=>run(all?'block':'revoke',{id:b.dataset.unlink})
}
})();
