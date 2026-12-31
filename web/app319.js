(()=>{
'use strict';
const store=sessionStorage,until='app319-until',byId=id=>document.getElementById(id);
if(location.pathname==='/studio'){
  const reset=window.fitLogin;
  let ended=false,checking=false;
  const end=()=>{
    if(ended)return;
    ended=true;
    reset();
    store.clear();
    location.replace('/#beendet')
  };
  window.fitLogin=end;
  const remaining=Number(store.getItem(until))-Date.now();
  if(!ui.token()||!(remaining>0))return end();
  setTimeout(end,remaining);
  // Nur die Berechtigung abfragen. Keine Buchung oder Nachricht erneut senden.
  async function check(){
    if(ended||document.hidden||checking)return;
    if(Date.now()>=Number(store.getItem(until)))return end();
    checking=true;
    try{
      const response=await fetch('/v1/check',{method:'POST',credentials:'omit',redirect:'error',
        headers:{'X-Device':ui.token(),'Content-Type':'application/json'},body:'{}'});
      if(response.status===401)end()
    }catch{
      // Ein Netzausfall ist keine bestätigte Sperre. Ein offener Vorgang bleibt erhalten.
    }finally{checking=false}
  }
  setInterval(check,30000);
  document.addEventListener('visibilitychange',check);
  return
}
const heading=byId('heading'),status=byId('status'),form=byId('pair'),notice=byId('notice');
byId('logo').outerHTML=ui.brand;
const secret=location.hash.slice(1);
if(location.hash)history.replaceState(null,'','/');
const ended=secret==='beendet'||store.getItem(until)!==null;
store.clear();
if(!/^[A-Za-z0-9_-]{43}$/.test(secret)){
  heading.textContent=ended?'Sitzung beendet':'Mitglieder-App starten';
  status.textContent='Öffne die Mitglieder-App für eine neue Sitzung mit Starter 56 auf deinem freigegebenen Testplatz.';
  return
}
let busy=false;
async function connect(route,data){
  if(busy)return;
  busy=true;
  notice.hidden=true;
  form.querySelector('button').disabled=true;
  try{
    const response=await fetch('/v1/'+route,{method:'POST',credentials:'omit',redirect:'error',
      headers:{'X-Start':secret,'Content-Type':'application/json'},body:JSON.stringify(data)});
    const result=await response.json();
    if(!response.ok){
      notice.textContent=result.error||'Code und Gerätefreigabe prüfen.';
      notice.hidden=false;
      return
    }
    if(!result.connected){
      heading.textContent='Deine App verbinden';
      status.textContent='Öffne im Mitgliederportal „Geräte koppeln“. Erstelle dort einen Code und gib ihn innerhalb von drei Minuten ein. Lass das Portal geöffnet.';
      form.hidden=false;
      byId('direct').hidden=false;
      return
    }
    ui.auth(result.device,'');
    store.setItem(until,String(Date.now()+result.ttl*1000));
    location.replace('/studio')
  }catch{
    notice.textContent='Keine Rückmeldung. Starte die App erneut und prüfe im Portal, ob die Verbindung schon besteht.';
    notice.hidden=false
  }finally{busy=false;form.querySelector('button').disabled=false}
}
form.onsubmit=e=>{
  e.preventDefault();
  const code=form.elements.code.value.replace(' ','');
  form.reset();
  connect('link',{code})
};
connect('start',{})
})();
