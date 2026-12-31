/* Deklarative Testfolgen. Keine ausführbaren Benutzereingaben. */
window.createEditor=(defs,getState,api,guard)=>{
 const examples=[
  [{action:'visit',number:2,expect:'denied'},{action:'pay',number:2,expect:'paid'},{action:'visit',number:2,expect:'opened'},{action:'move_cardio',number:2,expect:'ok'},{action:'exit',number:2,expect:'ok'}],
  [{action:'visit',number:4,scenario:'no_contact',expect:'no_contact'},{action:'resolve_failed',number:4,expect:'visits_10'}],
  [{action:'emergency',expect:'alarm'},{action:'power_off',expect:'unlocked'},{action:'power_on',expect:'unlocked'},{action:'release',expect:'unlocked'},{action:'reset',expect:'locked'}],
  [{action:'visit',number:3,clock:'05:59',expect:'denied'},{action:'visit',number:3,clock:'06:00',expect:'opened'}]
 ];
 const demos={1:'1 · 12 Monate',2:'2 · Flex',3:'3 · Young',4:'4 · 10er-Karte',5:'5 · Epassi',6:'6 · Wellpass',7:'7 · Tageskarte'};
 const visits=['visit','expired','foreign','replay'];
 let steps=examples[0].slice(),result=null,site='',busy=false;
 const button=(key,t,c='sm')=>`<button type="button" class="${c}" data-step="${key}">${esc(t)}</button>`;
 function render(){
  const s=getState();
  if(site!==s.site){site=s.site;result=null}
  $('page').innerHTML=`<div class="pageTop"><div><h1>Eigene Testfolge</h1><p>Du prüfst mit frischen Demoverträgen und den gespeicherten Einstellungen von ${esc(site)}. Der Lauf stoppt bei der ersten Abweichung.</p></div>${btn('cases','← Zurück zum Prüfkatalog')}</div>
  <div class="editor"><section class="frame"><div class="row spread"><h2>Deine Schritte</h2>${tag(steps.length+' / '+defs.maxSteps,'neutral')}</div><div style="margin-top:12px">
  ${steps.map((step,i)=>`<div class="testrow"><div><b>${i+1}. ${esc(defs.actions[step.action])}</b>
  <small>${esc([step.number&&demos[step.number],step.scenario&&scenarios[step.scenario],step.clock,step.seconds&&step.seconds+' s',step.amount&&format(step.amount)].filter(Boolean).join(' · '))}</small>
  <small>Soll · ${esc(defs.expectations[step.expect])}</small></div>
  ${result&&result.steps[i]?tag(result.steps[i].passed?'OK':'Fehler',result.steps[i].passed?'':'bad'):''}
  <div class="row">${button('edit:'+i,'Bearbeiten')}${i?button('up:'+i,'↑'):''}${i<steps.length-1?button('down:'+i,'↓'):''}${button('remove:'+i,'×')}</div></div>`).join('')||msg('Füge deinen ersten Schritt hinzu.')}
  </div><div class="row spread" style="margin-top:16px">${steps.length<defs.maxSteps?button('add','+ Schritt hinzufügen','accent'):''}${steps.length?button('run','Testfolge starten','primary') :''}</div></section>
  <section class="frame stack editor-actions"><h2>Vorlagen</h2><p class="small">Eine Vorlage ersetzt die Schritte im Editor. Exportiere deinen Entwurf vor dem Wechsel.</p>
  ${select('template','Beispiel',{0:'Flex · Zahlung und Besuch',1:'10er-Karte · Türkontakt',2:'Netzrückkehr nach Nottaste',3:'Young · Zeitgrenze'},'0')}
  ${button('apply','Vorlage laden')}<hr><div class="cols">${button('import','JSON laden')}${button('save','JSON speichern')}</div><input hidden type="file" id="customfile" accept=".json,application/json">
  ${msg('Die Testfolge bleibt für diesen Tab erhalten. Eine JSON-Datei enthält nur die Schritte. Die Technik konfigurierst du separat.')}
  ${result?`<hr><div class="row spread"><h2>Ergebnis</h2>${tag(result.passed?'Bestanden':'Abweichung',result.passed?'':'bad')}</div><small>${result.checks} von ${steps.length} Schritten · ${esc(result.site)} · Konfigurationsstand ${result.revision}</small>
   ${result.steps.map(x=>`<div class="message ${x.passed?'good':'bad'}"><b>${esc(x.label)}</b>Soll · ${esc(x.expected)}<br>Ist · ${esc(x.actual)}</div>`).join('')}
   ${button('result','Prüfbericht speichern')}`:''}</section></div>`;
  $('customfile').onchange=async e=>{
   try{
    const f=e.target.files[0];if(!f)return;if(f.size>40000)throw Error();
    const d=JSON.parse(await f.text());
    if(d.version!==1||!Array.isArray(d.steps)||d.steps.length>defs.maxSteps||!d.steps.every(t=>
     t&&Object.prototype.hasOwnProperty.call(defs.actions,t.action)&&defs.options[t.action].includes(t.expect)&&
     Object.keys(t).every(k=>['action','number','expect','clock','scenario','amount','seconds'].includes(k))&&
     (t.number===undefined||Number.isInteger(t.number)&&t.number>=1&&t.number<=7)&&
     (t.scenario===undefined||defs.scenarios.includes(t.scenario))&&(t.clock===undefined||/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(t.clock))&&
     ['amount','seconds'].every(k=>t[k]===undefined||Number.isInteger(t[k])&&t[k]>0)))throw Error();
    steps=d.steps;result=null;render()
   }catch{notify('Keine passende Testfolge.',true)}
  }
 }
 function edit(index){
  const step=steps[index]||{action:'visit',number:1,expect:'granted'};
  popup('Schritt '+(index+1),`<form id="stepForm" class="stack">${select('stepaction','Aktion',defs.actions,step.action)}<div class="stack" id="stepfields"></div><button class="accent" type="submit">Schritt übernehmen</button></form>`);
  function fields(){
   const a=$('stepaction').value;
   $('stepfields').innerHTML=(defs.needsNumber.includes(a)?select('number','Testvertrag',demos,step.number||1):'')+
     (visits.includes(a)?select('condition','Bedingung',{'':'Wie konfiguriert',...scenarios},step.scenario||'')+input('stepclock','Tarifzeit · leer übernimmt Einstellung',step.clock||'','time'):'')+
     (a==='pay'?input('stepamount','Betrag in Cent · leer zahlt Rest',step.amount||'','number','min="1" max="9999999"'):'')+
     (a==='advance'?input('stepseconds','Sekunden · leer nutzt Alarmgrenze',step.seconds||'','number','min="1" max="3600"'):'')+
     select('expect','Erwartetes Ergebnis',Object.fromEntries(defs.options[a].map(id=>[id,defs.expectations[id]])),a===step.action?step.expect:defs.options[a][0])
  }
  fields();$('stepaction').onchange=fields;
  $('stepForm').onsubmit=e=>{
   e.preventDefault();const row={action:$('stepaction').value,expect:$('expect').value};
   if($('number'))row.number=+$('number').value;
   if($('condition')?.value)row.scenario=$('condition').value;
   if($('stepclock')?.value)row.clock=$('stepclock').value;
   if($('stepamount')?.value)row.amount=+$('stepamount').value;
   if($('stepseconds')?.value)row.seconds=+$('stepseconds').value;
   steps[index]=row;closeDialog();result=null;render()
  };
 }
 $('page').addEventListener('click',e=>{
  const b=e.target.closest('button[data-step]');if(!b||busy)return;
  const [cmd,raw]=b.dataset.step.split(':'),i=+raw;
  if(cmd==='add'||cmd==='edit')return edit(cmd==='add'?steps.length:i);
  if(cmd==='save')return download('Testfolge.json',{version:1,steps});
  if(cmd==='import')return $('customfile').click();
  if(cmd==='result')return download('Testfolge-'+site+'.json',result);
  if(cmd==='run')return guard(async()=>{
   busy=true;
   try{const s=getState();result=await api('sim.custom',{steps,revision:s.revision});result.config={...s.config,bridge:false};result.definition=steps;render();notify(result.passed?'Alle Schritte bestanden.':'Abweichung in Schritt '+result.checks,!result.passed);if(innerWidth<890)document.querySelector('.editor-actions').scrollIntoView()}
   finally{busy=false}
  });
  if(cmd==='apply')steps=examples[+$('template').value].slice();
  if(cmd==='remove')steps.splice(i,1);
  if(cmd==='up'||cmd==='down'){const j=i+(cmd==='up'?-1:1);[steps[i],steps[j]]=[steps[j],steps[i]]}
  result=null;render()
 });
 return {render};
}
