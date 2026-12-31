/* Eigene Mitgliederoberfläche. Nimmt nur den angemeldeten Standort und die Mitglieder-API an. */
(()=>{
'use strict';
const {esc:E,icon:I,brand,day,call,toast,token,close,dialog,caught}=window.ui;
const native=window.clubNative;
const mobile=document.body.dataset.mobile==='1';
const root=document.querySelector('#root');
const studioName=d=>d.brand?.label||({Nord:'Studio Nord',Sued:'Studio Süd'})[d.site]||d.site;
const titles={home:'Start',courses:'Kurse',pass:'Studioausweis',help:'Hinweis',mail:'Postfach',plan:'Training'};
const names={home:'Start',courses:'Kurse',pass:'Ausweis',help:'Hinweis',mail:'Post',plan:'Training'};
const topics={device:'Gerät',course:'Kurs',payment:'Beitrag',complaint:'Beschwerde',other:'Nachfrage'};
const states={new:'Eingegangen',assigned:'In Arbeit',closed:'Erledigt'};
const rid=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const svg=p=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="${p}"/></svg>`;
const marks={
 help:svg('M7 20l-4 2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H8z M12 7v5 M12 15v.1'),
 home:I('home'),courses:I('courses'),pass:svg('M3 9V3h6v6zM15 9V3h6v6zM3 21v-6h6v6zM15 15h2v2h-2zM21 15v6h-5M12 12h1M3 12h3M12 21v-4'),
 mail:svg('M3 5h18v14H3zM3 6l9 7 9-7'),plan:svg('M5 8v8M2 10v4M8 5v14M19 8v8M22 10v4M16 5v14M8 12h8'),
 back:svg('M19 12H5M11 6l-6 6 6 6'),check:svg('M4 13l5 5L20 6')
};
const scene=`<svg viewBox="0 0 260 145" class="club-art" aria-hidden="true">
 <circle fill="#ffc16e" cx="173" cy="61" r="44"/>
 <path fill="#ffc16e" d="M92 36h39v2H92zM213 22h28v2h-28z"/>
 <path fill="#77d8bc" d="M0 123Q33 78 90 83T188 60T260 55V145H0"/>
 <path fill="#359485" d="M0 127Q35 72 114 87T214 85T260 61V148H0"/>
 <path fill="#12716d" d="M0 113Q62 89 119 100T260 89V145H0"/>
 <path fill="#a2f5c3" d="M1 145C49 114 95 120 165 113Q215 108 164 94Q229 110 194 114C144 123 67 124 44 145"/>
 <g fill="#093e40">${[[220,30,1.3],[201,62,.85],[246,51,1.2],[132,74,.5],[122,78,.4],[234,60,.9],[95,81,.32]].map(([x,y,k])=>`<path transform="translate(${x} ${y}) scale(${k})" d="M0 0l11 26h-5l10 19h-7l10 19H2v11h-4V64h-17l10-19h-7l10-19h-5Z"/>`).join('')}</g>
 <g transform="translate(145 63) rotate(9)" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round">
 <path stroke="#fecc8b" d="M3 13l-9-2-5 8M9 10l5 5 7-6M9 30l-1 13 3 2M-5 34l-12-5-3 2"/>
 <path stroke="#102b37" d="M0 23l10 6-1 5M1 24l-7 11-6-3" stroke-width="6"/>
 <path stroke="#ff764b" stroke-width="9" d="M7 11L1 22"/><circle fill="#ffe2ad" cx="10" cy="2" r="4.3"/>
 <path stroke="#102b37" d="M14 1Q7-6 6 3M5 0Q1-4-3 1"/>
 </g></svg>`;
let hidden=false,ticketEpoch=0;
let data,tab='home',activePass,busy=false,clock=null,sequence=0,mode='all';
const recovery=window.clubRecovery(async screen=>{tab=screen;mode='all';await update()});
const api=recovery.api;
const dateText=iso=>new Date(iso.slice(0,10)+'T12:00Z').toLocaleDateString('de-DE',{weekday:'short',day:'numeric',month:'short',timeZone:'UTC'});
const timeText=s=>dateText(s)+' · '+s.slice(11,16)+' Uhr';
const button=(k,label,cls='')=>`<button type="button" class="${cls}" data-move="${k}">${label}</button>`;
const section=(label,content,action='')=>`<section class="club-box"><div class="club-line"><h2>${label}</h2>${action}</div>${content}</section>`;
const status=x=>x.position?(x.waiting?'Warteplatz '+x.waiting:'Gebucht'):(x.booked>=x.capacity?'Warteliste':(x.capacity-x.booked)+' frei');
const glyph=key=>`<span class="club-glyph">${marks[key]}</span>`;
function course(x){
 const mine=x.position&&!x.waiting,wait=x.waiting||!x.position&&x.booked>=x.capacity;
 return `<button type="button" class="club-course" data-course="${x.id}">
   <span class="club-day">${dateText(x.starts).split(',')[0].replace('.','')}<b>${x.starts.slice(8,10)}</b></span>
   <span class="club-about"><b>${E(x.title)}</b><small>${E(timeText(x.starts))}</small><small>${E(x.coach)} · ${Math.min(x.booked,x.capacity)}/${x.capacity} belegt</small></span>
   <span class="club-tag ${mine?'mine':wait?'waiting':''}">${status(x)}</span></button>`
}
function calendar(){
 const d=data.at.slice(0,10);
 let dots='';
 for(let i=6;i>=0;i--){
  const date=new Date(d+'T12:00Z');date.setUTCDate(date.getUTCDate()-i);
  const iso=date.toISOString().slice(0,10),num=data.visits.find(x=>x.day===iso)?.visits||0;
  dots+=`<span class="${i===0?'today':''}" aria-label="${day(iso)} · ${num} Zutritte"><small>${['So','Mo','Di','Mi','Do','Fr','Sa'][date.getUTCDay()]}</small>
   <b class="${num?'visited':''}">${num?marks.check:date.getUTCDate()}</b></span>`
 }
 return section('Deine Woche',`<div class="club-days">${dots}</div><p class="club-hint">Bestätigte Zutritte · letzte sieben Tage</p>`,`<span class="club-label">${data.visits.length} von 7 Tagen</span>`)
}
// Die Studiohilfe ist nur eine lokale Vorbereitung. Zum Einreichen bleibt
// ausschließlich das bestehende, bestätigungspflichtige Postfach zuständig.
const lifebuoy=svg('M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M5 5l4 4M15 15l4 4M5 19l4-4M15 9l4-4');
function helpLink(){
 return button('help',lifebuoy+'<span><b>Studiohilfe</b><small>Zutritt, Gerät oder Räume</small></span>'+I('chev'),'ch-link')
}
const helpViews={
 entry:{name:'Zutritt',topic:'other',subject:'Hilfe am Eingang',icon:marks.pass,
   choices:['Ich sehe keinen QR-Code.','Der Leser reagiert nicht.','Der Zutritt wird abgelehnt.','Die Tür bleibt geschlossen.']},
 equipment:{name:'Gerät',topic:'device',subject:'Gerätemeldung',icon:marks.plan,
   label:'Gerät oder Nummer',hint:'z. B. Laufband 1',
   choices:['Das Gerät ruckelt.','Das Gerät startet nicht.','Ein Teil ist beschädigt.','Das Gerät ist verschmutzt.','Andere Störung am Gerät.']},
 room:{name:'Räume',topic:'complaint',subject:'Hinweis zum Studio',icon:marks.home,
   label:'Bereich',hint:'z. B. Umkleide',
   choices:['Bitte den Bereich reinigen.','Die Beleuchtung ist ausgefallen.','Ein Schließfach klemmt.','Die Lüftung funktioniert nicht.','Andere Störung im Studio.']}
};
const foyer=`<svg viewBox="0 0 150 122" class="ch-foyer" aria-hidden="true">
 <circle fill="#ffc16e" cx="105" cy="50" r="36"/>
 <path fill="#32a488" d="M1 122Q44 82 92 87T150 62V122"/>
 <path fill="#167467" d="M28 122L150 76V122"/>
 <path fill="#b9f1d8" d="M24 118V39L111 29V118"/>
 <path fill="#265b58" d="M111 29l27 9v80h-27"/>
 <path fill="#69c7ae" d="M17 33l96-11v9L17 43z"/>
 <path fill="#428c7a" d="M113 22l32 10v10l-32-11z"/>
 <path fill="#0b4746" d="M37 118V53l56-5v70z"/>
 <path fill="#5fbaaa" d="M42 117V58l20-2v61M67 117V56l21-2v63z"/>
 <path fill="#97e4ce" d="M42 92L62 69V56L42 79zm25-26L78 55l-11 1zm0 49l21-25V72L67 97z"/>
 <path fill="none" stroke="#154745" stroke-width="2" d="M58 81v13m13-13v13"/>
 <path fill="#0b4746" d="M96 68h10v15H96z"/><path fill="#ffc16e" d="M98 71h6v4h-6z"/>
 <path fill="#072f30" d="M0 122l24-7h112l14 7z"/>
 <path fill="#a3e6cf" d="M22 122l15-7h56l13 7z"/>
 <path fill="#1e665d" d="M120 117V91h3v26z"/><path fill="#71c99e" d="M110 101l13-38 11 38z"/>
 <path stroke="#bafbd5" stroke-width="1.8" d="M20 14h10m-5-5v10M53 8h6m-3-3v6"/>
</svg>`;
function entranceNote(){
 const item=data.passes.find(x=>x.id===activePass);
 if(!item)return '<p>Kein Vertrag hinterlegt. Prüfe dein Konto im Mitgliederportal.</p>';
 const advice={
   'Erstzahlung offen':'Bitte prüfe den ersten Beleg im Portal.',
   'Heute nicht aktiv':'Prüfe Vertragszeitraum und Ruhezeiten im Portal.',
   'Besuche aufgebraucht':'Prüfe die verfügbaren Besuche im Portal.'
 };
 const note=item.reason?E(item.reason)+'. '+(advice[item.reason]||'Prüfe deinen Vertrag im Portal.'):
    item.network?'Zusätzlich ist ein Partner-Check-in nötig. Prüfe die Verknüpfung im Portal.':
    'Ein QR-Code gilt für einen Scan und höchstens 60 Sekunden. Erst beim Scan wird der Zutritt geprüft.';
 return `<div class="club-line"><b>${E(item.title)}</b>${button('pass','Zum Ausweis','club-link')}</div>
    <small>Tarifzeit · ${E(item.hours.join(' – '))} Uhr</small><p>${note}</p>`
}
function help(){
 return `<article class="ch-head">${foyer}<h2>Was ist dir aufgefallen?</h2>
   <p>Melde eine Störung direkt an dein Studioteam.</p></article>
   <div class="ch-tabs" role="group" aria-label="Art der Anfrage">${Object.entries(helpViews).map(([k,v])=>
    `<button type="button" data-assist="${k}" aria-pressed="${k==='entry'}">${v.icon}${v.name}</button>`).join('')}</div>
   <div id="ch-panel"></div>
   <p class="ch-disclaimer">Kein Notruf. Das Postfach wird nicht ständig überwacht. Bei akuter Gefahr nutze den örtlichen Notruf.</p>`
}
// Eine einzige verkleinerte Pixelkopie bleibt beim jeweiligen Entwurf.
// Weder Dateipfade noch Dateiname, GPS, Kamerakennung oder EXIF werden übertragen.
const cameraIcon=svg('M3 7h4l2-3h6l2 3h4v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 0 1 8 0');
const albumIcon=svg('M3 4h18v16H3z M3 16l5-5 5 5 3-3 5 5 M16 8a1.2 1.2 0 1 1-2.4 0 1.2 1.2 0 0 1 2.4 0');
let stopCamera=()=>{},endCapture=()=>{},cameraReply=null;
const androidOffline=location.href.startsWith('file:///android_asset/');
if(androidOffline||native?.attached)window.gymPhotoTaken=url=>{
  const reply=cameraReply;
  cameraReply=null;
  if(reply)reply(url)
};
function photoPixels(source){
 const w=source.videoWidth||source.naturalWidth||source.width,h=source.videoHeight||source.naturalHeight||source.height;
 if(!w||!h||w*h>36000000||Math.max(w,h)>12288)throw Error('Auflösung');
 const scale=Math.min(1,320/Math.max(w,h),240/Math.min(w,h));
 const canvas=document.createElement('canvas'),width=canvas.width=Math.max(1,Math.round(w*scale)),height=canvas.height=Math.max(1,Math.round(h*scale));
 const ctx=canvas.getContext('2d',{alpha:false});
 ctx.fillStyle='#fff';ctx.fillRect(0,0,width,height);
 ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
 ctx.drawImage(source,0,0,width,height);
 const pixels=ctx.getImageData(0,0,width,height).data;
 let bytes='';
 for(let i=0;i<pixels.length;i+=4)bytes+=String.fromCharCode(pixels[i],pixels[i+1],pixels[i+2]);
 return {data:{width,height,rgb:btoa(bytes).replace(/\//g,'_').replace(/\+/g,'-')},url:canvas.toDataURL('image/png')}
}
async function fromFile(file){
 if(!file.size||file.size>12*1024*1024)throw Error('Größe');
 const b=new Uint8Array(await file.slice(0,12).arrayBuffer());
 const jpeg=b[0]===255&&b[1]===216&&b[2]===255;
 const png=[137,80,78,71,13,10,26,10].every((v,i)=>b[i]===v);
 const webp=String.fromCharCode(...b.slice(0,4))==='RIFF'&&String.fromCharCode(...b.slice(8))==='WEBP';
 if(!jpeg&&!png&&!webp)throw Error('Bildformat');
 // Neutrale Dekodierung. Ein deklariertes SVG kommt nie als HTML oder Bildquelle in die Seite.
 const bitmap=file.slice(0,file.size,jpeg?'image/jpeg':png?'image/png':'image/webp');
 if(window.createImageBitmap){
   const image=await createImageBitmap(bitmap);
   try{return photoPixels(image)}finally{image.close()}
 }
 const image=new Image();
 await new Promise((ok,no)=>{
   const reader=new FileReader();
   reader.onerror=no;image.onerror=no;image.onload=ok;
   reader.onload=()=>{image.src=reader.result};
   reader.readAsDataURL(bitmap)
 });
 return photoPixels(image)
}
function samplePanel(){
 const c=document.createElement('canvas');c.width=320;c.height=198;
 const g=c.getContext('2d');
 function rect(x,y,w,h,fill){g.fillStyle=fill;g.fillRect(x,y,w,h)}
 function label(x,y,size,text,color){g.fillStyle=color;g.font='bold '+size+'px sans-serif';g.fillText(text,x,y)}
 rect(0,0,320,198,'#93b7b0');rect(14,0,292,198,'#223b44');
 rect(26,12,268,114,'#0e2429');rect(39,42,242,70,'#192e33');
 label(39,32,12,'LAUFBAND  01','#d5ecdc');label(216,32,11,'BEISPIEL','#ffc673');
 label(50,91,36,'E 04','#ffb85b');label(155,76,15,'STOPP','#ffb85b');label(155,96,12,'Service prüfen','#fef1d9');
 for(const [x,color,mark] of [[52,'#385965','–'],[107,'#385965','+'],[222,'#ee765b','■'],[267,'#46bc97','▶']]){
   g.fillStyle=color;g.beginPath();g.arc(x,158,17,0,Math.PI*2);g.fill();label(x-6,164,16,mark,'white')
 }
 return photoPixels(c)
}
function attachPhoto(form){
 const box=form.querySelector('.ch-photo'),find=s=>box.querySelector(s),send=form.querySelector('button.primary');
 const bareHost=window.clubDemo&&androidOffline&&!window.GymCamera?.choosePhoto;
 box.innerHTML=`<div class="club-line"><b>Foto <span>· optional</span></b><small>1 Bild</small></div>
   <div class="ch-picture" hidden>
    <img alt="Vorschau des ausgewählten Bildes"><button type="button" data-pic="remove">Entfernen</button>
   </div>
   <div class="ch-controls${bareHost?' ch-solo':''}">
    <button type="button" data-pic="camera">${cameraIcon}Kamera</button>
    <button type="button" data-pic="choose"${bareHost?' hidden':''}>${albumIcon}Bild wählen</button>
   </div>
   <input hidden type="file" accept="image/*" capture="environment" data-camera aria-label="Foto aufnehmen">
   <input hidden type="file" accept="image/jpeg,image/png,image/webp" data-album aria-label="Bild auswählen">
   <div class="ch-live" hidden>
     <video muted playsinline aria-label="Kameravorschau"></video>
     <div class="ch-controls"><button type="button" data-pic="shoot" disabled>${cameraIcon}Aufnehmen</button>
     <button type="button" data-pic="cancel">Abbrechen</button></div>
   </div>
   ${window.clubDemo?'<button type="button" data-pic="demo">Beispielbild testen</button>':''}
   <small role="status" aria-live="polite"></small>
   <small>${bareHost?'Die Systemkamera öffnet sich erst nach deiner Auswahl. ':''}Nur das Problem zeigen. Keine Personen oder Zugangscodes. Keine Aufnahmen in Umkleiden und Duschen.</small>`;
 const action=k=>find('[data-pic='+k+']'),controls=find('.ch-controls'),video=find('video'),live=find('.ch-live');
 const image=find('img'),preview=find('.ch-picture'),note=find('[role=status]'),snap=action('shoot');
 let pending=0,picture=null,stream=null;
 function wait(on){
   send.disabled=on;
   for(const k of ['camera','choose','demo','remove'])if(action(k))action(k).disabled=on
 }
 function display(next){
   picture=next;preview.hidden=!picture;
   if(picture){
     image.src=picture.url;
     note.textContent=picture.data.width+' × '+picture.data.height+' Pixel · ohne Dateidaten'
   }else{
     image.removeAttribute('src');note.textContent='Foto entfernt.'
   }
 }
 function stop(){
   ++pending;
   if(stream)stream.getTracks().forEach(t=>t.stop());
   stream=null;video.srcObject=null;live.hidden=true;snap.disabled=true;controls.hidden=false;
   wait(false);
   if(!picture)note.textContent='';
   if(stopCamera===stop)stopCamera=()=>{};
   if(endCapture===stop){cameraReply=null;endCapture=()=>{}}
 }
 function current(id){return pending===id&&form.isConnected}
 for(const input of box.querySelectorAll('input')){
   input.onchange=async()=>{
     const file=input.files[0];input.value='';
     if(!file||!form.isConnected)return;
     const id=++pending;wait(true);endCapture=stop;note.textContent='Bild wird vorbereitet …';
     try{
       const next=await fromFile(file);
       if(current(id))display(next)
     }catch{
       if(current(id))note.textContent='Bild nicht lesbar. Bitte JPEG, PNG oder WebP bis 12 MB und 36 Megapixel wählen.'+(picture?' Das bisherige Bild bleibt erhalten.':'')
     }finally{if(current(id)){wait(false);endCapture=()=>{}}}
   }
 }
 action('choose').onclick=()=>{
   if(native?.attached&&window.GymCamera?.choosePhoto)systemPicker('choosePhoto');
   else find('[data-album]').click()
 };
 action('remove').onclick=()=>display(null);
 if(action('demo'))action('demo').onclick=()=>display(samplePanel());
 function systemPicker(method){
     if(!window.GymCamera?.[method]){note.textContent='Keine Kamera verfügbar. Du kannst das Beispielbild testen.';return}
     const id=++pending;wait(true);endCapture=stop;
     const fail=()=>{if(current(id)){stop();note.textContent='Foto nicht verfügbar. Du kannst ohne Bild fortfahren.'}};
     cameraReply=url=>{
       if(!current(id))return;
       if(url===null){stop();return}
       if(typeof url!=='string'||url.length>3000000||!/^data:image\/jpeg;base64,\/9j\/[a-zA-Z0-9+\/=]+$/.test(url)){fail();return}
       const img=new Image();
       img.onerror=fail;
       img.onload=()=>{
         if(!current(id))return;
         try{const photo=photoPixels(img);stop();display(photo)}catch{fail()}
       };
       img.src=url
     };
     try{window.GymCamera[method]()}catch{fail()}
 }
 action('camera').onclick=async()=>{
   if(bareHost||(native?.attached&&window.GymCamera?.takePhoto)){
     systemPicker('takePhoto');return
   }
   if(native?.attached||!navigator.mediaDevices?.getUserMedia){
     find('[data-camera]').click();return
   }
   const id=++pending;
   stopCamera=stop;wait(true);live.hidden=false;controls.hidden=true;
   note.textContent='Warte auf Kamerafreigabe …';
   try{
     const s=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});
     if(!current(id)||document.hidden||hidden){s.getTracks().forEach(t=>t.stop());if(current(id))stop();return}
     stream=s;
     s.getVideoTracks().forEach(t=>t.onended=()=>{if(current(id))stop()});
     video.onloadeddata=()=>{if(current(id)){snap.disabled=false;note.textContent='Noch kein Foto aufgenommen.'}};
     video.srcObject=s;
     await video.play()
   }catch{
     if(current(id)){stop();note.textContent='Kamera nicht verfügbar. Du kannst ein Bild auswählen oder ohne Foto fortfahren.'}
   }
 };
 snap.onclick=()=>{
   try{const photo=photoPixels(video);stop();display(photo)}
   catch{stop();note.textContent='Aufnahme nicht möglich. Bitte ein anderes Bild wählen.'}
 };
 action('cancel').onclick=stop;
 return {value:()=>picture,stop}
}
function photoReview(picture){
 return picture?`<div class="ch-review"><img src="${picture.url}" alt="Beigefügtes Foto"><small>Dieses Bild gehört zum Hinweis.</small></div>`:''
}

function bindHelp(){
 const panel=document.getElementById('ch-panel');
 const tabs=root.querySelectorAll('[data-assist]');
 const drafts=new Map();
 function select(k){
   stopCamera();endCapture();
   tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.assist===k)));
   if(drafts.has(k)){
     panel.textContent='';panel.append(drafts.get(k));return
   }
   const v=helpViews[k];
   panel.innerHTML=`<form id="ch-form" class="club-box">
    ${k==='entry'?`<section class="ch-note">${entranceNote()}</section>`:''}
    <label>Was ist passiert?<select name="issue" required><option value="">Bitte auswählen</option>
     ${v.choices.map(x=>`<option value="${E(x)}">${E(x)}</option>`).join('')}</select></label>
    ${v.label?`<label>${v.label}<input name="place" type="text" maxlength="48" required placeholder="${v.hint}" autocomplete="off"></label>`:''}
    <label>Ergänzung (optional)<textarea name="details" maxlength="480" rows="2" placeholder="Zeitpunkt oder genauere Beobachtung"></textarea></label>
    <section class="ch-photo" aria-label="Foto zum Hinweis"></section>
    <small>Nur Testdaten. Keine Namen, Karten- oder Zugangscodes eintragen.</small>
    <button class="primary" type="submit">${marks.mail}${window.clubDemo?'Demo-Vorschau':'Nachricht prüfen'}</button>
    <small>${window.clubDemo?'Offline · Kein Versand, keine Speicherung.':'Empfänger · Studioteam '+E(studioName(data))}</small>
   </form>`;
   const form=panel.querySelector('form');
   drafts.set(k,form);
   const place=form.elements.place,attachment=attachPhoto(form);
   if(place)place.oninput=()=>place.setCustomValidity('');
   form.onsubmit=e=>{
     e.preventDefault();
     if(!form.isConnected||busy||form.querySelector('button.primary').disabled||!form.reportValidity())return;
     const picture=attachment.value();
     const location=place?.value.trim();
     if(place&&!location){place.setCustomValidity('Bitte eine Bezeichnung eingeben.');place.reportValidity();return}
     const detail=form.elements.details.value.trim();
     const subject=location?v.subject+' · '+location:v.subject;
     const body=[form.elements.issue.value,detail,'Stand der App · '+day(data.at)+' · '+data.at.slice(11,16)+' Uhr'].filter(Boolean).join('\n');
     if(window.clubDemo){
       dialog('Vorschau · '+studioName(data),`<div class="stack"><b>${E(subject)}</b><p class="club-text ch-preview">${E(body)}</p>${photoReview(picture)}<p>Diese Demo sendet nichts. Mit dem Testmanager würdest du die Nachricht vor dem Einreichen noch einmal bearbeiten können.</p><button data-close>Zurück zur Studiohilfe</button></div>`);
     }else compose({topic:v.topic,subject,body},picture)
   }
 }
 for(const b of tabs)b.onclick=()=>{
   if(!busy&&b.getAttribute('aria-pressed')!=='true')select(b.dataset.assist)
 };
 select('entry')
}

function home(){
 const next=data.courses.find(x=>x.position)||data.courses[0];
 const pass=data.passes.find(x=>x.id===activePass);
 const m=data.mailbox.items.find(item=>item.unread)||data.mailbox.items[0];
 const card=`<article class="club-hero">
   ${scene}<small>${E(studioName(data))} · Studioausweis</small>
   <h2>${pass?E(pass.title):'Mein Studio'}</h2>
   <p>${pass?E(pass.reason||pass.hours.join(' – ')+' Uhr'):'Kein Vertrag hinterlegt'}</p>
   ${button('pass',marks.pass+' Zum Ausweis','club-key')}
  </article>`;
 const latest=data.mailbox.unreadTotal?`<b>Neue Antworten</b><small>${data.mailbox.unreadTotal} ungelesen · Auch ältere Nachrichten prüfen</small>`:m?`<b>${E(m.subject)}</b><small>${m.unread?'Neue Antwort':m.state==='closed'?'Erledigt':m.waiting?'Rückfrage gesendet':m.reply?'Antwort vom Studio':states[m.state]} · ${day(m.lastAt||m.received)}</small>`:
  '<b>Frage ans Studio</b><small>Zum Beispiel ein Gerät melden</small>';
 return `<div class="club-grid"><div>${card}${helpLink()}${clubInterval.shortcut()}${calendar()}</div><div>
  ${section(next?.position?'Dein nächster Kurs':'Nächster Kurs',next?course(next):'<p>Zurzeit sind keine Kurse geplant.</p>',button('courses','Alle '+I('chev'),'club-link'))}
  <section class="club-box club-actions">
   ${button('plan',glyph('plan')+`<span><b>Dein Training</b><small>${window.clubDemo?'Beispielverlauf und Intervalltraining':data.plan?'Tagebuch und Plan vom '+day(data.plan.created):'Training starten und Übungen eintragen'}</small></span>`+I('chev'))}
   ${button('mail',glyph('mail')+'<span>'+latest+'</span>'+I('chev'))}
   ${button('privacy',glyph('pass')+'<span><b>Meine Daten</b><small>Auskunft und Löschantrag</small></span>'+I('chev'))}
  </section></div></div>`
}
function courses(){
 const all=mode==='all',list=data.courses.filter(x=>all||x.position);
 return `<div class="club-switch">${button('all','Alle Termine',all?'chosen':'')+button('mine','Meine Buchungen',all?'':'chosen')}</div>
  <section class="club-box">${list.map(course).join('')||'<p>Keine passenden Termine.</p>'}</section>
  <p class="club-hint">Bei einer Absage rückt die erste Person auf der Warteliste nach. Gesamtzahl und eigener Platz werden beim Aktualisieren neu geladen.</p>`
}
function pass(){
 const item=data.passes.find(x=>x.id===activePass);
 if(!item)return section('Kein Vertrag','<p>Tarife findest du im Mitgliederportal.</p>')+helpLink();
 const hint=item.network?'Firmenfitness erfordert zusätzlich den Partner-Check-in. Verknüpfung im Mitgliederportal prüfen.':'Die Entscheidung fällt beim Scan am Eingang.';
 return section('Deine Mitgliedskarte',`<label>Vertrag<select id="club-contract">${data.passes.map(x=>`<option value="${x.id}" ${x.id===activePass?'selected':''}>${E(x.title)} · V-${x.id}</option>`).join('')}</select></label>
  <p>${E(studioName(data))} · ${E(item.hours.join(' – '))} Uhr</p>
  <p class="club-hint">${day(item.start)} – ${item.end?day(item.end):'unbefristet'}${item.visits>=0?' · '+item.visits+' Besuch(e) übrig':''}</p>
  <div id="club-ticket">${item.reason?`<p>${E(item.reason)}</p>`:ticketButton()}</div>
  <p class="club-hint">${hint} Der Code ist einmalig und maximal 60 Sekunden gültig. Beim Verlassen der Ansicht wird er ausgeblendet.</p>`)+helpLink()
}
function ticketButton(){return window.clubDemo?'<p class="club-label">Demo · kein Zutrittscode</p>':button('issue',marks.pass+' QR-Code anzeigen','primary')}
function stopTicket(){
 ticketEpoch++;clearInterval(clock);clock=null;
 const field=document.getElementById('club-ticket');
 if(field?.querySelector('svg[role=img]'))field.innerHTML=ticketButton()
}
async function issue(){
 const field=document.getElementById('club-ticket'),start=Date.now();
 const stamp=ticketEpoch;
 const q=await call('access.issue',{contract_id:activePass});
 if(!field.isConnected||document.hidden||hidden||stamp!==ticketEpoch)return;
 field.innerHTML=modules.access.matrix(q.qr)+'<p class="club-label"></p>';
 function tick(){
  const left=Math.ceil((start+q.ttl*1000-Date.now())/1000);
  if(!field.isConnected||left<=0||document.hidden){stopTicket();return}
  field.querySelector('p').textContent='Testcode · noch bis zu '+left+' s'
 }
 clock=setInterval(tick,250);tick()
}
function plan(){
 return window.clubWorkout.render(data)+calendar()+button('compose',marks.mail+' Studio fragen','club-wide')
}
function messages(){
 const box=data.mailbox;
 const extra=box.only?button('allMail','Alle Nachrichten','club-wide'):
  box.unreadTotal?button('unreadMail','Ungelesene Antworten ('+box.unreadTotal+')','club-wide'):'';
 return helpLink()+extra+window.clubMail.render(box,data)
}
function draw(){
 stopCamera();endCapture();clubInterval.detach();stopTicket();
 const target=document.getElementById('club-content');
 const label=titles[tab]||'Meine Daten';
 const headline=tab==='home'?'Hallo, '+E(data.firstName)+'!':label;
 const nav=Object.keys(titles).map(k=>`<button type="button" data-tab="${k}" ${tab===k?'aria-current="page"':''}><span>${marks[k]}${k==="mail"&&(data.mailbox.unreadTotal||data.mailbox.items.some(x=>x.unread))?'<i class="mail-dot" aria-label="Neue Antwort"></i>':""}</span>${names[k]}</button>`).join('');
 window.gymTheme(root,data.brand);
 root.innerHTML=`<header>${window.gymBrand(data.brand)}<div class="club-line"><span class="club-label">${window.clubDemo?"Offline-Demo":native?"App-Test":mobile?"Verbunden":"Vorschau"}</span>${button('refresh',I('refresh')+'<span class="club-sr">Aktualisieren</span>','club-round')}</div></header>
   <div class="club-scope ${tab==='home'?'wide':''}" id="club-content">
   <p class="club-kicker">${E(studioName(data))} · ${E(timeText(data.at))}</p><h1>${headline}</h1>
   ${{home,courses,plan,mail:messages,pass,help,privacy:()=>window.clubPrivacy.render(data)}[tab]()}
   <footer>${mobile?'<span>Lokaler Gerätetest</span>':'<a href="/">'+marks.back+' Zum Portal</a>'}${window.clubDemo?button('exit',native.attached?'Demo beenden':'Demo neu starten','club-link'):button('logout',I('logout')+' Abmelden','club-link')}</footer></div>
   <nav aria-label="Mitglieder-App">${nav}</nav>`;
 if(!target||target.dataset.screen!==tab)window.scrollTo(0,0);
 document.querySelector('#club-content').dataset.screen=tab;
 document.title=(data.brand?.name||'ShapeMyGym')+' · '+label;
 if(tab==='help')bindHelp();
 recovery.remind();
 const helpers={data,api,update,run,compose,move};
 if(tab==='privacy')window.clubPrivacy.bind(helpers);
 if(tab==='mail')window.clubMail.bind(helpers);
 if(tab==='plan')window.clubWorkout.bind(helpers)
}
async function update(){
 const n=++sequence,answer=await api('home');
 if(n!==sequence)return;
 data=answer;
 if(!data.passes.some(x=>x.id===activePass))activePass=data.passes[0]?.id;
 draw()
}
function confirmCourse(x){
 const intent=x.position?'cancel':x.booked>=x.capacity?'wait':'book';
 const label={cancel:x.waiting?'Warteliste verlassen':'Buchung absagen',wait:'Auf die Warteliste',book:'Platz buchen'}[intent];
 const note=intent==='wait'?'Der Kurs ist voll. Bei einer Absage rückst du automatisch nach.':
  intent==='cancel'?'Dein Platz wird freigegeben.':x.capacity-x.booked+' Plätze verfügbar.';
 const fixed=x.position&&!x.waiting;
 const save=fixed?'<button id="club-calendar">Kursbeginn als Kalenderdatei</button><small>Einmaliger Export ohne Endzeit. Bei Absage bitte selbst aus dem Kalender löschen.</small>':'';
 const m=dialog(fixed?'Deine Buchung':label,`<div class="stack"><h3>${E(x.title)}</h3><p>${E(timeText(x.starts))} · ${E(x.coach)}</p>${save}<p>${fixed?"Bei Absage wird dein Platz freigegeben.":note}</p>
   <button id="club-confirm" class="primary">${label}</button><button data-close>Zurück</button></div>`);
 if(fixed)m.querySelector('#club-calendar').onclick=()=>run(async()=>{
   const ics=await api('calendar',{id:x.id,revision:x.revision});
   if(m.open)await ui.download('ShapeMyGym-Kurs-'+x.id+'.ics',ics.content,'text/calendar;charset=utf-8')
 });
 const request_id=rid();
 m.querySelector('#club-confirm').onclick=()=>run(async()=>{
  await api('booking',{id:x.id,revision:x.revision,intent,request_id});close();await update();
  toast(intent==='cancel'?'Abgemeldet.':intent==='wait'?'Auf der Warteliste.':'Platz gebucht.')
 })
}
function compose(prepared,picture){
 const m=dialog('Nachricht ans Studio',`<form id="club-form" class="stack">
  <label>Thema<select name="topic">${Object.entries(topics).filter(([v])=>!picture||['other','device','complaint'].includes(v)).map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select></label>
  <label>Betreff<input name="subject" required maxlength="100" placeholder="z. B. Laufband 1"></label>
  <label>Nachricht<textarea name="body" required rows="5" maxlength="2000" placeholder="Was möchtest du uns mitteilen?"></textarea></label>
  ${picture?photoReview(picture)+'<label class="check ch-consent"><input type="checkbox" required>Ich möchte dieses Foto mitsenden. Es zeigt keine Personen oder privaten Daten.</label>':''}
  <small>Die Nachricht geht an das Team in ${E(studioName(data))}. Nur Testdaten verwenden.</small>
  <button class="primary">Im Studio einreichen</button></form>`);
 const form=m.querySelector('form');
 if(prepared){
   for(const [field,value] of Object.entries(prepared))form.elements[field].value=value;
   const reminder=document.createElement('div');
   reminder.setAttribute('role','status');reminder.className='ch-similar';
   const message=document.createElement('span'),review=document.createElement('button');
   review.type='button';review.textContent='Zum Postfach';
   review.onclick=()=>{if(!busy){close();run(()=>move('mail'))}};
   reminder.append(message,review);
   form.prepend(reminder);
   // Der Abgleich betrifft nur bereits geladene eigene Gespräche. Er sperrt keine neue Anfrage.
   const match=()=>{
     const key=(topics[form.elements.topic.value]+' · '+form.elements.subject.value.trim()).toLowerCase();
     const found=data.mailbox.items.find(item=>item.state!=='closed'&&item.subject.toLowerCase()===key);
     reminder.hidden=!found;
     if(found)message.textContent='Schon gemeldet? Zu diesem Betreff ist eine Anfrage vom '+day(found.received)+' offen.'
   };
   form.addEventListener('input',match);match()
 }
 let last,key;
 form.onsubmit=e=>{
   e.preventDefault();
   if(!form.reportValidity()||!form.isConnected||!m.open)return;
   const values=ui.form(form),signature=JSON.stringify(values);
   if(picture)values.photo=picture.data;
   if(last!==signature){key=rid();last=signature}
   run(async()=>{await api('message',{...values,request_id:key});close();tab='mail';await update();toast('Im Posteingang des Studios erfasst.')})
 }
}
async function run(fn){
 if(busy)return;
 busy=true;root.setAttribute('aria-busy','true');
 try{await fn()}catch(err){caught(err)}
 finally{busy=false;root.setAttribute('aria-busy','false')}
}
async function move(k){
 if(k==='interval'){clubInterval.prefer();k='plan'}
 if(titles[k]||k==='privacy'||k==='help'){tab=k;mode='all';return draw()}
 if(k==='mine'||k==='all'){mode=k;return draw()}
 if(k==='issue')return issue();
 if(k==='compose')return compose();
 if(k==='refresh')return update();
 if(k==='allMail')return update();
 if(k==='unreadMail'||k==='more'){
   const box=data.mailbox,only=k==='unreadMail'||box.only,n=sequence;
   const page=await api('inbox',{...(only?{unreadOnly:true}:{}),...(k==='more'?{before:box.next}:{})});
   if(n!==sequence||box!==data?.mailbox)return;
   data.mailbox={...box,only,items:k==='more'?[...box.items,...page.items]:page.items,next:page.next};
   if(only&&!page.next)data.mailbox.unreadTotal=data.mailbox.items.filter(x=>x.unread).length;
   return draw()
 }
 if(k==='exit'&&native)return native.exit();
 if(k==='logout'){
   clubInterval.clear();stopTicket();await call('logout');ui.auth('','Nord');if(native)native.exit();else location.replace('/')
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b)return;
 if(b.hasAttribute('data-close'))return close();
 if(b.dataset.course)return run(()=>confirmCourse(data.courses.find(x=>x.id===Number(b.dataset.course))));
 const k=b.dataset.tab||b.dataset.move;
 if(k)run(()=>move(k))
});
document.addEventListener('change',e=>{if(e.target.id==='club-contract'){activePass=Number(e.target.value);draw()}});
document.addEventListener('visibilitychange',()=>{if(document.hidden){stopCamera();stopTicket();clubInterval.freeze()}});
window.addEventListener('pagehide',()=>{stopCamera();endCapture();clubInterval.clear();stopTicket();close();root.textContent=''});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
function reconnect(){
 stopCamera();endCapture();clubInterval.clear();
 tab='home';mode='all';recovery.reset();stopTicket();++sequence;data=null;activePass=null;close();
 ui.auth('','Nord');
 window.gymTheme(root,null);
 root.innerHTML=`<header>${brand}<span class="club-label">Gerätetest</span></header>
   <section class="pair-start">
   <article class="club-hero">${scene}<small>Mitglieder-App</small><h1>Dein Studio<br>für unterwegs.</h1></article>
   ${native||location.protocol==='https:'?`<form id="direct-app" class="club-box stack">
    <h2>Mitglied anmelden</h2>
    <p>Für registrierte Testkonten. Die Anmeldung bleibt bis zu einer Stunde aktiv, auch wenn du das Portal schließt.</p>
    <label>Anmeldename<input name="login" maxlength="48" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>
    <label>Kennwort<input name="password" maxlength="256" type="password" autocomplete="current-password" required></label>
    <label>Gerätename<input name="label" maxlength="36" required value="Mein Testgerät"></label>
    <button class="primary club-wide" type="submit">Anmelden ${I('chev')}</button>
   </form>`:''}
   <form id="link-app" class="club-box">
    <h2>App verbinden</h2>
    <p>Öffne im Mitgliederportal „Geräte koppeln“ und erstelle einen Einmalcode.</p>
    <label>Einmalcode<input name="code" placeholder="00000 00000" inputmode="numeric" autocomplete="off" maxlength="11" pattern="[0-9]{5} ?[0-9]{5}" required></label>
    <button type="submit" class="primary club-wide">Verbinden ${I('chev')}</button>
   </form>
   <p class="club-hint">Lokaler Testzugang. Der Code gilt drei Minuten und kann einmal verwendet werden.</p>
   ${native?button('exit','Zurück zur App-Auswahl','club-wide'):''}
   </section>`;
 for(const form of root.querySelectorAll('form'))form.onsubmit=e=>{
   e.preventDefault();
   run(async()=>{
     const direct=form.id==='direct-app';
     const payload=direct?ui.form(form):{code:form.elements.code.value.replace(' ','')};
     if(direct)form.elements.password.value='';
     const r=await call(direct?'devices.signin':'devices.activate',payload);
     ui.auth(native?'connected':r.device,'');
     if(native)await update();else location.replace('/')
   })
 }
}
window.fitLogin=mobile?reconnect:()=>location.replace('/');
if(native){
 window.shapemygymNativeBack=()=>{
   if(document.querySelector('#modal').open){close();return true}
   if(tab==='help'&&root.querySelector('.ch-live:not([hidden])')){stopCamera();return true}
   if(busy)return true;
   if(data&&tab!=='home'){move('home');return true}
   return false
 };
 window.shapemygymNativeLifecycle=state=>{
   hidden=state!=='resume';if(hidden){stopCamera();stopTicket();clubInterval.freeze()}
 }
}
run(async()=>{
 if(native){
   try{ui.auth(await native.boot()?'connected':'','')}
   catch{
     root.innerHTML='<section class="pair-start"><p>App konnte nicht gestartet werden. Bitte zur Auswahl zurückkehren.</p>'+button('exit','Zurück')+'</section>';
     return
   }
 }
 if(!token()){window.fitLogin();return}
 try{await update();if(recovery.open())recovery.present()}catch(err){
   if(token())root.insertAdjacentHTML('beforeend',mobile?button('refresh','Erneut laden'):'<a href="/">Zurück zum Mitgliederportal</a>');
   throw err
 }
})
})();
