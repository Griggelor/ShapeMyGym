/* Nur mit --workout und der temporären Demo aus tests/browser/run.py. */
(async()=>{
 'use strict';
 if(location.hostname!=='127.0.0.1'||!window.ui||window.fitTestRunning)return;
 window.fitTestRunning=true;
 if(!(await ui.call('browser.ready')).isolated||(await ui.call('info')).mode!=='demo')return;
 const $=s=>document.querySelector(s),ready='#root[aria-busy=false] ';
 let passed=0,unexpected='';
 window.addEventListener('error',e=>unexpected=e.message);
 window.addEventListener('unhandledrejection',e=>unexpected=String(e.reason));
 function expect(ok,message){if(!ok)throw Error(message)}
 function check(message,ok){
   expect(ok,message);expect(!unexpected,unexpected);
   expect(document.documentElement.scrollWidth<=innerWidth+1,'Überbreite bei '+message);
   passed++
 }
 async function wait(q){
   for(let i=0;i<420;i++){
     const error=unexpected||$('#fit-issue p')?.textContent;
     expect(!error,error);
     const element=$(q);
     if(element&&!element.disabled)return element;
     await new Promise(resolve=>setTimeout(resolve,25))
   }
   throw Error('Zeitlimit bei '+q)
 }
 async function click(q){(await wait(q)).click()}
 const action=k=>click(ready+'[data-wk='+k+']');
 const settled=()=>wait(ready+'#wk-panel[aria-busy=false]');
 const read=()=>ui.call('member.workout',{version:1});
 async function save(values){
   const f=await wait('#wk-form');
   for(const [k,v] of Object.entries(values))f.elements[k].value=v;
   expect(f.scrollWidth<=f.clientWidth+1,'Formular zu breit');
   expect(f.checkValidity(),'Eingabe nicht zulässig');
   const submit=f.querySelector('[type=submit]');
   submit.click();submit.click();
   await settled()
 }
 async function confirm(k){
   await action(k);await click('#wk-confirm');await settled()
 }
 try{
   if(location.pathname==='/'){
     const u=await wait('#login select');
     u.value='mitglied';u.dispatchEvent(new Event('change',{bubbles:true}));
     await click('#login button[type=submit]');await click('#member-app');return
   }
   await click(ready+'[data-tab=plan]');
   await settled();
   check('Plan und leeres Trainingsbuch',$('.wk-plan')&&$('.club-days')&&!$('.wk-history')&&$('[data-wk=start]'));
   await action('start');await settled();
   check('Start',!!$('.wk-live')&&!$('[data-wk=finish]')&&(await read()).revision===1);
   await click(ready+'[data-wk=add][data-kind=strength]');
   await save({exercise:'Seilzug <Probe>',reps:'12',kg:'22,5'});
   let w=(await read()).active;
   check('Kraft und doppelte Eingabe',w.entries.length===1&&w.entries[0].grams===22500&&
     $('.wk-current').textContent.includes('<Probe>')&&!$('.wk-current probe'));
   await action('repeat');
   expect((await wait('#wk-form')).elements.reps.value==='12','Wiederholung nicht vorausgefüllt');
   await save({reps:'10'});
   await action('edit');
   await save({kg:'25'});
   w=(await read()).active;
   check('Wiederholen und korrigieren',w.entries.length===2&&w.entries[1].grams===25000&&w.entries[1].reps===10);
   await click(ready+'[data-wk=add][data-kind=cardio]');await save({exercise:'Rad',minutes:'12',seconds:'25',meters:'4200'});
   w=(await read()).active;
   check('Ausdauer',w.entries[2].seconds===745&&w.entries[2].meters===4200);
   await action('pause');await settled();
   check('Pause sperrt Eingaben',!!$('[data-wk=resume]')&&!$('[data-wk=edit]')&&!$('[data-wk=add]'));
   await click(ready+'[data-tab=home]');await click(ready+'[data-tab=plan]');await settled();
   expect($('[data-wk=resume]'),'Pause nach Tabwechsel verloren');
   await action('resume');await settled();
   check('Wiederaufnahme',!!$('[data-wk=edit]')&&!(await read()).active.paused);
   await action('edit');await click('#wk-form [data-wk=remove]');await click('#wk-confirm');await settled();
   check('Eintrag entfernen',(await read()).active.entries.length===2);
   await action('finish');await click('#modal .wk-form [data-close]');
   expect((await read()).active,'Abschluss trotz Abbruch');
   await confirm('finish');
   const summary=(await read()).history[0].summary[0];
   check('Abschluss und Summen',summary.reps===22&&summary.maxGrams===25000&&!$('.wk-live'));
   await action('start');await settled();await click(ready+'[data-wk=add][data-kind=strength]');
   await click('#wk-form [data-wk=reuse]');
   check('Eigene Übung übernehmen',$('#wk-form').elements.exercise.value==='Seilzug <Probe>');
   await save({reps:'25',kg:'20'});await confirm('finish');
   const delta=await wait('.wk-progress .club-tag');
   expect(delta.textContent.includes('+3 Wdh.')&&$('.wk-progress svg')&&
     (await read()).history[0].summary[0].previous.reps===22,'Vergleich fehlt');
   await action('stats');await settled();
   expect($('.wk-report h2').textContent==='2 Einheiten'&&$('.wk-curve .wk-label strong').textContent==='47 Wdh.',
      'Abgeschlossene Einheiten nicht zusammengefasst');
   expect(!$('.wk-curve probe')&&$('#wk-exercise').selectedOptions[0].textContent.includes('<Probe>'),'Übungsname');
   await click('[data-wk=measure][data-index="1"]');
   expect($('.wk-label strong').textContent==='25 kg','Höchstgewicht');
   await click(ready+'[data-wk=range][data-days="84"]');await settled();
   check('Verlauf und Zeitraum',$('.wk-line')&&document.querySelectorAll('.wk-bars i').length===12);
   await action('book');await settled();
   await action('template');await click('#wk-template-start');await settled();
   expect(!(await read()).active.entries.length&&!$('[data-wk=finish]'),'Vorschläge wurden bereits gezählt');
   await action('suggest');
   expect((await wait('#wk-form')).elements.reps.value==='25','Vorschlag nicht vorausgefüllt');
   await save({reps:'23'});
   expect((await read()).active.entries[0].reps===23&&!$('[data-wk=suggest]'),'Vorlage falsch zugeordnet');
   await confirm('discard');
   // Auch eine gekoppelte Einheit zählt erst nach zweimaliger Bestätigung.
   await action('interval');
   const timer=k=>click(ready+'[data-ti='+k+']');
   await timer('connect');await settled();
   const select=await wait('[data-option=rounds]');
   select.value='1';select.dispatchEvent(new Event('change',{bubbles:true}));
   let now=0;
   Object.defineProperty(performance,'now',{value:()=>now,configurable:true});
   await timer('start');now+=3400;await timer('stop');await timer('accept');
   expect(!(await read()).active.entries.length,'Automatische Buchung');
   await timer('review');await click('#modal .wk-form [data-close]');
   expect(!(await read()).active.entries.length,'Zurück hat gespeichert');
   await action('book');await settled();await action('pause');await settled();
   await action('interval');
   expect(!$('[data-ti=review]')&&$('.ti-progress').textContent.includes('fortsetzen'),'Übernahme trotz Pause');
   await action('book');await settled();await action('resume');await settled();
   await action('interval');
   await timer('review');
   const saveClock=await wait('#ti-save');
   saveClock.click();saveClock.click();await settled();
   const round=(await read()).active.entries;
   expect(round.length===1&&round[0].seconds===3&&!$('[data-ti=review]'),'Bestätigte Aktivzeit');
   // Eine neue Zieleinheit darf keine Werte aus dem verworfenen Training erhalten.
   await timer('reset');await click('#ti-reset');
   await timer('start');now+=5000;await timer('stop');await timer('accept');
   await action('book');await settled();await confirm('discard');
   await action('start');await settled();await action('interval');
   expect(!$('[data-ti=review]')&&$('.ti-progress').textContent.includes('nicht mehr offen')&&
     !(await read()).active.entries.length,'Falsche Trainingseinheit');
   delete performance.now;
   await action('book');await settled();await confirm('discard');
   const end=await read();
   check('Verwerfen ohne Verlaufseintrag',end.total===2&&!end.active&&$('[data-wk=start]'));
   await ui.call('browser.result',{passed,error:''})
 }catch(e){await ui.call('browser.result',{passed,error:'Training bei '+passed+' · '+e.message})}
})();
