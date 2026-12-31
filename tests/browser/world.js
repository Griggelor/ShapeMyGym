/* Eigene Canvas-Instanz ohne Fachaufrufe und ohne Änderungen am Spielstand.
   Der Browser muss für die animierten Fälle sichtbar bleiben. */
window.testWorld = async function testWorld() {
  'use strict';
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.cssText = 'position:fixed;left:0;top:0;width:640px;height:388px;opacity:0;pointer-events:none';
  document.body.appendChild(canvas);
  let world, completed = 0, selection, picked;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const assert = (ok, title) => {
    if (!ok) throw new Error('Spielwelt · ' + title);
    ++completed;
  };
  const ctx = canvas.getContext('2d', {alpha:false});
  const sample = (x, y, w=1, h=1) => ctx.getImageData(x, y, w, h).data.join(',');
  const click = (x, y) => {
    selection = '';
    const box = canvas.getBoundingClientRect();
    canvas.dispatchEvent(new MouseEvent('click', {clientX: box.left + x * box.width/640,
                                                 clientY: box.top + y * box.height/388}));
    return selection;
  };
  const key = value => canvas.dispatchEvent(new KeyboardEvent('keydown', {key:value}));
  async function observe(title, condition, verify=assert) {
    const until = performance.now() + 4500;
    while (!condition() && performance.now() < until) await wait(25);
    verify(condition(), title);
  }
  try {
    world = window.createWorld(canvas, key => { selection = key; }, (type,id)=>{picked=[type,id]});
    world.update({site:'Nord', speed:0});
    for (const [zone,x,y] of [
      ['entry',107,210],['reader',80,270],['door',106,250],['emergency',139,260],
      ['desk',208,248],['lockers',457,250],['exit',550,251],['cardio',131,142],
      ['weights',320,124],['course',488,114]
    ]) assert(click(x, y) === zone, 'Klick auf ' + zone);
    assert(!click(5, 5), 'Klick außerhalb der Räume');
    world.focus('desk');
    key('ArrowRight'); key('Enter');
    assert(selection === 'lockers', 'Tastaturwahl und Enter');
    world.focus('reader');
    assert(world.zoom(1) === 1.25, 'Vergrößern');
    assert(click(99, 240) === 'reader', 'Leser am vergrößerten Eingang');
    assert(world.zoom(-1) === 1, 'Verkleinern');
    world.zoom(1);
    assert(world.zoom(0) === 1, 'Ganze Karte');
    const before = canvas.toDataURL();
    await wait(160);
    assert(canvas.toDataURL() === before, 'Pause');
    const town = sample(308,54,60,8);
    world.update({site:'Sued', selected:''});
    assert(sample(308,54,60,8) !== town, 'Standort am Dachschild');
    const day = sample(62,42);
    world.update({hour:23});
    assert(sample(62,42) !== day, 'Nachtansicht');
    const glass = sample(101,285), reader = sample(76,253);
    world.update({offline:true});
    assert(reader !== sample(76,253), 'Leser zeigt Offlinezustand');
    world.update({offline:false, magnet:true, locked:false, alarm:true, emergency:true});
    assert(sample(101,285) === glass, 'Entriegelung allein öffnet keinen Türflügel');
    world.update({doorOpen:true});
    assert(sample(101,285) !== glass, 'Türflügel bei Offenmeldung');
    const room = sample(235,90,3,3);
    const person = {member_id:1, name:'Testgast'};
    world.update({people:[{...person, zone:'cardio'}]});
    assert(sample(235,90,3,3) !== room, 'Belegungsmarke');
    world.update({people:[{...person, zone:'course'}]});
    assert(sample(235,90,3,3) === room, 'Marke verlässt Cardio');
    world.update({site:'Nord', speed:2, emergency:false, doorOpen:false, alarm:false, locked:true});
    world.play({...person, allowed:true});
    await observe('Freigabe öffnet den Eingang', () => sample(101,285) !== glass);
    world.update({site:'Sued'});
    const exit = sample(543,263);
    world.play({...person, exit:true});
    await observe('Auslass am Seitenausgang', () => sample(543,263) !== exit);
    // Der bestehende Rückgabewert zählt die 26 Grundprüfungen. Zusätzliche
    // Identitäts- und Projektionstests brechen denselben Ablauf bei Fehler ab.
    const check = (v, title) => {if(!v)throw Error('Training auf der Karte · '+title)};
    const h = (kind,id) => {
      const p=world.locate(kind,id);
      check(p,kind+' nicht sichtbar');
      picked=null;
      canvas.dispatchEvent(new MouseEvent('click',{clientX:p.x,clientY:p.y}));
      check(picked&&picked[0]===kind&&picked[1]===id,'Ziel verwechselt · '+kind+' '+id);
    };
    const stationIds=['run1','run2','bike','rack','bells','bench','mat1','mat2','mat3'];
    const stations=stationIds.map((id,i)=>({
      id,zone:['cardio','weights','course'][Math.floor(i/3)],name:id,status:'free',queue:[]}));
    const fixture={guests:[],stations,elapsed:12};
    world.update({site:'Nord',speed:0,people:[],training:fixture});
    // 3.13 · Gebäude, Betriebsart und Uhr folgen ausschließlich dem gelieferten Zustand.
    world.update({unstaffed:true,hour:9,minute:12,signal:'normal',detection:'sensor'});
    const remote=sample(63,94,29,85),desk=sample(188,226,79,56);
    const clock=sample(320,203,39,13),porch=sample(134,305,48,13);
    world.update({minute:13});
    check(clock!==sample(320,203,39,13),'Minutenanzeige im Studio');
    world.update({minute:12,people:[{...person,zone:'desk'}]});
    check(clock===sample(320,203,39,13),'Empfangszähler lässt die Uhr frei');
    world.update({unstaffed:false,people:[]});
    check(remote!==sample(63,94,29,85),'Fassadenschild wechselt zum Team');
    check(desk!==sample(188,226,79,56),'Besetzte Theke');
    world.update({unstaffed:true,hour:22});
    check(porch!==sample(134,305,48,13),'Licht auf dem Gehweg bei Nacht');
    world.update({hour:9,minute:12});
    check(remote===sample(63,94,29,85)&&desk===sample(188,226,79,56),'Unbesetztes Studio wiederhergestellt');
    const empty=sample(96,118,46,54);
    const locked=stations.map(item=>({...item,status:'broken'}));
    world.update({training:{...fixture,stations:locked}});
    check(empty!==sample(96,118,46,54),'Defekt sichtbar');
    world.update({training:{...fixture,stations:stations.map(item=>({...item,status:'dirty'}))}});
    check(empty!==sample(96,118,46,54),'Verschmutzung sichtbar');
    const guests=stations.map((s,i)=>({
      member_id:i+1,name:'Testgast '+(i+1),zone:s.zone,phase:i<6?'train':'course',
      station:s.id,look:30083000+i,motivation:81
    }));
    const present={guests,stations:stations.map((s,i)=>({...s,status:'busy',member_id:i+1})),elapsed:13};
    const beforeDraw=JSON.stringify(present);
    world.update({training:present,people:guests});
    check(empty!==sample(96,118,46,54),'Sportler nicht dargestellt');
    const belt=sample(100,173,40,1),wheel=sample(222,159,15,15);
    world.update({speed:1});
    await observe('Laufband und Schwungrad in Bewegung',
      ()=>belt!==sample(100,173,40,1)&&wheel!==sample(222,159,15,15),check);
    world.update({speed:0});
    const paused=sample(96,130,148,49);
    await wait(140);
    check(paused===sample(96,130,148,49),'Gäste und Geräte halten gleichzeitig an');
    for(const id of stationIds)h('station',id);
    for(const g of guests)h('guest',g.member_id);
    world.focus('station','run1');world.zoom(1);world.focus('station','run1');
    h('station','run1');h('guest',1);
    world.zoom(0);
    const origin=world.locate('guest',1);
    canvas.dispatchEvent(new WheelEvent('wheel',{clientX:origin.x,clientY:origin.y,deltaY:-80,cancelable:true}));
    h('guest',1);
    world.zoom(0);
    key('t');check(picked[0]==='station','Tastaturwahl einer Station');
    key('g');check(picked[0]==='guest','Tastaturwahl eines Gastes');
    check(beforeDraw===JSON.stringify(present),'Darstellung hat den Spielstand verändert');
    const waiting={...guests[0],member_id:25,phase:'wait',look:332223};
    world.update({training:{...present,guests:guests.concat(waiting),stations:present.stations.map(s=>
      s.id==='run1'?{...s,queue:[25]}:s)}});
    h('guest',1);h('guest',25);h('station','run1');
    world.update({training:fixture,people:[],selected:''});
    check(!world.locate('guest',1)&&!world.locate('guest',25),'Gast nach Auschecken');
    check(empty===sample(96,118,46,54),'Gerät nach dem Besuch nicht wieder leer');
    const crowd=Array.from({length:500},(_,i)=>({...guests[0],phase:'idle',zone:'desk',station:null,member_id:i+1}));
    const target={type:'guest',id:433};
    world.update({training:{...fixture,guests:crowd},people:crowd,highlight:target});
    h('guest',433);
    world.focus('guest',433);
    for(let i=0;i<8;i++)world.zoom(1);
    const changed={...guests[8],member_id:433};
    world.update({training:{...fixture,guests:[changed]},people:[changed],highlight:target});
    h('guest',433);
    world.update({site:'Sued'});
    check(!world.locate('station','run1')&&!world.locate('guest',433),'Standortwechsel');
    return completed;
  } finally {
    if (world) world.destroy();
    canvas.remove();
  }
};
