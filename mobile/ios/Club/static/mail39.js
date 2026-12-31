/* Das Öffnen eines einzelnen Verlaufs ist die einzige Lesequittung. */
(()=>{
'use strict';
const {esc:E,icon:I,day,toast}=window.ui;
const key=()=>Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
const states={new:'Eingegangen',assigned:'In Arbeit',closed:'Erledigt'};
const status=x=>x.state==='closed'?states.closed:x.waiting?'Beim Studio':x.reply?'Beantwortet':states[x.state];
const compose='<button type="button" class="primary club-wide" data-move="compose">'+I('plus')+'Nachricht schreiben</button>';
function stamp(at,date){
 return E((at.slice(0,10)===date?'Heute':day(at))+' · '+at.slice(11,16))
}
function card(x,date){
 const last=x.waiting?'Deine Antwort ist im Studio eingegangen.':x.reply?.body||x.body;
 const snippet=Array.from(last);
 return `<button type="button" class="club-box club-mail mail-entry${x.unread?' mail-unread':''}" data-thread="${x.id}">
   <span class="club-line"><small>${x.unread?'<b>Neue Antwort</b>':x.reply&&!x.waiting?'Studio':'Du'} · ${stamp(x.lastAt||x.received,date)}</small>
   <span class="club-tag">${status(x)}</span></span>
   <span class="club-line"><strong>${E(x.subject)}</strong>${I('chev')}</span>
   ${x.photo?'<small class="mail-image-label">Foto zum Hinweis</small>':''}
   <span class="mail-preview">${E(snippet.slice(0,110).join(''))}${snippet.length>110?'…':''}</span></button>`
}
function render(box,data){
 const items=box.items.slice().sort((a,b)=>Number(!!b.unread)-Number(!!a.unread));
 return `<div id="club-inbox">${compose}
   ${items.map(x=>card(x,data.at.slice(0,10))).join('')||(box.only?
    '<p class="club-box">Keine weiteren ungelesenen Antworten auf dieser Seite.</p>':'' )||
   `<section class="club-box mail-empty"><span class="club-glyph">${I('envelope')}</span>
     <h2>Noch keine Nachrichten</h2><p>Fragen und Antworten aus der App erscheinen hier.</p></section>`}
   ${box.next?'<button type="button" data-move="more" class="club-wide">Ältere Nachrichten</button>':''}</div>`
}
function thread(x,data){
 const date=data.at.slice(0,10);
 const bubble=(isMine,body,at)=>`<li class="mail-bubble${isMine?' mine':''}"><small><b>${isMine?'Du':'Studio'}</b> · ${stamp(at,date)}</small>
   <p class="club-text">${E(body)}</p></li>`;
 const messages=bubble(true,x.body,x.received)+
   x.history.map(pair=>bubble(false,pair.reply.body,pair.reply.at)+bubble(true,pair.body,pair.at)).join('')+
   (x.reply&&!x.waiting?bubble(false,x.reply.body,x.reply.at):'');
 const canReply=x.reply&&!x.waiting&&x.state==='assigned';
 const hint=x.state==='closed'?'Dieses Gespräch ist abgeschlossen. Für weitere Fragen schreib uns eine neue Nachricht.':
   x.waiting?'Deine Antwort ist beim Studioteam eingegangen.':'Sobald dein Studio antwortet, kannst du hier zurückschreiben.';
 return `<article class="club-box club-mail mail-detail">
   <div class="club-line"><button class="club-link" type="button" data-thread-back>${I('chev')} Alle Nachrichten</button>
     <span class="club-tag">${status(x)}</span></div>
   <h2 tabindex="-1">${E(x.subject)}</h2>
   ${x.photo?'<button class="mail-photo" type="button" aria-expanded="false">Foto ansehen</button><div class="mail-picture" hidden></div>':''}
   <ol class="mail-log" aria-label="Gesprächsverlauf">${messages}</ol>
   ${canReply?`<form id="club-reply">
     <label>Deine Antwort<textarea name="body" placeholder="Dem Studio antworten …" required rows="3" maxlength="2000"></textarea></label>
     <button class="primary" type="submit"${x.unread?' disabled':''}>Antwort senden</button>
     <small>Nur im Testkonto und im Studio sichtbar.</small></form>`:
     `<p class="club-hint">${hint}</p>`}
   </article>${x.state==='closed'?compose:''}`
}
function bind({data,api,run,move}){
 const mount=document.querySelector('#club-inbox');
 if(!mount)return;
 async function open(id,acknowledge){
   const {items:[x]}=await api('inbox',{id});
   if(!mount.isConnected||document.hidden)return;
   const remember=()=>{
     const {history,...summary}=x;
     const i=data.mailbox.items.findIndex(m=>m.id===id);
     if(i>=0){
       if(data.mailbox.unreadTotal!==undefined){
         data.mailbox.unreadTotal=Math.max(0,data.mailbox.unreadTotal+
           Number(!!summary.unread)-Number(!!data.mailbox.items[i].unread))
       }
       data.mailbox.items[i]=summary;
     }
     if(!data.mailbox.unreadTotal&&!data.mailbox.items.some(m=>m.unread))document.querySelector('.mail-dot')?.remove()
   };
   remember();
   if(x.unread&&!acknowledge)return move('mail');
   mount.innerHTML=thread(x,data);
   const back=mount.querySelector('[data-thread-back]');
   back.onclick=()=>run(async()=>{
     if(data.mailbox.only&&!x.unread)data.mailbox.items=data.mailbox.items.filter(m=>m.id!==id);
     await move('mail');
     document.querySelector('[data-thread="'+id+'"]')?.focus()
   });
   mount.querySelector('h2').focus({preventScroll:true});
   window.scrollTo(0,0);
   const log=mount.querySelector('.mail-log');
   log.scrollTop=log.scrollHeight;
   const photo=mount.querySelector('.mail-photo');
   if(photo)photo.onclick=()=>run(async()=>{
     const panel=mount.querySelector('.mail-picture');
     if(!panel.hidden){
       panel.hidden=true;panel.textContent='';photo.textContent='Foto ansehen';photo.setAttribute('aria-expanded','false');return
     }
     const result=await api('inbox',{id,photo:true});
     if(!panel.isConnected||document.hidden||!photo.isConnected)return;
     const image=result.image;
     if(result.items?.[0]?.id!==id||typeof image!=='string'||!image.startsWith('data:image/png;base64,')){
       toast('Foto nicht verfügbar. Bitte Postfach aktualisieren.',true);return
     }
     const img=new Image();
     img.src=image;img.alt='Foto zu deiner Nachricht';
     panel.append(img);panel.hidden=false;photo.textContent='Foto ausblenden';photo.setAttribute('aria-expanded','true')
   });
   const form=mount.querySelector('form');
   if(x.unread&&acknowledge){
     await api('read',{id,revision:x.revision,request_id:key()});
     x.unread=false;
     remember()
   }
   if(!form||x.unread||!form.isConnected)return;
   const button=form.querySelector('button');
   button.disabled=false;
   let last,request_id;
   form.onsubmit=e=>{
     e.preventDefault();
     const body=form.elements.body.value.trim();
     if(!body){form.elements.body.focus();toast('Bitte eine Nachricht eingeben.',true);return}
     if(body!==last){last=body;request_id=key()}
     run(async()=>{
       button.disabled=true;
       try{
         await api('followup',{id,revision:x.revision,request_id,body});
         toast('Antwort beim Studio eingegangen.');
         // Nach dem Schreiben keine zwischenzeitlich eingetroffene Antwort quittieren.
         await open(id,false)
       }finally{button.disabled=false}
     })
   }
 }
 for(const b of mount.querySelectorAll('[data-thread]')){
   b.onclick=()=>run(()=>open(Number(b.dataset.thread),true))
 }
}
window.clubMail={render,bind}
})();
