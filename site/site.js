'use strict';
const one = selector => document.querySelector(selector);
const all = selector => Array.from(document.querySelectorAll(selector));

const menu = one('.burger');
function setMenu(open) {
  one('#nav').classList.toggle('open', open);
  menu.setAttribute('aria-expanded', String(open));
  menu.setAttribute('aria-label', open ? 'Menü schließen' : 'Menü öffnen');
  menu.querySelector('use').setAttribute('href', open ? '#close' : '#menu');
  if(open)one('#nav a')?.focus({preventScroll:true});
}
menu.addEventListener('click', () => setMenu(menu.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('click', event => { if (!menu.contains(event.target)) setMenu(false); });
document.addEventListener('focusin',event=>{
  if(menu.getAttribute('aria-expanded')==='true'&&!menu.contains(event.target)&&!one('#nav').contains(event.target)){
    setMenu(false);
  }
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    setMenu(false);
    menu.focus();
  }
});
const locations = [
  ['activity', 'Laufband gemeldet', 'Service prüft Gerät 03'],
  ['cal', 'Yoga am Abend', 'Noch ein Platz um 18:30 Uhr'],
  ['check', 'Zutritt bestätigt', 'Studio Nord · 17:40 Uhr'],
  ['phone', 'Training gespeichert', 'Rudern · 3 Sätze']
];
for (const button of all('[data-spot]')) {
  button.addEventListener('click', () => {
    const key = Number(button.dataset.spot);
    const [icon, label, note] = locations[key];
    const card = one('.notice');
    card.className = 'notice spot' + key;
    card.querySelector('use').setAttribute('href', '#' + icon);
    card.querySelector('strong').textContent = label;
    card.querySelector('small').textContent = note;
    for (const other of all('[data-spot]')) other.setAttribute('aria-pressed', String(other === button));
  });
}
const modules = [
  ['Wo die Buchung zählt',
    'Der Server prüft für jeden Vorgang Standort, Sitzung und Berechtigung. Bei zwei Anfragen auf den letzten Kursplatz bestätigt er genau eine Buchung.',
    ['Standortprofile mit Versionsverlauf','Sicherung und Wiederherstellung','Getrennte Rollen für Team und Mitglieder'],
    'Systemaufbau', 'Serveraufbau lesen', 'Buchungsjournal',
    ['cal','Yoga am Abend','Studio Nord · 18:30 Uhr','12 / 12'],
    [['17:40','Letzter Platz vergeben','Bestätigt'],['17:40','Zweite Anfrage','Ausgebucht'],['17:41','Warteliste gewählt','Platz 1']]],
  ['Ein Posteingang für das Team',
    'Ein Mitglied meldet ein defektes Laufband. Der Service sieht die Nachricht, prüft das Foto auf Abruf und beantwortet die Rückfrage im selben Gespräch.',
    ['Mitglieder und Verträge verwalten','Offene Beiträge und Teilzahlungen abgleichen','Aufgaben beider Standorte vergleichen'],
    'Funktionen', 'Praxisbeispiele lesen', 'Studioverwaltung',
    ['frontend','Laufband 03','Studio Nord · Cardio','Technik'],
    [['17:35','Hinweis eingegangen','Neu'],['17:38','Rückfrage gesendet','Service'],['17:46','Prüfung vereinbart','Morgen']]],
  ['Die Stoßzeit noch einmal erleben',
    'Steuere Gäste und Störungen im Simulator. Im digitalen Zwilling spulst du die aufgezeichnete Schicht zurück und vergleichst Freigabe, Durchgang und Personenzählung.',
    ['Schichten mit demselben Startwert wiederholen','Warteschlangen und Geräteausfälle beobachten','Zwei Entscheidungen im Zeitverlauf vergleichen'],
    'zwilling313', 'Zwilling ausprobieren', 'Zeitachse',
    ['time','Eingang','Studio Nord · Beispieltag','17:40'],
    [['16:35','Personenzählung','8 Personen'],['17:40','Leser','Freigabe'],['17:40','Durchgang','Doppelsignal']]],
  ['Vom Kursplan bis zum Training',
    'Mitglieder buchen einen Kurs, öffnen ihren eigenen Ausweis und sehen die Antwort des Teams. Die Offline-Vorschau nutzt feste Beispiele. Erst die gekoppelte Ansicht übermittelt Vorgänge an die Testverwaltung.',
    ['Kursplatz buchen oder Warteliste wählen','Übungen und Trainingsverlauf ansehen','Hinweis mit Foto an das Studio schicken'],
    'Mobil323', 'App und Plattformen', 'Mitgliederansicht',
    ['phone','Mein Abend','Studio Nord · Heute','Plan'],
    [['17:40','Kurs gebucht','Yoga'],['17:47','Antwort vom Team','Postfach'],['18:12','Rudern erfasst','3 Sätze']]]
];
function part(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
for (const btn of all('[data-module]')) {
  btn.addEventListener('click', () => {
    const [title, description, points, path, link, head, top, rows] = modules[Number(btn.dataset.module)];
    for (const item of all('[data-module]')) item.setAttribute('aria-pressed', String(btn === item));
    one('#mod-title').textContent = title;
    one('#mod-text').textContent = description;
    one('#bullets').replaceChildren(...points.map(p => part('li', p)));
    one('#mod-link').textContent = link;
    one('#mod-link').href = one('#mod-link').getAttribute('href').replace(/[^/]+\.md$/, path + '.md');
    one('#board').textContent = head;
    one('.summary use').setAttribute('href', '#' + top[0]);
    one('.summary strong').textContent = top[1];
    one('.summary small').textContent = top[2];
    one('.summary b').textContent = top[3];
    rows.forEach(([at, text, label], i) => {
      all('.row')[i].replaceChildren(part('time', at), document.createTextNode(text), part('b', label));
    });
  });
}
const scene = [
  ['Mitglieder-App', 'Elf von zwölf Plätzen sind vergeben. Du möchtest heute zum Yoga und buchst den letzten freien Platz.', 'Platz buchen'],
  ['Server', 'Deine Buchung ist bestätigt. Ein zweites Mitglied fragt zur selben Zeit an. Der Kurs ist jetzt voll. Das Mitglied kann sich bewusst für die Warteliste entscheiden.', 'Auf die Warteliste'],
  ['Empfang', 'Das zweite Mitglied steht auf Platz 1 der Warteliste. Du sagst kurzfristig ab und bittest den Empfang, deine Buchung zu stornieren.', 'Buchung stornieren'],
  ['Nachgerückt', 'Der Server vergibt den Platz an das wartende Mitglied. Der Kurs bleibt mit zwölf Personen belegt. Eine wiederholte Stornierung darf niemanden doppelt nachrücken lassen.', 'Storno wiederholen'],
  ['Ergebnis im Frontend', 'Ein Storno, einmal nachgerückt, zwölf bestätigte Plätze. Der gleichnamige Kurs im Simulator blieb davon unberührt.', 'Demo beenden']
];
const modal = one('#walk');
let step;
one('.seats').replaceChildren(...Array.from({length:12}, () => part('span', '')));
function showStep(value) {
  step = value;
  const [label, info, action] = scene[step];
  one('#perspective').textContent = label;
  one('#explain').textContent = info;
  one('#next').textContent = action;
  one('#fill').textContent = (step === 0 ? '11' : '12') + ' / 12';
  one('.seats').classList.toggle('free', step === 0);
  one('#reset').hidden = !step;
}
for (const trigger of all('.demo')) trigger.addEventListener('click', () => {
  showStep(0);
  modal.showModal();
  one('#next').focus();
});
one('#next').addEventListener('click', () => {
  if (step === scene.length - 1) modal.close();
  else showStep(step + 1);
});
one('#reset').addEventListener('click', () => {showStep(0); one('#next').focus();});
one('.close').addEventListener('click', () => modal.close());
modal.addEventListener('click', event => {
  if (event.target !== modal) return;
  const b = modal.getBoundingClientRect();
  if (event.clientX < b.left || event.clientX > b.right || event.clientY < b.top || event.clientY > b.bottom) modal.close();
});
one('#copy').addEventListener('click', async () => {
  const cmd = one('.command code');
  try {
    await navigator.clipboard.writeText(cmd.textContent);
    one('#copied').textContent = 'Startbefehl kopiert.';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(cmd);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    one('#copied').textContent = 'Befehl markiert. Bitte kopieren.';
  }
});

one('#app-tour').addEventListener('click', () => one('[data-module="3"]').click());

// Eigenständiges Kurzspiel. Es gibt keine Verbindung zu einem Studiobestand.
function shiftGame(stage) {
  const events = [
    {
      at: '17:40', place: 'Eingang',
      question: 'Eine Freigabe, zwei Durchgänge. Wie reagierst du?',
      choices: ['Ereignisse zusammen prüfen', 'Gleich eine Tageskarte berechnen'],
      best: 0, success: 'Ein zweites Signal beweist keinen zweiten Besuch. Dein Team klärt den Vorgang.',
      retry: 'Die Rechnung geht zu früh raus. Erst muss das Team das zweite Signal zuordnen.'
    }, {
      at: '17:48', place: 'Mitglieder-App',
      question: 'Ein Mitglied meldet ein ruckelndes Laufband. Was veranlasst du?',
      choices: ['Foto anfordern und abwarten', 'Gerät sperren und Service rufen'],
      best: 1, success: 'Das Laufband bleibt bis zur Prüfung gesperrt. Das Mitglied bekommt Rückmeldung.',
      retry: 'Während du auf das Foto wartest, bleibt das Gerät in Benutzung. Sperre es zuerst.'
    }, {
      at: '18:15', place: 'Kursbuchung',
      question: 'Beim letzten Yogaplatz bricht die Verbindung ab. Die App zeigt keine Bestätigung.',
      choices: ['Im Buchungsjournal nachsehen', 'Eine neue Buchung anlegen'],
      best: 0, success: 'Die Buchung war erfolgreich. Du kannst sie bestätigen, ohne einen neuen Auftrag anzulegen.',
      retry: 'Das System meldet „ausgebucht“. Im Journal steht schon die erste Buchung des Mitglieds.'
    }
  ];
  let answers = [], previous;
  const count = one('#shift-count');
  function button(label, action) {
    const b = part('button', label);
    b.type = 'button';
    b.addEventListener('click', action);
    stage.append(b);
  }
  function show(focus = true) {
    const i = answers.length;
    const event = events[i];
    stage.replaceChildren();
    count.textContent = event ? (i + 1) + ' / ' + events.length : 'Feierabend';
    if (event) {
      stage.append(part('h3', event.at + ' · ' + event.place), part('p', event.question));
      event.choices.forEach((label, choice) => button(label, () => {
        const ok = choice === event.best;
        answers.push({label, ok});
        stage.replaceChildren(part('h3', ok ? 'Gut gelöst!' : 'Das geht besser.'),
          part('p', ok ? event.success : event.retry));
        button(answers.length < events.length ? 'Weiter' : 'Schicht auswerten', () => show());
        stage.querySelector('button').focus();
      }));
    } else {
      const score = answers.filter(a => a.ok).length;
      stage.append(part('h3', score + ' von ' + events.length + ' gelöst'));
      if (previous !== undefined) stage.append(part('p', 'Letzte Runde · ' + previous + ' von ' + events.length));
      const list = document.createElement('ol');
      answers.forEach(({label, ok}, j) => list.append(part('li',
        events[j].at + ' · ' + label + (ok ? ' · Gelöst' : ' · Prüfen'))));
      stage.append(list);
      button('Noch einmal spielen', () => {
        previous = score;
        answers = [];
        show();
      });
    }
    if (focus) stage.querySelector('button').focus();
  }
  show(false);
}
shiftGame(one('#shift-stage'));
