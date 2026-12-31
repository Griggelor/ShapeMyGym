(()=>{
'use strict';
const {esc:E,brand,auth,token,call,caught,close,form,site}=window.ui;
const root=document.getElementById('root');
const bar=extra=>`<header class="team-bar"><div class="row between">${brand}${extra}</div></header>`;
document.addEventListener('click',e=>{if(e.target.closest('[data-close]'))close()});
function show(me){
 auth(token(),me.site);
 const s={ctx:{...me,restricted:true}};
 root.innerHTML=bar('<button class="sm" id="signout">Abmelden</button>')+
  `<div class="team-body stack"><div class="row between"><div><p class="team-kicker">FERNDIENST · TESTBETRIEB</p>
  <h1>${E(me.site)}</h1></div><div class="small"><strong>${E(me.user)}</strong><br>Nur dieser Standort · 15 Min. Sitzung</div></div>
  <section id="team-alarm"></section>${modules.remote.render(s)}</div>`;
 document.getElementById('signout').onclick=async()=>{
  try{await call('logout')}catch(e){caught(e)}finally{await login()}
 };
 modules.remote.bind(s);window.teamAlarm.attach(me,document.getElementById("team-alarm"))
}
async function login(){
 close();auth('','Nord');
 root.innerHTML=bar('<span>Teamzugang · 3.16</span>')+
 `<div class="team-auth card stack"><p class="team-kicker">SHAPEMYGYM FERNDIENST</p><h1>Schicht beginnen</h1>
 <p class="muted">Die Leitung gibt dieses Gerät für ein Konto und einen Standort frei.</p>
 <form id="team-login" class="stack">
 <label>Benutzername<input name="login" required autocomplete="username" maxlength="48"></label>
 <label>Kennwort<input type="password" name="password" required autocomplete="current-password" maxlength="200"></label>
 <button class="primary" type="submit">Ferndienst öffnen</button></form>
 <details><summary>Gerätekennung anzeigen</summary><code id="device"></code></details>
 <p class="small muted">Die Verbindung zum Testserver verwendet ein eigenes Gerätezertifikat. Nur Testdaten verwenden.</p></div>`;
 const f=document.getElementById('team-login');
 f.onsubmit=async e=>{
  e.preventDefault();
  const data=form(f);
  f.elements.password.value='';f.querySelector('button').disabled=true;
  try{
   const me=await call('login',data);
   if(f.isConnected){auth(me.session,me.site);show(me)}
  }catch(e){caught(e)}finally{f.querySelector('button').disabled=false}
 };
 const info=await call('team.device');
 if(f.isConnected)document.getElementById('device').textContent=info.device
}
window.fitLogin=login;
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
if(token())call('team.me').then(show).catch(e=>{if(token())login();caught(e)});
else login().catch(caught)
})();
