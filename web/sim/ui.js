/* Kleine, ausschließlich lokale Zeichenbibliothek und Anzeigehilfen. */
'use strict';
const $=id=>document.getElementById(id);
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const glyphs={
 campaign:'M5 22V3h9l1 2h6l-2 4 2 4h-7l-1-2H5',
 season:'M3 3v18h18M7 16v-4m5 4V7m5 9V4',
 training:'M1 12h22M4 8v8m3-11v14m10-14v14m3-11v8',
 shift:'M12 3 3 6v5q0 7 9 11 9-4 9-11V6Z M12 8v5m0 3v.1',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
 board:'M3 4h18v13H9l-5 4v-4H3ZM7 9h10M7 13h6',
 simulation:'M12 5a8 8 0 1 1-8 8 8 8 0 0 1 8-8M10 2h4M12 2v3M18 7l2-2M11 10l4 3-4 3Z',
 dial:'M12 3a9 9 0 1 1-9 9 9 9 0 0 1 9-9M12 7v5l4 2',
 game:'M6 6h12q3 0 4 9t-6 1H8q-8 8-6-1T6 6ZM6 10v4m-2-2h4m7-1h.1m3 2h.1',
 events:'M4 5h16M4 12h16M4 19h16M8 3v4M16 10v4M10 17v4',
 cases:'M9 5H5v16h14V5h-4M9 3h6v4H9zM8 14l3 3 5-6',
 log:'M3 5h.2M3 12h.2M3 19h.2M8 5h13M8 12h13M8 19h13',
 config:'M3 6h3m5 0h10M3 12h11m5 0h2M3 18h5m5 0h8M6 4h5v4H6zM14 10h5v4h-5zM8 16h5v4H8z',
 pin:'M12 22S4 14 4 9a8 8 0 1 1 16 0q0 5-8 13zm0-10a3 3 0 1 0 0-6a3 3 0 1 0 0 6',
 arrow:'M6 18 18 6M7 6h11v11', chevron:'M6 9l6 6 6-6',
 people:'M9 12a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm-7 9v-2q0-4 7-4t7 4v2M16 5q6 3 0 6m2 4q4 1 4 5',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
 stop:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M6 6l12 12',
 door:'M2 21h20M6 21V3h12v18M14 12h.1', time:'M12 3v2m6 1 1-1m0 14-1-1m-6 1v2m-6-3-1 1m0-14 1 1M3 12h2m14 0h2M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0',
 pause:'M7 5h2v14H7zM15 5h2v14h-2z', play:'M6 4 19 12 6 20Z',expand:'M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6',
 fit:'M4 5h16v14H4zM9 9h6v6H9z',entry:'M14 3h6v18h-6M3 12h12m-5-5 5 5-5 5',
 desk:'M3 9h18v6H3zM5 15v6h14v-6M7 9V4h10v5',qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h4m-7 3h2m5 1h.1m0-7h.1',
 trophy:'M6 3h12v6a6 6 0 1 1-12 0V3zM6 5H2v3q0 4 4 4M18 5h4v3q0 4-4 4m-6 3v5m-4 1h8',
 pulse:'M2 12h5l3-9 4 18 3-9h5', refresh:'M3 10a9 9 0 0 1 17-2M21 3v6h-6M21 14a9 9 0 0 1-17 2M3 21v-6h6',
 add:'M12 4v16M4 12h16',coin:'M3 6h18v13H3zM3 10h18M6 15h4',save:'M12 2v13m-5-5 5 5 5-5M4 15v6h16v-6'
};
const icon=k=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${glyphs[k]||glyphs.pulse}"/></svg>`;
const tag=(t,c='')=>`<span class="tag ${c}">${esc(t)}</span>`;
const btn=(k,label,c='',i='')=>`<button type="button" class="${c}" data-cmd="${esc(k)}">${i?icon(i):''}${esc(label)}</button>`;
const kv=(k,v)=>`<div class="kv"><span>${esc(k)}</span>${v}</div>`;
const format=v=>(v/100).toLocaleString('de-DE',{style:'currency',currency:'EUR'});
const incidentRef=id=>'ZF-'+String(id).padStart(4,'0');
const fmtTime=t=>new Date(t).toLocaleTimeString('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit'});
const options=(o,v)=>Object.entries(o).map(([k,l])=>`<option value="${esc(k)}" ${String(v)===k?'selected':''}>${esc(l)}</option>`).join('');
const select=(key,label,o,v)=>`<label>${esc(label)}<select id="${key}" name="${key}">${options(o,v)}</select></label>`;
const input=(k,label,v,t='text',x='')=>`<label>${esc(label)}<input name="${k}" id="${k}" type="${t}" value="${esc(v)}" ${x}></label>`;
const check=(k,l,v)=>`<label class="row"><input type="checkbox" name="${k}" ${v?'checked':''}> ${esc(l)}</label>`;
const scenarios={normal:'Normalbetrieb',offline:'Leser offline',no_contact:'Türkontakt fehlt',stuck:'Tür klemmt',open_alarm:'Offenalarm',lost:'Partner antwortet nicht',late:'Partner antwortet zu spät',malformed:'Partnerformat fehlerhaft',interrupted:'Abbruch beim Partner',denied:'Partner lehnt ab',wrong_site:'Falscher Partnerstandort',wrong_account:'Falsches Partnerkonto',wrong_net:'Falsches Netzwerk'};
const partners=Object.fromEntries(Object.entries(scenarios).filter(([k],i)=>i===0||i>=5));
const zones={desk:'Empfang',weights:'Kraft',cardio:'Cardio',course:'Kursraum',lockers:'Umkleide'};
const tariffs={monthly:'12 Monate',flex:'Flex',u18:'Young · 16–17',ten:'10er-Karte',day:'Tageskarte',week:'Wochenkarte',epassi:'Epassi',wellpass:'Wellpass'};
const missions={enter:'Lass einen Gast ins Studio.',deny:'Teste einen ungültigen Code.',move:'Schicke einen Gast zum Training.',book:'Buche einen Kursplatz.',exit:'Checke einen Gast aus.',pay:'Bezahle einen offenen Erstbeleg.',partner:'Prüfe einen Firmenfitnessbesuch.',replay:'Erkenne einen Doppelscan.',reset:'Stelle den Nottaster zurück.'};
function avatar(p){
 const id=p.member_id%6;
 const colors=['#88d7e4','#ffd473','#8fe1c6','#c3b4ff','#ffb18e','#b3dc97'];
 const hair=['#382c3b','#853d2b','#613933','#bc692f','#522e3a','#352b39'][id];
 const skin=['#b9664b','#ffbb86','#f1a875','#ffce97','#f6ae7d','#c98256'][id];
 const palettes={x:'#1c2a42',h:hair,l:'#ffdcac',s:skin,w:'#fff9de',a:['#914eb1','#ec5d38','#298c9a','#2e6591','#ef813c','#25856e'][id]};
 const pixels=['       xxxx      ','     xxhhhhxx    ','    xhhhhhhhhx   ','   xhhhlhhhhhhx  ','   xhhhhhhhhhhx  ','   xhhsssssshhx  ','   xhslsssssshx  ','   xhssxssxsshx  ','   xhssxssxsshx  ','   xhsssssssshx  ','   xhsssxxssshx  ','   xhxxssssxxhx  ','    xxassssaaxx  ','   xaaawwwwaaaax ','  xaaaaawwaaaaax ','  xaaaaaaaaaaaax '];
 const look=Number.isInteger(p.look)&&window.guestAppearance?window.guestAppearance(p.member_id,p.look):null;
 if(look)Object.assign(palettes,{h:look.hair,s:look.skin,l:look.glint,a:look.shirt,t:look.tan,g:'#6ceac6',b:'#618ca6'});
 if(look?look.style!==4:[0,2,3,5].includes(id))for(let i=8;i<13;i++)pixels[i]='     '+pixels[i].slice(5,12)+'     ';
 if(look){
  const row=(y,x,p)=>pixels[y]=pixels[y].slice(0,x)+p+pixels[y].slice(x+p.length);
  if(look.style===1){row(4,1,'xhhx');row(5,1,'xhhx');row(6,0,'xhhx');row(7,0,'xxx')}
  if(look.style===2){row(0,3,'xxxxx');row(1,3,'xhlhh');row(2,4,'xhh')}
  if(look.style===3){row(2,2,'xhh');row(3,2,'xh');row(3,13,'hhx');row(4,2,'xhh')}
  if(look.accessory===1)row(5,3,'xgggggggggx');
  if(look.accessory===2){row(6,2,'xbx');row(7,2,'xbx');row(6,12,'xbx');row(7,12,'xbx')}
  if(look.accessory===3){row(7,4,'xxxxxxxxx');row(8,4,'xbwxswbx')}
  if(look.accessory===4){row(4,2,'xaaaaaaaaaaaaax');row(3,4,'aaaaaaaww')}
 }
 let shape='';pixels.forEach((s,y)=>[...s].forEach((a,x)=>{if(palettes[a])shape+=`<rect fill="${palettes[a]}" x="${x}" y="${y}" width="1" height="1"/>`}));
 return `<svg class="avatar" viewBox="0 0 17 16" style="background:${colors[id]}" shape-rendering="crispEdges" aria-hidden="true">${shape}</svg>`;
}
const isPartner=p=>['epassi','wellpass'].includes(p.kind);
function badge(p){
 if(p.pending)return tag('Prüffall','warn');
 if(!p.active||p.visits===0)return tag('Gesperrt','bad');
 if(isPartner(p))return p.proof?tag('Check-in aktiv'):tag(p.linked?'Verknüpft':'Erstbesuch','neutral');
 return p.paid?tag('Bezahlt'):tag(format(p.balance)+' offen','warn');
}
function entry(e,full=false){
 let label=e.pending?'Prüffall':e.allowed?'Einlass':e.decision==='denied'?'Abgelehnt':e.action==='notify'?'Meldung':e.action==='exit'?'Ausgang':e.action==='config'?'Technik':'Aktion';
 const c=e.pending||e.decision==='warning'?'warn':e.decision==='denied'?'bad':e.allowed?'':'neutral';
 return `<div class="event"><time>${fmtTime(e.created)}</time>${tag(label,c)}<b>${esc(e.name||e.source||'Türmonitor')}</b><span class="reason">${esc(e.reason)}${e.replay?' · 2. Scan → '+esc(e.replay.reason):''}</span>
 ${e.event_id?`<span class="mono">#${esc(e.event_id)}</span>`:''}${full?`<small style="flex:1 1 100%">${esc([e.source,e.event_site,'Spielzug '+e.seq,e.contract_id&&'Vertrag #'+e.contract_id,e.protocol,e.reader,e.scenario&&scenarios[e.scenario],e.clock+' Uhr',e.pulse,e.called?'Partner geprüft':null,e.replay&&'Wiederholung #'+e.replay.id].filter(Boolean).join(' · '))}</small>`:''}</div>`;
}
function download(name,obj){
 const url=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),4000)
}
let noticeTimer;
function notify(msg,error=false,exercise=false){
 const el=$('notice');
 el.toggleAttribute('data-exercise',exercise);
 ($('dialog').open?$('dialog'):document.body).appendChild(el);
 el.textContent=msg;el.className='notice'+(error?' error':'');el.hidden=false;
 clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>el.hidden=true,error?6000:3000);
}
function closeDialog(){
 document.body.appendChild($('notice'));if($('dialog').open)$('dialog').close();
 $('dialog').innerHTML='';
}
function popup(title,body){
 closeDialog();
 $('dialog').innerHTML=`<div class="section-title"><h2 id="game-dialog-title">${esc(title)}</h2>${btn('closeDialog','×','close')}</div><div class="stack dialogbody">${body}</div>`;
 $('dialog').setAttribute('aria-labelledby','game-dialog-title');
 $('dialog').showModal();$('dialog').scrollTop=0;
}
const msg=(text,c='')=>`<div class="message ${c}">${text}</div>`;
