/* ShapeMyGym • Originale Spielwelt. Alle Pixel, Schriften und Bewegungsphasen
   entstehen lokal. Die Szene trifft selbst keine Zutrittsentscheidung. */
(() => {
  'use strict';
  const eaglePaths = [new Path2D("M143 155 A276 276 0 0 1 591 416 C588 182 354 58 164 190Z M50 331 C5 527 164 669 327 658 Q462 649 548 533 C358 731 40 581 78 352Z"),new Path2D("M370 409 C431 370 451 397 469 412 Q478 375 438 362 C413 341 378 350 339 372 L311 362 L324 378 C246 344 122 163 113 92 Q79 136 120 217 Q87 188 57 124 Q34 185 105 251 Q74 239 22 183 Q13 244 92 286 Q49 280 19 252 Q22 303 104 326 L48 315 Q64 351 139 362 L91 360 Q115 395 190 400 L146 409 Q179 437 255 440 C225 464 176 468 129 471 Q128 497 171 493 L121 506 Q131 534 178 515 L136 542 Q156 565 196 535 L165 566 Q190 587 222 549 L211 582 Q243 593 265 544 L265 578 Q297 578 296 501 Q328 494 350 471 L327 500 Q391 530 452 532 L422 509 Q478 538 514 522 L481 501 Q551 528 579 503 L540 485 Q601 502 634 464 L587 466 Q648 445 671 385 C579 457 436 437 370 409Z M392 365 L424 367 Q411 381 392 365Z"),new Path2D("M941 194 L823 194 Q735 194 722 281 Q713 345 777 362 L836 377 Q857 382 855 399 Q851 428 819 428 L694 428 L684 494 L811 494 Q908 494 921 401 Q930 339 867 320 L808 304 Q786 298 789 281 Q792 259 819 259 L931 259 Z M970 194 L1038 194 L1024 288 Q1050 261 1092 261 Q1161 261 1148 346 L1127 494 L1059 494 L1079 354 Q1084 322 1056 322 Q1019 322 1012 368 L994 494 L926 494 Z M1320 267 L1387 267 L1354 494 L1288 494 L1291 473 Q1268 499 1231 499 Q1144 499 1162 380 Q1179 261 1267 261 Q1303 261 1317 288 Z M1230 380 Q1221 439 1258 439 Q1296 439 1305 380 Q1313 321 1275 321 Q1238 321 1230 380 Z M1413 267 L1479 267 L1476 288 Q1503 261 1540 261 Q1624 261 1607 380 Q1589 499 1501 499 Q1466 499 1451 475 L1438 566 L1370 566 Z M1464 380 Q1455 439 1493 439 Q1530 439 1539 380 Q1547 321 1510 321 Q1472 321 1464 380 Z M1825 402 L1687 402 Q1685 442 1737 442 Q1772 442 1810 429 L1802 485 Q1764 499 1721 499 Q1606 499 1623 381 Q1641 261 1749 261 Q1849 261 1834 366 Q1831 387 1825 402 Z M1694 356 L1770 356 Q1773 315 1739 315 Q1705 315 1694 356 Z"),new Path2D("M1843 494 L1887 194 L1958 194 L2005 343 L2095 194 L2166 194 L2122 494 L2053 494 L2077 329 L2011 439 L1970 439 L1936 329 L1912 494 Z M2168 267 L2242 267 L2260 404 L2320 267 L2391 267 L2277 497 Q2243 566 2180 566 L2140 566 L2148 507 L2180 507 Q2200 507 2214 484 Z"),new Path2D("M2631 195 L2537 195 Q2404 195 2382 346 Q2361 495 2492 495 L2596 495 L2621 321 L2506 321 L2497 382 L2541 382 L2534 430 L2503 430 Q2443 430 2455 346 Q2468 260 2532 260 L2622 260 Z M2644 267 L2718 267 L2736 404 L2796 267 L2867 267 L2753 497 Q2719 566 2656 566 L2616 566 L2624 507 L2656 507 Q2676 507 2690 484 Z M2879 267 L2944 267 L2941 288 Q2966 261 3003 261 Q3045 261 3053 292 Q3085 261 3122 261 Q3180 261 3168 342 L3146 494 L3078 494 L3099 351 Q3103 322 3081 322 Q3055 322 3050 359 L3030 494 L2962 494 L2983 351 Q2987 322 2965 322 Q2939 322 2934 359 L2914 494 L2846 494 Z")];
  const W = 640, H = 388;
  const ink='#192440', navy='#273555', blue='#415779', steel='#7591a8', ice='#b9daea',
        cream='#fff7da', snow='#fffef2', orange='#ff833b', peach='#ffb54d', gold='#ffdc60',
        mint='#6ff5be', aqua='#32bfc3', dark='#14616e', nightInk='#161c32';
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n)), round=Math.round, sin=Math.sin, cos=Math.cos;
  const zones={
    entry:[1,207,69,117,'Eingang'],reader:[70,230,25,82,'QR-Leser'],
    door:[95,228,34,84,'Studiotür'],emergency:[129,235,21,61,'Nottaster'],
    desk:[150,202,221,104,'Empfang'],lockers:[371,202,157,104,'Umkleide'],exit:[528,202,58,108,'Ausgang'],
    cardio:[89,77,166,118,'Cardio'],weights:[255,77,175,118,'Kraft'],course:[430,77,156,118,'Kurse']
  };
  const glyphs={
    '+':[0,4,4,31,4,4,0], '?':[14,17,1,6,4,0,4],
    A:[14,17,17,31,17,17,17],B:[30,17,17,30,17,17,30],C:[15,16,16,16,16,16,15],
    D:[30,17,17,17,17,17,30],E:[31,16,16,30,16,16,31],F:[31,16,16,30,16,16,16],
    G:[15,16,16,23,17,17,15],H:[17,17,17,31,17,17,17],I:[31,4,4,4,4,4,31],
    J:[31,2,2,2,2,18,12],K:[17,18,20,24,20,18,17],L:[16,16,16,16,16,16,31],
    M:[17,27,21,21,17,17,17],N:[17,25,21,21,19,17,17],O:[14,17,17,17,17,17,14],
    P:[30,17,17,30,16,16,16],Q:[14,17,17,17,21,18,13],R:[30,17,17,30,20,18,17],
    S:[15,16,16,14,1,1,30],T:[31,4,4,4,4,4,4],U:[17,17,17,17,17,17,14],
    V:[17,17,17,17,17,10,4],W:[17,17,17,21,21,21,10],X:[17,17,10,4,10,17,17],
    Y:[17,17,10,4,4,4,4],Z:[31,1,2,4,8,16,31],'!':[4,4,4,4,4,0,4],'-':[0,0,0,31,0,0,0],
    a:[0,0,14,1,15,17,15],c:[0,0,15,16,16,16,15],e:[0,0,14,17,31,16,14],f:[6,8,30,8,8,8,8],
    h:[16,16,30,17,17,17,17],i:[4,0,12,4,4,4,4],n:[0,0,30,17,17,17,17],
    0:[14,17,19,21,25,17,14],1:[4,12,4,4,4,4,14],2:[14,17,1,2,4,8,31],3:[30,1,1,14,1,1,30],
    4:[2,6,10,18,31,2,2],5:[31,16,16,30,1,1,30],6:[14,16,16,30,17,17,14],
    7:[31,1,2,4,8,8,8],8:[14,17,17,14,17,17,14],9:[14,17,17,15,1,1,14]
  };
  function random(seed){
    let n=seed;
    return ()=>{n=(Math.imul(n,1664525)+1013904223)>>>0;return n/4294967296};
  }
  const cast=[
    // Haut, Schatten, Haar, Haarreflex, Oberteil, Stoffschatten, Haarstil
    ['#ffbd82','#da7850','#593237','#ac5930','#ff6f32','#c13d34',1],
    ['#a76246','#77453f','#291f32','#4b3341','#34d79b','#087d69',0],
    ['#ffdaa5','#e79464','#683939','#a8563b','#fb6291','#ad3e74',2],
    ['#c37847','#92483a','#2e2342','#4d3454','#ffcb43','#ec7442',0],
    ['#ffb573','#cb7350','#302e4b','#575079','#49b2fc','#3166ba',0],
    ['#fed1a2','#df9159','#ad5e2c','#f69e37','#9c76f3','#6b4bbb',1],
    ['#754538','#542c32','#20192b','#4a3043','#ff8651','#dd404b',2],
    ['#ffc384','#d9774c','#552f35','#975338','#1bd6ca','#1c8498',0],
    ['#eca071','#bd6254','#251f32','#654052','#fff2c2','#f9a74f',1],
    ['#ffd4a2','#ce7348','#923c33','#c75a28','#fe5c64','#a8384b',2],
    // Sechs Farben für ältere Spielstände ohne Stilkennung.
    ['#b9664b','#8b4937','#382c3b','#644451','#914eb1','#643876',0],
    ['#ffbb86','#d2754e','#853d2b','#bb6635','#ec5d38','#bc3532',1],
    ['#f1a875','#b6674e','#613933','#914c43','#298c9a','#275669',0],
    ['#ffce97','#dc8966','#bc692f','#feb047','#2e6591','#263f73',0],
    ['#f6ae7d','#b57256','#522e3a','#9a4f49','#ef813c','#c64d2e',2],
    ['#c98256','#a65438','#352b39','#694540','#25856e','#194659',0]
  ];
  // Farben und Frisuren aus derselben stabilen Kennung wie im Gästeprofil.
  // Nur dekorative Merkmale, keine aus dem Tarif abgeleiteten Eigenschaften.
  const outfits=[
    ['#ff7848','#b43c34'], ['#20dba5','#117c75'], ['#f45394','#b23868'],
    ['#ffc84a','#c86829'], ['#48b9fe','#275fa8'], ['#b589fa','#694ca2'],
    ['#ff534b','#a63249'], ['#66deeb','#008ca4'], ['#fff8df','#bc9369'],
    ['#c5e750','#6b9b30'], ['#977ffa','#5c41b1'], ['#3675ee','#27488f']
  ];
  const hairStyles=[
    ['#452537','#884442'], ['#1a2137','#4c4361'], ['#7a3a29','#c35e31'],
    ['#b6632d','#ffae45'], ['#7c7b96','#c4c6cf'], ['#3b2a25','#835042'],
    ['#261729','#633843'], ['#54334f','#9f5774'], ['#c8924b','#ffdd88']
  ];
  function appearance(mid,look){
    const id=Math.abs(Math.trunc(Number(mid)||0));
    const base=cast[10+id%6];
    const seeded=Number.isInteger(look);
    const n=seeded?look>>>0:id;
    const [skin,tan]=seeded?cast[(n>>>4)%cast.length]:base;
    const [hair,glint]=seeded?hairStyles[(n>>>9)%hairStyles.length]:base.slice(2);
    const [shirt,shade]=seeded?outfits[n%outfits.length]:base.slice(4);
    const style=seeded?(n>>>16)%5:base[6];
    const accessory=seeded?Math.max(0,(n>>>22)%9-4):0;
    return {skin,tan,hair,glint,shirt,shade,style,accessory};
  }
  window.guestAppearance=appearance;
  // x und y sind Fußpunkte. Diese Tabelle bestimmt nur die Form und die
  // Trefferflächen. Betriebszustand und Reihenfolge kommen vom Simulator.
  const baseStations={
    run1:  {x:120,y:172,pose:'run',   l:96, r:146},
    run2:  {x:176,y:172,pose:'run',   l:150,r:200},
    bike:  {x:211,y:167,pose:'ride',  l:204,r:246},
    rack:  {x:292,y:178,pose:'squat', l:265,r:317},
    bells: {x:337,y:184,pose:'curl',  l:320,r:357},
    bench: {x:389,y:178,pose:'bench', l:360,r:420},
    mat1:  {x:461,y:178,pose:'dance', l:438,r:482},
    mat2:  {x:507,y:178,pose:'dance', l:486,r:528},
    mat3:  {x:552,y:178,pose:'dance', l:532,r:574}
  };
  const phases={entry:'Ankunft',change:'Umkleide',walk:'Auf dem Weg',train:'Training',
    wait:'Wartet',rest:'Pause',chat:'Gespraech',course:'Kurs',leave:'Aufbruch',idle:'Vor Ort'};
  const leds={free:mint,busy:peach,broken:'#ff625a',dirty:gold};
  const stationLabel={free:'Frei',busy:'Belegt',broken:'Defekt',dirty:'Schmutzig'};
  window.createWorld=(canvas,onSelect,inspect)=>{
    const output=canvas.getContext('2d',{alpha:false});
    function layer(){
      const el=document.createElement('canvas');
      el.width=W;el.height=H;
      return el.getContext('2d');
    }
    const scene=layer(), landscape=layer(), background=layer(), fixtures=layer();
    // Raumreihenfolge und aktive Stationen stammen aus dem Spielstand.
    // Neuanordnungen gelten ausschließlich für diese Instanz der Karte.
    let stations=baseStations, arrangement='';
    const copies={run3:'run1',bells2:'bells',mat4:'mat2'};
    const rooms=[
      ['cardio',96,249,['run1','run2','bike']],
      ['weights',264,421,['rack','bells','bench']],
      ['course',435,575,['mat1','mat2','mat3']]
    ];
    // Ursprung und tatsächliche Breite des Gerätes im Pixelatlas.
    const areas={run1:[98,46],run2:[154,46],bike:[207,36],rack:[266,54],bells:[320,35],
                 bench:[363,58],mat1:[444,40],mat2:[489,40],mat3:[532,40]};
    function rearrange(training){
      const ids=training?.stations||[];
      const plan=rooms.map(([zone,,,base])=>{
        const row=ids.filter(it=>it.zone===zone&&Number.isInteger(it.slot)&&
          (base.includes(it.id)||base.includes(copies[it.id]))).sort((a,b)=>a.slot-b.slot).map(it=>it.id);
        return base.every(k=>row.includes(k))?row:base;
      });
      const key=plan.map(items=>items.join('/')).join('|');
      if(key===arrangement)return false;
      arrangement=key;
      stations={};
      rooms.forEach(([zone,left,right,base],i)=>{
        const ids=plan[i];
        if(ids.join('/')===base.join('/')){
          for(const id of ids)stations[id]=baseStations[id];
          return;
        }
        // Die zusammenhängenden Stellflächen werden passend zur
        // Gerätegröße verteilt, mit einer schmalen Fuge zwischen Plätzen.
        const sizes=ids.map(id=>areas[copies[id]||id][1]+4);
        const ratio=(right-left)/sizes.reduce((n,w)=>n+w,0);
        let cursor=left;
        ids.forEach((id,j)=>{
          const src=copies[id]||id,source=baseStations[src],[sx,sw]=areas[src];
          const l=round(cursor);
          cursor+=sizes[j]*ratio;
          const r=round(cursor)-2;
          const width=Math.min(sw,r-l), dx=round((l+r-width)/2);
          const x=dx+round((source.x-sx)*width/sw);
          stations[id]={...source,x,l,r,sx,sw,dx,width};
        });
      });
      return true;
    }
    let c=scene, t=0, last=0, scale=1, cx=W/2, cy=H/2, hover='', pointer=null, drag=null, moved=false;
    let state={site:'Nord',speed:1,hour:14,offline:false,emergency:false,doorOpen:false,occupancy:0,selected:''};
    let visitors=[],alerts=[];
    function rect(x,y,w,h,color){
      c.fillStyle=color;c.fillRect(round(x),round(y),round(w),round(h));
    }
    function box(x,y,w,h,body,edge=ink,stroke=1){
      rect(x,y,w,h,edge);rect(x+stroke,y+stroke,w-stroke*2,h-stroke*2,body);
    }
    function soft(x,y,w,h,color,d=2){
      rect(x+d,y,w-2*d,h,color);rect(x,y+d,w,h-2*d,color);
    }
    function ellipse(x,y,rx,ry,col){
      for(let j=-ry;j<=ry;j++){
        const span=round(rx*Math.sqrt(1-j*j/((ry+.25)*(ry+.25))));
        rect(x-span,y+j,span*2+1,1,col);
      }
    }
    function line(x1,y1,x2,y2,d,col){
      const steps=Math.max(1,Math.ceil(Math.max(Math.abs(x1-x2),Math.abs(y1-y2)))), n=d>>1;
      for(let i=0;i<=steps;i++) rect(x1+(x2-x1)*i/steps-n,y1+(y2-y1)*i/steps-n,d,d,col);
    }
    function sign(txt,x,y,color,size=1,bold=0){
      for(let n=0;n<txt.length;n++){
        const rows=glyphs[txt[n]];
        if(!rows)continue;
        rows.forEach((bits,j)=>{for(let k=0;k<5;k++)if(bits & (16>>k))rect(x+(6*n+k)*size,y+j*size,size+bold,size,color)});
      }
    }
    function center(txt,x,y,col,size=1){sign(txt,x-(txt.length*6-1)*size/2,y,col,size)}
    function tile(txt,x,y,accent){
      const w=txt.length*6+19, l=round(x-w/2);
      soft(l+1,y+2,w,16,'#18273e55');soft(l,y,w,16,ink);
      rect(l+3,y+1,w-6,1,blue);rect(l+4,y+4,3,8,accent);sign(txt,l+11,y+4,snow);
      rect(l+w-4,y+4,1,1,steel);
    }
    function shade(y,h,top,bot){
      let g=c.createLinearGradient(0,y,0,y+h);
      g.addColorStop(0,top);g.addColorStop(1,bot);rect(0,y,W,h,g);
    }
    function timeOfDay(){
      const hour=Number(state.hour)+(Number(state.minute)||0)/60;
      return hour<6||hour>=22?'night':hour<8||hour>=19?'dusk':'day';
    }
    function windPark(){return state.site==='Sued'}
    // Die Umgebung bleibt auf der gecachten Ebene. Keine Daten oder
    // Zufallswerte der Spielwelt werden zur Landschaftserzeugung verbraucht.
    function halo(x,y,r,tone) {
      const lamp=c.createRadialGradient(x,y,0,x,y,r);
      lamp.addColorStop(0,tone+'70');lamp.addColorStop(.4,tone+'32');lamp.addColorStop(1,tone+'00');
      rect(x-r,y-r,2*r,2*r,lamp);
    }
    function farShore(){
      const night=timeOfDay()==='night',sunset=timeOfDay()==='dusk',lit=night||sunset;
      const rnd=random(windPark()?119:426);
      const haze=night?'#35416b':sunset?'#b9829a':'#6aaac4';
      // Nur die beiden seitlichen Ausschnitte sind sichtbar.
      for(const left of [0,585]){
        for(let i=left;i<left+88;i+=10){
          const h=12+round(10*rnd());
          for(let y=0;y<h;y+=2)rect(i-y*.22,121-h+y,2+y*.44,2,haze);
        }
      }
      if(windPark()){
        // Fiktiver Windpark. Die Rotoren liegen auf der beweglichen Ebene.
        for(const [x,y] of [[16,88],[621,67]]){
          rect(x-2,y,4,43,haze);rect(x-1,y,2,43,lit?'#c298a5':cream);
          rect(x-2,y+26,4,3,'#ec8260');
        }
      } else {
        // Fiktives Hafenviertel mit versetzten Dachterrassen und Lichtbändern.
        for(const [x,y,w] of [[1,122,28],[26,101,22],[49,134,25],[585,127,23],[611,106,28]]){
          const wall=lit?'#736883':'#e7b997';
          box(x,y,w,180-y,wall,blue,1);
          rect(x+w-4,y+1,3,179-y,lit?'#524972':'#bb826e');
          rect(x+3,y-5,w-7,5,haze);rect(x+2,y-6,w-5,1,lit?peach:cream);
          for(let col=x+3;col<x+w-6;col+=6){
            for(let row=y+4;row<174;row+=9){
              rect(col,row,4,5,lit&&rnd()>.4?gold:blue);rect(col,row,4,1,ice);
            }
          }
          rect(x-1,y+12,w+2,2,lit?mint:'#3e818a');
          for(let j=0;j<3;j++)ellipse(x+6+4*j,y-8,3,2+j%2,lit?'#275767':'#528b72');
        }
        for(let x=0;x<88;x+=5){
          const y=174+rnd()*3;
          rect(x,y,5,184-y,'#659785');
        }
      }
      for(let y=183;y<243;y++){
        const d=round(rnd()*8);
        rect(54-d,y,d+round(rnd()*12),1,lit?'#f7b371':'#fff5b4');
      }
    }
    function skylineMotion(){
      if(windPark()){
        for(const [x,y] of [[16,88],[621,67]]){
          for(let i=0;i<3;i++){
            const a=t*.78+i*2.0944+x;
            const tone=timeOfDay()==='day'?'#fffbdd':'#e5bcc2';
            line(x,y,x+cos(a)*15,y+sin(a)*15,3,tone);
            line(x+cos(a)*15,y+sin(a)*15,x+cos(a)*23,y+sin(a)*23,1,tone);
          }
          ellipse(x,y,3,3,blue);rect(x-1,y-1,3,3,orange);
        }
      }else{
        const x=44+round(sin(t*.088)*15),y=205+round(sin(t*1.3));
        const light=timeOfDay()==='day'?snow:'#e5b7cf';
        rect(x-1,y-20,1,18,navy);
        for(let j=0;j<8;j++){
          rect(x,y-20+2*j,1+j,2,j===5?'#ff9569':light);
          rect(x-3-j,y-19+2*j,j+1,2,j===5?light:'#e97955');
        }
        rect(x-11,y-3,23,2,navy);rect(x-9,y-1,19,2,'#b04043');
        rect(x-7,y+2,15,1,light);
      }
    }
    function awning(){
      const late=timeOfDay()!=='day';
      // Stahlrahmen, kupferne Verkleidung und verschraubte Träger.
      for(const x of [78,584]){
        box(x,76,11,220,navy,ink,2);
        rect(x+2,78,3,215,'#d4774c');rect(x+2,79,1,211,peach);
        for(let y=90;y<291;y+=22){
          rect(x+3,y,6,3,ink);rect(x+4,y,3,1,steel);
        }
        for(const y of [83,139,203,260]){
          rect(x+5,y,3,29,aqua);rect(x+6,y,1,27,late?snow:mint);
          if(late)halo(x+6,y+14,21,mint);
        }
        box(x-1,288,13,13,steel,ink,2);rect(x+2,291,7,2,ice);
      }
      for(const x of [252,424]){
        rect(x,82,8,106,ink);rect(x+1,84,5,102,blue);
        rect(x+2,87,1,95,ice);rect(x+5,84,1,101,steel);
        for(const y of [87,151,175])box(x,y,8,6,steel);
      }
      for(const y of [68,188,295]){
        for(const x of [75,580]){
          box(x,y,19,11,blue,ink,2);rect(x+3,y+3,12,2,ice);
          rect(x+4,y+6,2,2,orange);rect(x+11,y+6,2,2,orange);
        }
      }
      // Holzblende mit Lichtfuge und dezenten Verschraubungen.
      for(let x=97;x<573;x+=24){
        rect(x,298,23,3,'#ad623f');rect(x,298,22,1,'#dc9f67');
        rect(x+2,299,2,1,cream);rect(x+17,299,2,1,cream);
      }
      const stripe=state.unstaffed?mint:peach;
      rect(94,71,486,4,'#96364a');rect(94,72,486,2,stripe);
      for(let x=100;x<559;x+=39){
        rect(x,71,2,4,ink);rect(x+2,72,2,2,cream);
        rect(x+8,78,24,1,late?cream:steel);
      }
      for(let x=124;x<564;x+=48){
        rect(x,304,16,2,late?snow:ice);
        if(late){
          for(let j=0;j<10;j++)rect(x-j,306+j,16+2*j,1,'#ffd5824c');
          halo(x+8,306,20,'#ffc460');
        }
      }
      for(let x of [105,225,279,397,446,560]){
        if(late)halo(x,83,27,'#ffc564');
      }
      if(late){
        halo(48,218,58,'#ffb848');
        halo(111,221,40,'#ffb455');
        halo(555,215,34,mint);
      }
    }
    function windowLight(x,y,w,h,panes){
      const late=timeOfDay()!=='day',night=timeOfDay()==='night';
      const shift=+state.hour<13?1:-1;
      // Schattengitter und Reflexe der Fenster liegen unter den Gerätesprites.
      const pane=w/panes;
      for(let j=0;j<panes;j++){
        const start=x+round(j*pane)+4;
        for(let k=0;k<12;k++){
          const xx=start+k*shift;
          rect(xx,y+h+2+k,round(pane)-7,1,night?'#5074ae33':late?'#ffdf864b':'#ffffcb4a');
        }
      }
    }
    function studioLighting(){
      const late=timeOfDay()!=='day';
      for(const [l,y,w,h] of [[94,85,158,103],[260,85,164,103],[432,85,146,103],[94,203,214,92],[372,203,206,92]]){
        let sh=c.createLinearGradient(0,y,0,y+h);
        sh.addColorStop(0,'#1c203961');sh.addColorStop(.3,'#fff5d002');sh.addColorStop(.92,late?'#96555f41':'#43437012');sh.addColorStop(1,'#170f323b');
        rect(l,y,w,h,sh);
        rect(l,y,3,h,'#10103a44');rect(l+w-3,y,3,h,'#10103a55');
        for(let j=0;j<2;j++){
          const x=l+21+(w-43)*j;
          const tone=l===432||y===203?'#ffe593':'#bafff6';
          if(late)halo(x,y+5,44,tone);
          rect(x-14,y,28,2,navy);rect(x-11,y+1,22,2,snow);
        }
      }
      for(const [x,y,w,h,n] of [[100,105,145,54,5],[266,106,152,52,5],[452,106,106,52,3]])windowLight(x,y,w,h,n);
      // Warmes Streiflicht auf den Holzböden.
      for(let x=98;x<573;x+=12){
        if(x>240&&x<265||x>414&&x<436)continue;
        rect(x,185,10,1,'#fff5c744');
        rect(x,186,7,1,'#53496048');
      }
    }
    function shiftSign(){
      const remote=state.unstaffed;
      const accent=remote?mint:peach;
      // Blaugrünes Funkzeichen oder warmer Empfang. Der Schriftzug zeigt die Schicht,
      // nicht die tatsächliche Öffnungszeit des Studios.
      box(65,97,25,85,navy,ink,2);
      box(63,94,29,85,accent,ink,2);
      box(66,97,23,79,navy,ink,1);
      const letters=remote?'FERN':'TEAM';
      for(let i=0;i<4;i++)center(letters[i],77,119+13*i,snow);
      if(remote){
        for(const d of [4,7]){
          line(77-d,108,74,108-d,1,accent);line(74,108-d,80,108-d,1,accent);
          line(80,108-d,77+d,108,1,accent);
        }
        ellipse(77,109,2,2,accent);
      }else{
        ellipse(77,105,4,4,accent);soft(70,110,15,5,accent);
      }
      rect(70,171,15,2,accent);
      if(timeOfDay()!=='day')halo(76,115,41,accent);
    }
    function clock(){
      const h=String(Number(state.hour)||0).padStart(2,'0');
      const m=String(Number(state.minute)||0).padStart(2,'0');
      box(320,203,39,13,nightInk,ink,1);center(h,332,206,mint);
      center(m,348,206,mint);
      if(sin(t*3)>-.3){rect(339,207,1,1,cream);rect(339,211,1,1,cream)}
    }

    function sky(){
      c=background;
      const night=timeOfDay()==='night', dusk=timeOfDay()==='dusk', rnd=random(57);
      if(night){
        shade(0,211,'#151636','#685ead');
        halo(62,42,69,'#90acee');
        for(let i=0;i<78;i++)rect(rnd()*W,rnd()*134,rnd()>.8?2:1,1,snow);
        ellipse(62,42,19,19,'#fff5b4');ellipse(69,36,17,17,'#243055');
      }else{
        shade(0,174,dusk?'#7556a5':windPark()?'#5299e1':'#2199db',dusk?'#ffb078':'#ffedb9');
        if(dusk){
          const glow=c.createLinearGradient(0,0,0,144);
          glow.addColorStop(0,'#e6728500');glow.addColorStop(.58,'#ff836cc0');glow.addColorStop(1,'#ffed9f');
          rect(0,0,W,144,glow);
        }
        for(let band=0;band<35;band++){
          const x=rnd()*W,y=rnd()*92+15;
          rect(x,y,rnd()*69+15,1,'#fff5cd50');
          rect(x-12,y+2,rnd()*28,1,'#fff5cd42');
        }
        const sun=Number(state.hour)||0;
        const x=62,y=dusk?78:37+round(Math.pow((sun-13)/6,2)*19);
        halo(x,y,81,'#ffe391');
        for(let i=49;i>=21;i-=8)ellipse(x,y,i,i,'#fff0ad20');
        for(let j=0;j<12;j++){
          const a=j*Math.PI/6;
          line(x+cos(a)*26,y+sin(a)*26,x+cos(a)*31,y+sin(a)*31,2,'#fff6b8');
        }
        ellipse(x,y,21,21,'#ffd663');ellipse(x,y-1,20,20,'#fff1a1');ellipse(x,y-3,18,17,'#fffbc9');
      }
    }
    function cloud(x,y,s){
      c.save();c.translate(round(x),y);c.scale(s,s);
      c.globalAlpha=timeOfDay()==='night'?.18:.88;
      [[0,2,80,7],[9,-4,64,7],[15,-8,35,7],[21,-16,26,13],[25,-19,16,3],[45,-10,14,10],[58,-6,9,10]].forEach(r=>soft(...r,snow,2));
      rect(6,7,67,3,'#cbf3f5');rect(14,10,48,1,'#b4e9ef');rect(-17,5,11,2,snow);rect(85,7,16,1,snow);
      c.restore();
    }
    function bush(x,y,w,h,colors,seed){
      const rnd=random(seed);
      ellipse(x,y,w,h,colors[0]);
      for(let n=0;n<3;n++){
        const radius=Math.max(2,round(w/4));
        for(let i=0;i<14;i++){
          let bx=x+round((rnd()-.5)*w*1.72), by=y+round((rnd()-.65)*h*.88)-n*h*.17;
          ellipse(bx,by,radius,Math.max(1,round(h*.41)),colors[n]);
        }
      }
      for(let i=0;i<20;i++)rect(x+(rnd()-.5)*w*1.75,y+(rnd()-.9)*h,2+rnd()*3,1+rnd()*1.5,colors[3]);
    }
    const green=['#236659','#439a57','#71bd4d','#b7df5b'], olive=['#1b635b','#338a61','#60ad46','#96d845'];
    function tree(x,y,h,seed){
      const rnd=random(seed);
      line(x,y,x-5,y-h+18,10,'#563e42');line(x-2,y,x-7,y-h+18,4,'#a16a49');
      line(x-1,y-45,x+23,y-h+19,6,'#563e42');line(x-2,y-64,x-28,y-h+26,6,'#633f39');
      for(let j=0;j<7;j++){
        const xx=x+round((j%3-1)*24+(rnd()-.5)*12), yy=y-h+22-Math.floor(j/3)*22;
        bush(j===6?x:xx,yy,j===6?29:22,23,j<3?olive:green,seed+j*74);
      }
    }
    function scenery(){
      c=landscape;c.clearRect(0,0,W,H);
      let rnd=random(782);
      for(let layer=0;layer<3;layer++){
        for(let i=0;i<W;i+=3){
          const y=114+layer*32+sin(i*.027+layer*6)*14+sin(i*.063+layer*33)*8+rnd()*5;
          rect(i,y,3,180,['#94c9bc','#69b7a9','#519d93'][layer]);
        }
      }
      for(let i=0;i<W;i+=23){
        const y=116+rnd()*64;
        rect(i,y,23,87,'#a9d2c9');rect(i+17,y,6,87,'#79b0b3');rect(i-1,y,24,2,'#518ea0');
        for(let j=0;j<6;j++)for(let k=0;k<2;k++)rect(i+3+k*7,y+6+j*11,4,6,rnd()<.42?'#fdf1ae':'#639eac');
      }
      rect(0,183,W,92,'#54bac7');
      for(let i=0;i<240;i++)rect(rnd()*W,183+rnd()*55,rnd()*19+3,1,rnd()<.5?'#b4e9cb':'#379fad');
      farShore();
      for(let i=0;i<W;i+=34)bush(i,248,23,25,olive,i);
      rect(0,259,W,52,'#80ba4d');rect(0,272,W,5,'#b0d64b');
      tree(14,288,112,210);tree(627,282,149,228);
      for(let i=0;i<W;i+=43)bush(i,278,24,16,green,112*i);
      for(let j=0;j<115;j++){
        const x=rnd()*W,y=276+rnd()*20;
        rect(x,y,1,4,'#386548');rect(x-1,y,3,2,rnd()>.5?gold:'#ff9a9a');
      }
      for(let j=0;j<3;j++){
        const y=300+j*14;
        rect(0,y,W,14,'#bdad9a');rect(0,y,W,13,'#ecdbba');rect(0,y,W,1,'#fff1cc');
        for(let x=j%2?7:-18;x<W;x+=48){
          rect(x,y,1,13,'#c7bca6');rect(x+1,y,1,10,'#fff1cc');
          rect(x+10+rnd()*31,y+3+rnd()*6,3,1,'#d7c6a9');
        }
      }
      rect(0,342,W,46,'#586781');rect(0,342,W,6,'#7c8290');rect(0,348,W,3,blue);
      for(let x=0;x<W;x+=37){rect(x,342,36,4,'#bfbba9');rect(x,342,32,1,cream)}
      for(let x=0;x<W;x+=75)rect(x+4,373,38,3,'#e7d8b8');
      for(let j=0;j<108;j++)rect(rnd()*640,354+rnd()*34,4,1,'#6b7990');
      for(let x=19;x<110;x+=14)rect(x,351,8,37,'#e6dec6');
      if(timeOfDay()!=='day'){
        c.globalCompositeOperation='source-atop';
        rect(0,0,W,H,timeOfDay()==='night'?'#171a52a3':'#ec63582c');
        c.globalCompositeOperation='source-over';
      }
      building();
    }

    function windowWall(x,y,w,h,panes){
      const rnd=random(x*9);
      box(x,y,w,h,'#527999',navy,2);
      const n=timeOfDay()==='night', d=timeOfDay()==='dusk';
      const glazing=c.createLinearGradient(0,y,0,y+h);
      glazing.addColorStop(0,n?'#364578':d?'#d57f76':'#5cb8d8');
      glazing.addColorStop(.63,n?'#7883ab':d?'#ffda9d':'#ceeff4');
      rect(x+3,y+3,w-6,h-6,glazing);
      for(let j=x+3;j<x+w-10;j+=9){
        const hh=8+round(rnd()*(h*.57));
        rect(j,y+h-hh-2,9,hh,n?'#46558a':d?'#b68c9e':'#64b4cf');
        for(let k=0;k<hh/8;k++)rect(j+2,y+h-hh+1+6*k,3,3,n?'#ffcb71':'#92d7e5');
      }
      c.save();c.beginPath();c.rect(x+2,y+2,w-4,h-4);c.clip();
      for(let i=0;i<panes;i++){
        const l=x+i*(w-1)/panes;
        line(l+23,y,l-6,y+h,6,'#ffffff21');line(l+30,y,l+1,y+h,2,'#ffffff35');
      }
      c.restore();
      for(let i=1;i<panes;i++){
        const l=x+i*(w-1)/panes;
        rect(l-1,y+1,3,h-2,blue);rect(l-1,y+1,1,h-2,'#f6f7ce');
      }
      rect(x+1,y+4,w-2,3,'#222c4936');rect(x-1,y+h,w+2,2,navy);
      rect(x-1,y+h,w+2,1,cream);
    }
    function plant(x,y,size=1){
      c.save();c.translate(x,y);c.scale(size,size);
      ellipse(1,0,9,2,'#15203d44');
      for(let i=-2;i<3;i++){
        let dx=i*4, dy=Math.abs(i)*3-26;
        line(0,-6,dx,dy+2,2,dark);line(0,-8,dx,dy,1,'#80bf4d');
        line(dx*.45,dy+6,dx,dy,5,'#106d58');line(dx*.45-1,dy+4,dx-1,dy-1,4,'#31a556');line(dx,dy,dx-1,dy+1,2,'#95d655');
      }
      box(-6,-10,13,11,cream);rect(2,-9,4,9,'#cca98a');box(-7,-12,15,4,snow);c.restore();
    }
    function light(x,y){
      rect(x-13,y,26,3,steel);rect(x-11,y+2,22,3,snow);rect(x-9,y+5,18,2,'#fff6b8');
      for(let j=0;j<20;j++)rect(x-10-j*.4,y+5+j,20+j*.8,1,'#ffffcb28');
    }
    function barbell(x,y,size,col,edge){
      c.save();c.translate(round(x),round(y));c.scale(size,size);
      rect(-13,-1,27,3,edge);rect(-10,-1,19,2,col);
      for(let s of [-1,1]){
        rect(7*s-2,-6,5,13,edge);rect(10*s-1,-4,3,9,edge);
        rect(7*s-1,-5,3,11,col);rect(10*s,-3,1,7,col);
      }
      c.restore();
    }
    function plate(x,y,r,body){
      ellipse(x,y,r,r,nightInk);ellipse(x,y,r-2,r-2,body);ellipse(x,y,round(r*.46),round(r*.46),navy);
      rect(x-1,y-1,3,3,ice);rect(x-1,y-r+2,3,1,cream);
    }
    function lift(){
      box(311,216,57,73,'#514c5d',ink,2);
      for(let j=0;j<2;j++){
        const x=315+j*25;
        box(x,221,25,66,'#97abba',navy);rect(x+1,222,2,63,ice);rect(x+19,222,4,63,'#7c93a8');
        rect(x+4,230,6,36,'#acc8d5');rect(x+3,267,19,1,steel);
        box(x+6,227,13,19,blue);rect(x+7,228,11,2,steel);line(x+13,229,x+7,239,2,'#93b7cd');
      }
      box(327,217,25,8,'#12253a');rect(330,220,4,3,mint);rect(331,219,2,1,mint);
      rect(345,219,4,3,orange);rect(346,222,2,1,orange);
    }
    function desk(){
      box(173,220,101,47,state.unstaffed?'#24445c':'#307f86',blue,2);rect(175,223,97,2,dark);
      for(let x=179;x<272;x+=6)rect(x,224,1,41,'#236178');
      barbell(200,241,1.3,state.unstaffed?mint:peach,ink);
      for(let j=0;j<3;j++){
        line(220+7*j,250,231+7*j,231,3,j===1?cream:orange);
      }
      rect(217,254,44,2,'#5fecc7');
      windowWall(279,224,26,36,1);
      box(285,247,13,13,'#6bcade',navy);rect(287,248,3,10,ice);
      box(282,258,19,28,'#edf5e6',blue);rect(284,261,15,10,blue);
      rect(287,262,3,3,orange);rect(294,262,3,3,aqua);rect(284,278,15,4,'#c2cac5');
      plant(163,287,1.24);
    }
    function counter(){
      ellipse(227,287,55,3,'#16244a38');box(176,264,103,23,'#bc5b37',ink,2);
      rect(179,267,97,15,'#ed8336');rect(179,281,97,2,'#ffb34e');
      for(let i=184;i<274;i+=7)rect(i,269,2,12,'#dc6838');
      box(172,262,110,6,navy);rect(173,262,108,2,cream);
      if(state.unstaffed){
        // Selbstbedienungsterminal statt leerem Personalbildschirm.
        rect(179,267,97,15,'#174457');
        rect(179,267,97,1,mint);rect(179,281,97,2,aqua);
        for(let i=183;i<275;i+=7)rect(i,269,2,12,'#275e70');
        center('SELF CHECK-IN',226,271,snow);
        box(180,249,22,13,blue,ink,2);rect(182,251,18,8,'#143e4d');
        for(let i=0;i<3;i++)rect(184,252+i*2,10+(i%2)*4,1,mint);
        return;
      }
      box(193,245,21,13,blue,ink,2);rect(196,247,15,1,steel);rect(203,251,3,2,ice);
      rect(201,258,5,4,ink);rect(198,260,11,2,ink);
      soft(226,270,28,12,navy);barbell(240,275,.76,cream,ink);
      box(259,255,8,7,'#e8c092');rect(258,254,10,2,ink);rect(260,254,6,1,cream);
      box(247,260,11,2,cream,cream);
    }
    // Die Gegensprechanlage ist reine Kulisse. Ein Signal stammt immer aus dem Spielstand.
    function remoteDesk(){
      const manual=state.detection==='witness',video=state.detection==='video';
      const color=manual?ice:state.signal==='offline'?'#ff785f':state.signal==='normal'?mint:gold;
      rect(233,256,14,6,ink);rect(235,256,10,5,blue);rect(229,260,22,2,navy);
      box(213,230,54,28,blue,ink,2);rect(217,233,46,22,nightInk);
      center(manual?'MELDEN':video?'VIDEO':'SENSOR',240,235,color);
      for(let j=0;j<10;j++){
        const h=state.signal==='offline'&&!manual?1:round(3+2*sin(t*4+j*.8));
        rect(220+j*4,252-h,3,h,color);
      }
      if(manual)return;
      // Fiktive Quelle über der Eingangstür, nie in den Trainingsräumen.
      if(video){
        box(127,217,12,8,ice);box(125,219,6,6,blue);
        rect(126,220,3,3,color);rect(139,219,4,3,ink);
      }else{
        box(101,218,23,6,blue);rect(103,220,5,2,color);rect(117,220,5,2,color);
      }
    }
    function lockerRoom(){
      for(let k=0;k<8;k++){
        const x=378+k*18;
        box(x,230,18,50,k%3===0?'#388999':'#44acaf',navy);
        rect(x+1,231,2,47,'#87d9c8');rect(x+14,231,3,47,'#257886');
        for(let j=0;j<3;j++){rect(x+5,234+j*2,8,1,dark);rect(x+5,270+j*2,8,1,dark)}
        box(x+11,250,5,8,steel);rect(x+12,252,2,3,cream);
        rect(x+5,243,7,3,cream);
      }
      box(377,227,146,5,blue);rect(378,227,144,2,ice);
      rect(378,279,144,5,navy);rect(378,284,144,2,blue);
      for(let x of [387,450]){
        box(x+5,278,4,10,steel);box(x+49,278,4,10,steel);
        box(x,274,58,6,'#c86c3b');rect(x+1,275,56,2,peach);
      }
      soft(456,266,16,8,navy);rect(459,267,13,3,orange);box(460,263,7,4,dark);rect(461,264,5,2,navy);
      rect(478,265,5,9,ice);rect(479,264,3,2,orange);rect(478,270,5,3,aqua);
      plant(518,289,1.08);
    }
    function equipment(){
      const painted=c;
      c=fixtures;c.clearRect(0,0,W,H);
      // Laufbänder und Fahrrad. Das Band und das Schwungrad bewegen sich im Vordergrund.
      for(let x of [120,176]){
        box(x-22,172,46,7,blue);rect(x-20,173,41,2,nightInk);rect(x-20,176,37,1,orange);
        rect(x-17,179,5,2,ink);rect(x+16,179,5,2,ink);
        line(x+13,172,x+21,142,5,ink);line(x+12,172,x+20,142,2,steel);
        line(x+19,142,x+12,138,4,ink);line(x+14,139,x+18,141,2,aqua);
      }
      rect(207,176,36,4,ink);line(216,176,211,148,5,ink);line(216,176,211,148,2,steel);
      line(209,150,217,150,4,ink);line(228,166,240,136,4,ink);line(228,166,240,136,2,steel);
      line(228,139,241,136,3,ink);plate(229,166,12,orange);
      // Freihanteln, geführte Stange und Gewichte.
      for(let x of [269,312]){
        box(x,119,6,60,steel);rect(x+1,120,1,57,ice);
        for(let j=0;j<7;j++)rect(x+2,129+j*6,2,2,blue);
        box(x-3,175,12,5,blue);
      }
      box(266,117,54,6,steel);rect(267,118,52,1,ice);
      for(let j=0;j<2;j++){
        box(323+j*23,151,5,27,blue);
        rect(320,158+j*13,34,4,ink);rect(320,158+j*13,34,1,steel);
        for(let k=0;k<3;k++)barbell(325+k*11,155+j*13,.52,j?steel:orange,ink);
      }
      // Hantelbank mit einfarbig gepolsterter Liege.
      for(let x of [371,409]){
        line(x,162,x-3,179,5,ink);line(x,163,x-3,177,2,steel);rect(x-7,178,11,3,ink);
      }
      box(364,158,56,7,'#bd4354');rect(365,159,54,2,'#ff785f');
      box(408,131,5,32,steel);rect(407,130,8,3,ink);
      for(let x of [464,509,552]){
        soft(x-20,177,40,5,'#a95959');rect(x-18,177,36,3,x===509?'#85dbc0':'#ff9677');
      }
      c=painted;c.imageSmoothingEnabled=false;
      for(const [id,item] of Object.entries(stations)){
        const [sx,sw]=areas[copies[id]||id];
        c.drawImage(fixtures.canvas,sx,114,sw,71,item.dx??sx,114,item.width??sw,71);
        if(copies[id]){
          const x=round((item.l+item.r)/2);
          // Goldene Plakette mit Plus für zusätzliche Trainingsplätze.
          soft(x-6,106,13,12,ink);soft(x-5,107,11,10,gold);
          rect(x-3,111,7,2,ink);rect(x,109,2,6,ink);
        }
      }
      for(let x of [438,564]){
        box(x,112,12,20,navy);rect(x,111,12,2,ink);plate(x+6,124,5,steel);rect(x+5,115,3,2,ice);
      }
    }
    function rooftop(){
      // Solarkollektoren, Lüftung, Antenne und Leuchtreklame
      for(let x of [129,202,448,497,551])rect(x,58,5,14,ink);
      for(let i=0;i<4;i++){
        const x=441+i*28;
        for(let j=0;j<18;j++){
          const a=x-round(j*.4);
          rect(a,46+j,28,1,j===0||j===17?navy:j%6===0?steel:'#3b6595');
          for(let k=0;k<3;k++)rect(a+k*9,46+j,1,1,ice);
          rect(a+27,46+j,1,1,navy);
        }
      }
      rect(434,63,113,3,ink);
      for(let x of [121,165]){
        box(x,50,43,21,steel,ink,2);rect(x+2,52,39,2,cream);
        for(let j=0;j<4;j++)rect(x+5,56+3*j,16,2,navy);
        plate(x+31,61,7,ice);
      }
      for(let x of [224,412]){rect(x,49,6,24,ink);rect(x+1,49,2,22,blue)}
      if(timeOfDay()!=='day'){
        halo(244,49,78,'#ffc252');halo(381,49,69,'#ffb258');
      }
      soft(223,21,192,50,ink,6);soft(225,23,188,46,orange,5);
      soft(227,25,184,42,navy,4);rect(233,27,172,1,blue);
      const identity=state.brand||{},name=identity.name||'ShapeMyGym';
      if(state.signRaster){
        soft(236,30,32,32,cream,3);
        c.drawImage(state.signRaster,238,32,28,28);
      }else{
        soft(236,30,32,32,'#052b32',5);
        c.save();c.translate(237,29.5);c.scale(0.044,0.044);
        c.fillStyle=mint;c.fill(eaglePaths[0],'evenodd');
        c.fillStyle=snow;c.fill(eaglePaths[1],'evenodd');c.restore();
      }
      const deco=/^#[0-9a-f]{6}$/i.test(identity.accent)?identity.accent:aqua;
      rect(274,29,127,2,deco);
      if(name==='ShapeMyGym'){
        c.save();c.translate(237,24);c.scale(0.0515,0.052);
        c.fillStyle=snow;c.fill(eaglePaths[2],'evenodd');
        c.fillStyle=mint;c.fill(eaglePaths[3],'evenodd');
        c.fillStyle=snow;c.fill(eaglePaths[4],'evenodd');c.restore();
      }else{
        // Firmen mit Sonderzeichen behalten auch auf dem Schild ihre Schreibweise.
        c.save();c.textAlign='center';c.textBaseline='middle';c.font='bold 17px sans-serif';
        c.fillStyle=ink;c.fillText(name,337,46,129);
        c.fillStyle=cream;c.fillText(name,337,44,129);c.restore();
      }
      // Versetzte Leuchtröhren am Rand des Dachschilds.
      for(let side of [-1,1]){
        const left=side<0?209:412;
        for(let j=0;j<3;j++){
          const x=left+(side<0?6-j*4:j*4),k=37+j*7;
          box(x,k,13,5,navy);rect(x+1,k+1,11,2,j===1?cream:orange);
        }
      }
      const town=(identity.label||(windPark()?'Studio Süd':'Studio Nord')).toUpperCase();
      if(town.length<=18&&/^[0-9A-Z -]+$/.test(town))center(town,337,56,ice);
      else{c.save();c.textAlign='center';c.textBaseline='middle';c.fillStyle=ice;c.font='bold 9px sans-serif';c.fillText(town,337,59,126);c.restore()}
      if(town.length<=10){rect(277,59,23,1,aqua);rect(373,59,22,1,aqua)}
      for(let x of [233,404]){rect(x,30,2,2,gold);rect(x,59,2,2,gold)}
      rect(569,31,3,41,ink);rect(569,32,1,40,steel);box(567,27,7,8,orange);
      rect(562,40,17,2,navy);rect(564,46,13,2,navy);
    }
    function building(){
      ellipse(340,304,258,7,'#16244a38');rooftop();
      box(87,69,498,236,blue,ink,3);
      rect(89,74,493,227,navy);
      const rooms=[
        [94,79,158,'#9ccfcd','#629ea9','#88abb8'],[260,79,164,'#a0b6ca','#7892a7','#748ba2'],
        [432,79,146,'#ffbc81','#dda16a','#eeb671'],[94,203,214,'#ffd899','#db995d','#efbb85'],
        [310,203,58,'#b4c6cf','#748ca4','#9ab0be'],[372,203,206,'#e0ca9d','#c19878','#d9ad7f']
      ];
      for(let [x,y,w,wall,shade,floor] of rooms){
        const top=y===79, h=top?92:78;
        rect(x,y,w,h,wall);rect(x,y+h-12,w,11,shade);rect(x,y+h-3,w,3,blue);
        rect(x,y,w,5,shade);rect(x,y,3,h,'#1c344d29');
        rect(x,y+h,w,top?17:15,floor);
        for(let j=0;j<3;j++){
          const yy=y+h+1+j*5;
          rect(x,yy,w,1,'#2d374833');rect(x,yy+1,w,1,'#fffdda35');
          for(let i=x+3+(j%2)*18;i<x+w;i+=37)rect(i,yy+1,1,4,'#2d374833');
        }
      }
      for(let x of [107,210,270,393,443,554])light(x,81);
      for(let x of [180,280,395,500])light(x,204);
      windowWall(100,105,145,54,5);windowWall(266,106,152,52,5);
      windowWall(452,106,106,52,3);
      for(let x of [94,260,432,578]){rect(x-5,78,3,110,steel);rect(x-6,78,1,110,ice)}
      studioLighting();equipment();desk();lift();lockerRoom();
      for(let y of [70,188,296]){
        const ground=y===296,h=ground?10:14;
        box(84,y,503,h,navy,ink,2);rect(86,y+2,499,2,blue);
        if(!ground){rect(86,y+2,499,4,orange);rect(86,y+2,499,1,peach);rect(86,y+6,499,1,'#af442b')}
        for(let x=92;x<585;x+=28)rect(x,y+h-5,2,2,steel);
      }
      tile('CARDIO',171,88,mint);tile('KRAFT',343,88,orange);tile('KURSE',506,88,gold);
      if(state.unstaffed)tile('FERNDIENST',223,207,mint);
      else tile('EMPFANG',223,207,orange);
      tile('UMKLEIDE',449,207,aqua);
      // Linke Eingangstür und rechter Seitenausgang.
      box(91,221,42,83,blue,ink,2);rect(95,227,34,75,navy);rect(100,230,24,69,'#385170');
      box(530,219,45,77,navy,ink,2);rect(534,223,37,71,blue);
      windowWall(535,224,35,69,2);rect(536,259,34,3,navy);rect(537,260,31,1,peach);
      box(532,205,41,14,'#10855c',ink,1);center('EXIT',549,208,snow);
      line(563,211,569,211,1,snow);line(567,209,569,211,1,snow);line(567,213,569,211,1,snow);
      box(72,215,79,11,orange,navy,2);rect(73,217,77,2,peach);
      rect(77,226,65,2,'#a94832');tile('EINGANG',111,203,mint);
      box(132,232,14,19,'#fff4c9',ink);rect(134,234,10,3,'#189556');
      rect(137,239,4,8,'#279763');rect(135,241,8,4,'#279763');
      box(129,251,20,27,'#0f7a58',ink,2);box(132,254,14,16,'#d7e792');ellipse(139,262,5,5,'#bb2335');
      ellipse(138,261,3,3,'#ff6339');rect(133,273,12,2,cream);
      rect(93,305,39,5,'#927b6b');rect(97,306,31,3,'#bb956e');
      // Stadtmöbel am Gehweg.
      lamp(34,293);bike(610,304);plant(582,302,1.42);
      awning();shiftSign();
    }
    function lamp(x,y){
      ellipse(x+3,y,10,2,'#16244a40');box(x-5,y-12,11,12,blue);box(x-2,y-86,5,75,steel);
      box(x-6,y-91,22,6,blue);box(x+9,y-88,9,8,cream);
      soft(x+5,y-84,16,4,ink);rect(x+7,y-80,12,3,cream);
      if(timeOfDay()!=='day')for(let j=0;j<73;j++)rect(x+8-j*.3,y-78+j,11+j*.6,1,'#ffdf9426');
    }
    function bike(x,y){
      ellipse(x,y+1,27,3,'#16244a38');
      for(let w of [-14,14]){
        ellipse(x+w,y-10,11,11,ink);ellipse(x+w,y-10,9,9,steel);ellipse(x+w,y-10,8,8,ice);
        for(let j=0;j<8;j++)line(x+w,y-10,x+w+cos(j*.785)*8,y-10+sin(j*.785)*8,1,steel);
      }
      for(let k of [[-14,-10,-6,-22],[-14,-10,0,-8],[-6,-22,0,-8],[-6,-22,9,-22],[0,-8,9,-22],[14,-10,9,-25]]){
        let [a,b,d,e]=k;
        line(x+a,y+b,x+d,y+e,3,ink);line(x+a,y+b,x+d,y+e,1,orange);
      }
      line(x-7,y-21,x-9,y-26,3,navy);rect(x-14,y-28,10,3,ink);
      line(x+9,y-25,x+15,y-29,3,ink);rect(x+13,y-30,5,3,ink);plate(x,y-8,4,steel);
    }

    function person(x,y,id,pose,phase=0,dir=1,look=null){
      const [skin,tan,hair,glint,shirt,shade,style,accessory]=look?
        [look.skin,look.tan,look.hair,look.glint,look.shirt,look.shade,look.style,look.accessory]:cast[id%cast.length];
      const walk=pose==='walk', run=pose==='run', up=pose==='squat', dance=pose==='dance', ride=pose==='ride',
            wave=pose==='wave', scan=pose==='scan', front=up||dance||wave||pose==='idle'||pose==='locker'||pose==='curl';
      const step=sin(phase), bounce=round((1+sin(phase))*2);
      let hip=run?-18-round(Math.abs(step)*3):walk?-18-round(Math.abs(step)):up?-18+bounce*2:ride?-18:dance?-17-bounce/2:-18;
      const lean=run?4:ride?5+round(step):walk?1:pose==='waiting'?1+bounce/2:0;
      const neck=hip-13, head=neck-12+(!run&&!walk&&!ride&&step<-.7?1:0);
      c.save();c.translate(round(x),round(y));c.scale(dir,1);
      const put=(x1,y1,x2,y2,w,col)=>{
        line(x1,y1,x2,y2,w+2,ink);line(x1,y1,x2,y2,w,col);
      };
      function leg(kx,ky,fx,fy,side){
        const root=front?side*3:side, pants=side>0?blue:navy;
        put(kx,ky,fx,fy-3,4,style?pants:side>0?skin:tan);
        put(root,hip,kx,ky,5,pants);
        if(side>0)line(root+1,hip,kx+1,ky,1,steel);
        soft(fx-3,fy-4,9,5,ink,1);rect(fx-2,fy-3,6,2,side>0?shirt:shade);rect(fx-2,fy-1,7,1,snow);rect(fx+3,fy-2,1,1,snow);
      }
      for(let s of [-1,1]){
        if(walk||run){
          const stride=(run?13:8)*step*s, kick=Math.max(0,cos(phase)*s), jump=(run?7:4)*kick;
          leg(stride*.57+jump,-10-jump,stride-jump*.35,-jump,s);
        }else if(ride){
          leg(9+3*s*step,-13-3*s*cos(phase),5+5*s*step,-5+5*s*cos(phase),s);
        }else if(up){
          leg(s*(7+bounce),hip/2,s*9,0,s);
        }else if(dance){
          leg(s*6+step*4,-9,s*10+step*2,0,s);
        }else leg(s*4,-9,s*5,0,s);
      }
      function arm(s){
        const root=front?s*5:s*3+lean,h=neck+3,col=s===1||front?skin:tan;
        let elbow=root+s*2,ey=h+6,px=root+s*1,py=h+13;
        if(walk||run){
          elbow=root-s*step*7;ey=h+6;
          px=elbow+(run?5:-s*step*4);py=run?ey-4-s*step*4:ey+4;
        }else if(ride){elbow=11;ey=h+4;px=17;py=-28}
        else if(up){elbow=10*s;ey=h+4;px=12*s;py=h-4}
        else if(dance){const side=s*step;elbow=10*s;ey=h-6*side;px=15*s;py=h-11*side-3}
        else if(wave&&s>0){elbow=10;ey=h+1;px=11+step*4;py=h-7}
        else if(scan&&s>0){elbow=8;ey=h+6;px=13;py=h+1}
        else if(pose==='curl'){
          const progress=(1+sin(phase+s*.25))/2;
          elbow=7*s;ey=h+7;px=s*(13-progress*4);py=ey+4-12*progress;
        }
        else if(pose==='water'&&s>0){elbow=9;ey=h+5;px=6;py=h-4+step}
        else if(pose==='chat'&&s>0){elbow=8;ey=h+6;px=12;py=h+3+step*4}
        else if(pose==='waiting'&&s>0){elbow=8;ey=h+6;px=4;py=h+4+step*2}
        else if(pose==='locker'){elbow=s*8;ey=h+6;px=s*5;py=h+1-4*step}
        put(root,h,elbow,ey,3,col);put(elbow,ey,px,py,3,col);
        line(root,h,elbow*.5+root*.5,h+.5*(ey-h),4,shade);
        if(pose==='curl'){box(px-4,py-1,9,3,steel);for(const d of [-1,1])box(px+4*d-1,py-4,4,8,orange)}
        if(pose==='water'&&s===1){box(px,py-2,8,5,aqua);rect(px+1,py-2,4,1,cream);rect(px,py-2,2,5,snow)}
        if(pose==='waiting'&&s===1){
          box(px-2,py-5,6,8,navy);rect(px-1,py-4,4,5,ice);
          rect(px-1,py-bounce,3,1,dark);rect(px,py+1,2,1,mint);
        }
        if(scan&&s===1){box(px-1,py-5,6,10,navy);rect(px,py-4,4,6,mint);rect(px+1,py-3,2,3,ink)}
      }
      if(!front)arm(-1);
      // Sportshirt und Hosenbund
      for(let j=0;j<14;j++){
        const dx=round(lean*(13-j)/13),w=j<3||j>8?5:6;
        rect(dx-w,neck+j,w*2+1,1,ink);rect(dx-w+1,neck+j,w*2-1,1,shirt);
        rect(dx-w+1,neck+j,2,1,shade);
      }
      rect(-5,hip-1,11,4,navy);rect(-4,hip-1,9,1,ink);rect(-4,hip,2,2,blue);
      rect(lean+1,neck+4,3,1,cream);rect(lean,neck+5,2,1,cream);
      if(front)arm(-1);arm(1);
      if(pose==='bag'){
        put(-3,neck+2,2,hip,2,shade);box(-12,hip-6,17,10,shirt);
        rect(-10,hip-5,9,8,shade);rect(-9,hip-2,6,1,cream);
      }
      if(wave){rect(-2,neck+5,4,2,snow);rect(-1,neck+6,3,1,aqua)}
      if(up){rect(-21,neck-2,43,3,ink);rect(-20,neck-1,41,1,ice);
        for(let s of [-1,1]){box(s*17-2,neck-8,6,15,blue);rect(s*17-1,neck-6,1,11,steel);box(s*22-1,neck-6,3,11,orange)}
      }
      rect(lean-2,neck-3,5,5,tan);
      // Kopf mit Pferdeschwanz, Dutt oder Kurzhaarfrisur
      c.translate(lean,round(head));
      if(style===1){
        const swing=run?round(cos(phase*2)*2)-2:round(step*1.5);
        soft(-12,1,8,7,hair);soft(-13,4+swing,5,8,hair);rect(-12,4+swing,2,4,glint);rect(-8,2,2,4,shirt);
      }
      if(style===2){soft(-7,-6,9,8,hair);rect(-5,-5,5,2,glint);rect(-6,0,6,2,shirt)}
      soft(-7,-2,14,15,ink);soft(-6,-1,12,13,tan);
      rect(-5,2,11,8,skin);rect(-3,10,8,2,skin);
      soft(-7,-3,14,7,hair);rect(-7,1,3,7,hair);rect(-5,-2,7,2,glint);rect(0,0,5,1,glint);
      rect(-5,3,4,2,hair);rect(-6,7,2,2,tan);
      if(!front){rect(-4,4,2,3,hair);rect(6,7,2,2,skin)}
      const blink=sin(t*1.78+id*3)>.996;
      for(let eye of front?[-3,3]:[2,5]){rect(eye,6,1,blink?1:2,nightInk)}
      rect(front?-1:3,10,3,1,hair);rect(front?-4:1,9,2,1,tan);
      // Frisuren und Sportzubehör in derselben Pixelgröße wie das Gesicht.
      if(style===3){
        for(let i=0;i<5;i++){
          const sx=-6+i*3,sy=-1-(i===2?3:i===0||i===4?0:2);
          ellipse(sx,sy,3,3,hair);rect(sx-1,sy-2,2,1,glint);
        }
      }
      if(style===4){soft(-8,0,4,12,hair,1);rect(-7,1,1,8,glint);if(front)rect(5,1,3,10,hair)}
      if(accessory===1||(!look&&(id===1||id===5))){rect(-6,2,13,2,cream);rect(-6,3,13,1,shirt)}
      if(accessory===2){
        soft(-7,-5,13,6,ink);rect(-5,-4,9,1,ice);rect(-5,-2,10,5,hair);
        box(-8,3,5,7,shirt);rect(-7,5,2,2,cream);if(front)box(5,3,4,7,shirt);
      }
      if(accessory===3){
        rect(-6,5,14,1,ink);
        for(let i of (front?[-3,3]:[2,6])){rect(i-2,5,1,4,ink);rect(i+2,5,1,4,ink);rect(i-1,8,3,1,ink)}
      }
      if(accessory===4){
        soft(-7,-4,14,6,ink);soft(-6,-3,12,6,shirt);
        rect(-6,0,13,3,shade);rect(-1,1,12,2,ink);rect(-1,1,11,1,shirt);rect(0,-2,2,2,cream);
      }
      c.restore();
    }
    function bench(look,k){
      // Auf der Bank bleibt dieselbe Person erkennbar wie zuvor am Eingang.
      const dy=-round((1+sin(k))*6);
      const {skin,tan,hair,glint,shirt,shade,style,accessory}=look;
      line(382,154,366,147,8,ink);line(382,154,366,147,5,navy);
      line(366,147,360,174,6,ink);line(366,148,360,174,4,style?blue:skin);
      box(353,174,11,5,shirt);rect(354,177,9,1,cream);
      box(375,148,26,10,shirt);rect(380,149,18,3,shade);rect(375,149,7,8,blue);
      if(style===1||style===2)soft(405,148,11,10,hair);
      soft(396,144,14,14,ink);soft(397,145,12,12,skin);
      rect(406,146,4,10,hair);rect(401,146,2,2,ink);rect(398,147,1,3,tan);
      rect(404,145,4,10,hair);rect(406,146,3,4,glint);rect(402,145,2,1,hair);
      rect(397,151,7,2,tan);if(accessory===2)box(402,148,7,7,shirt);
      line(394,154,384,145+dy/2,6,ink);line(384,145+dy/2,391,140+dy,6,ink);
      line(394,154,384,145+dy/2,4,tan);line(384,145+dy/2,391,140+dy,4,skin);
      plate(391,140+dy,7,steel);
    }
    function staff(){
      if(!state.unstaffed)person(242,281,7,'wave',t*3);
      counter();
      if(state.unstaffed)remoteDesk();
      rect(569,29,3,3,sin(t*4)>0?'#ff3e34':cream);
    }
    // Das Bewegungsmodell hält nur Bildpositionen und interpoliert zwischen
    // bestätigten Momentaufnahmen. Ein Neuladen ändert keinen Trainingsplan.
    let actors=new Map(), departing=new Map(), equipmentList=[], highlights=[];
    let followGuest=null;
    const overflow=new Map();
    let hits=[],lastUpdate=null,fastForward=false,effects=[];
    const sprite=layer();sprite.canvas.width=62;sprite.canvas.height=58;
    const arrivalTime=2.62;
    const own=(object,key)=>Object.prototype.hasOwnProperty.call(object,key);
    const isFocused=(type,id)=>state.highlight?.type===type&&state.highlight.id===id;
    const tempo=g=>g.pace==='schnell'?1.2:g.pace==='ruhig'?0.84:1;
    const origin={x:159,y:294};
    const poses={change:'locker',rest:'water',chat:'chat',entry:'idle',leave:'bag',wait:'waiting',walk:'idle'};
    const fixed=g=>own(stations,g.station)&&(g.phase==='course'||g.phase==='train');
    function targets(guests){
      // Bei Gedränge stehen die Wartenden vor der betreffenden Gerätezeile.
      // In sehr dichten Gruppen bleiben alle IDs über die Gästeliste anwählbar.
      const priority=g=>fixed(g)?2:isFocused('guest',g.member_id)?1:0;
      const goals=new Map(),ordered=guests.slice().sort((a,b)=>priority(b)-priority(a)||a.member_id-b.member_id);
      const positions=[],counts=new Map();
      overflow.clear();
      const pick=(key,lo,hi,x)=>{
        let best=0,cost=Infinity;
        const room=positions.filter(p=>p.k===key);
        for(let xx=lo;xx<=hi;xx+=3){
          const gap=room.reduce((n,p)=>Math.min(n,Math.abs(p.x-xx)),1000);
          const score=Math.max(0,23-gap)*20+Math.abs(xx-x)+(gap<9?500:0);
          if(score<cost){best=xx;cost=score}
        }
        return best;
      };
      for(const g of ordered){
        const id=g.member_id, item=stations[g.station], zone=own(zones,g.zone)?g.zone:'desk';
        const roomCount=(counts.get(zone)||0)+1;
        counts.set(zone,roomCount);
        if(roomCount>12){
          // Für Lasttests bis 500 Gäste. Belegte Stationen und der gewählte
          // Gast haben Vorrang. Die Liste enthält weiterhin alle Personen.
          overflow.set(zone,roomCount-12);
          continue;
        }
        const [l,h,width]=zones[zone],high=h<150;
        let x,y,pose=poses[g.phase]||'idle',dir=1,small=false;
        if(fixed(g)){
          ({x,y,pose}=item);
        }else if(g.phase==='leave'){
          x=pick('lockers',464,515,514);y=293;
        }else{
          const lo=l+15,hi=l+width-17;
          let suggested=l+width*.5+((id*71)%41)-20;
          if(item&&high){
            const sign=item.x>l+width/2?-1:1;
            suggested=item.x+23*sign;dir=-sign;
          }else if(zone==='desk'){
            suggested=g.phase==='entry'?175:g.phase==='rest'?293:g.phase==='chat'?210:199;
          }else if(zone==='lockers')suggested=398+((id*29)%102);
          if(g.phase==='chat'&&g.partner!=null){
            const partner=goals.get(g.partner);
            if(partner)suggested=partner.x+(partner.x+27<=hi?27:-27);
          }
          x=pick(zone,lo,hi,clamp(suggested,lo,hi));
          const adjacent=positions.filter(p=>p.k===zone&&Math.abs(p.x-x)<21).length;
          small=adjacent>0||high&&!!item;
          y=high?185:294;
          if(adjacent)y-=Math.min(13,adjacent*4);
          if(g.phase==='rest')dir=x>l+width/2?-1:1;
          if(g.phase==='change')dir=id%2?-1:1;
        }
        positions.push({x,k:g.phase==='leave'?'lockers':zone});
        goals.set(id,{x,y,pose,dir,small});
      }
      for(const g of guests){
        if(g.phase==='chat'&&goals.has(g.member_id)&&goals.has(g.partner)){
          const goal=goals.get(g.member_id);
          goal.dir=goals.get(g.partner).x>goal.x?1:-1;
        }
      }
      return goals;
    }
    function route(from,to,start,g={}){
      const onTop=from.y<230,across=onTop!==(to.y<230);
      const stops=[{x:from.x,y:from.y,at:start}];
      const speed=102*tempo(g);
      function add(x,y,lift=false){
        const a=stops[stops.length-1],len=Math.hypot(x-a.x,y-a.y);
        if(len>=1)stops.push({x,y,at:a.at+(lift?0.82:len/speed),lift});
      }
      if(from.lift){
        add(339,to.y<230?184:293,true);
      }else if(across){
        add(339,onTop?184:293);
        add(339,onTop?293:184,true);
      }
      add(to.x,to.y);
      // Ein schnell laufender Tag überspringt Zwischenbilder. Den in der
      // Spielwelt bereits abgeschlossenen Weg nicht in Echtzeit nachspielen.
      const duration=stops[stops.length-1].at-start;
      const limit=g.phase==='walk'||g.phase==='leave'?1.9:2.55;
      if(duration>limit)for(const p of stops)p.at=start+(p.at-start)*limit/duration;
      return stops;
    }
    function position(actor){
      const {stops,goal}=actor;
      for(let j=1;j<stops.length;j++){
        const a=stops[j-1],b=stops[j];
        if(b.at<=t)continue;
        const u=clamp((t-a.at)/(b.at-a.at),0,1);
        const ratio=b.lift?(3-2*u)*u*u:u;
        return {x:a.x+(b.x-a.x)*ratio,y:a.y+(b.y-a.y)*ratio,
          pose:b.lift?'idle':'walk',dir:b.x>=a.x?1:-1,lift:b.lift?(b.y<a.y?1:-1):0,walking:true};
      }
      return goal;
    }
    function syncActors(changedSite){
      const next=new Map(),training=state.training;
      equipmentList=(training?.stations||[]).filter(s=>own(stations,s.id));
      const rows=training?.guests||(state.people||[]);
      const guests=rows.filter(g=>g&&Number.isInteger(g.member_id));
      const goals=targets(guests);
      const jump=training&&Number.isFinite(training.elapsed)&&lastUpdate!=null&&
        (training.elapsed<lastUpdate||training.elapsed-lastUpdate>12);
      lastUpdate=training?.elapsed;
      fastForward=!!jump;
      const cut=changedSite||fastForward||!state.speed;
      if(cut)effects=[];
      if(cut){visitors=[];following.clear()}
      departing.clear();
      for(const g of guests){
        const id=g.member_id,prev=!cut&&actors.get(id),goal=goals.get(id);
        if(!goal)continue;
        const actor={g,goal,look:appearance(id,g.look),stops:[]};
        if(prev){
          if(prev.g.motivation!==g.motivation&&Number.isInteger(g.motivation)&&Number.isInteger(prev.g.motivation)){
            const change=g.motivation-prev.g.motivation;
            effects.push({id,gain:change>0,amount:Math.abs(change),at:t});
          }
          if(goal.x===prev.goal.x&&goal.y===prev.goal.y)actor.stops=prev.stops;
          else{
            const incoming=visitors.find(v=>v.mid===id&&v.allowed&&!v.exit);
            actor.stops=incoming?route(origin,goal,t+arrivalTime-incoming.age,g):route(position(prev),goal,t,g);
          }
        }
        next.set(id,actor);
      }
      if(!cut)actors.forEach((prev,id)=>{if(!next.has(id))departing.set(id,prev)});
      actors=next;effects=effects.slice(-16);
      visitors=visitors.filter(v=>!v.incoming||actors.has(v.mid));
    }
    function liftCabin({x,y,lift}){
      // Gläserner Aufzug vor dem mittleren Schacht. Die Pfeile markieren die Fahrtrichtung.
      const l=x-17,r=y-56;
      soft(l-2,r-2,39,61,'#15224572');
      box(l,r,35,59,'#305875',ink,2);rect(l+3,r+5,29,51,'#83bed5');
      rect(l+1,r+4,2,50,ice);rect(l+32,r+4,2,50,steel);
      rect(l+4,r+57,27,1,orange);rect(l+4,r+6,27,1,cream);
      box(l+11,r-3,13,9,navy);
      for(let j=0;j<4;j++)rect(x-j,r+1+lift*(j-1),2*j+1,1,mint);
    }
    function bubble(x,y,kind,number){
      const bad=kind==='low',talk=kind==='chat';
      const w=number>9?25:19;
      soft(x-w/2,y-9,w,15,ink);
      soft(x-w/2+2,y-7,w-4,11,bad?'#ff8b67':talk?mint:cream);
      rect(x-1,y+6,4,2,ink);rect(x,y+8,2,1,ink);
      if(talk){
        for(let i=0;i<3;i++)rect(x-5+i*4,y-2-(sin(t*5-i*1.6)>.23?2:0),2,2,ink);
      }else if(bad){
        rect(x-3,y-4,2,2,ink);rect(x+2,y-4,2,2,ink);
        rect(x-2,y,4,1,ink);rect(x-3,y+1,1,1,ink);rect(x+2,y+1,1,1,ink);
      }else center(String(number||'?'),x,y-5,ink);
    }
    function actorShape(a,p){
      const {g,look}=a,{pose,dir}=p;
      const id=g.member_id,small=p.small;
      const x=round(p.x),y=round(p.y),k=pose==='dance'?t*2.9+x*.003:t*tempo(g)*({run:9,ride:6.4,walk:10,curl:3.4}[pose]||2.55)+id*2.7;
      const wide=pose==='bench',selected=isFocused('guest',id);
      if(p.lift)liftCabin({x,y,lift:p.lift});
      else ellipse(x,y,wide?24:small?10:13,3,'#15193148');
      if(selected)ellipse(x,y,15,3,gold);
      if(wide){
        const spot=stations.bench;
        if(!spot.width)bench(look,k);
        else{
          const painted=c;c=fixtures;c.clearRect(349,110,76,75);
          bench(look,k);
          c=painted;c.imageSmoothingEnabled=false;
          const span=Math.min(67,spot.width+6);
          c.drawImage(fixtures.canvas,352,110,67,75,x-round(span*.55),110,span,75);
        }
      }
      else{
        if(small){
          // Erst in nativer Pixelgröße zeichnen. Beim Verkleinern der
          // vorderen Reihe bleiben Konturen und Augen exakt gerastert.
          const paint=c;c=sprite;c.clearRect(0,0,62,58);
          person(31,56,id,pose,k,dir,look);c=paint;c.imageSmoothingEnabled=false;
          c.drawImage(sprite.canvas,x-26,y-47,52,49);
        }
        else person(x,y,id,pose,k,dir,look);
        if(pose==='run'){
          // Zwei Schritte pro Umlauf. Auch ein verschobenes drittes Band
          // bleibt innerhalb seiner tatsächlichen Stellfläche.
          const ratio=(stations[g.station].width||46)/46;
          rect(x+10*ratio,147,12*ratio,3,ink);
          for(let i=0;i<5;i++){
            const dx=(i*8+40-round(k*32/Math.PI)%40)%40-20;
            rect(x+dx*ratio,173,2*ratio,1,steel);
          }
          const display=x+round(17*ratio);
          box(display-5,135,10,7,nightInk);
          for(let j=0;j<4;j++)rect(display-4+j*2,140,1,-2-round(sin(k-j)),mint);
          const flick=sin(k*.5);
          if(flick>0)rect(x-9-5*flick,y-43+flick*5,2,2,snow);
        }
        if(pose==='ride'){
          const ratio=(stations.bike.width||36)/36;
          const hub=x+round(18*ratio);
          rect(hub-2,136,9,3,ink);rect(hub+2,135,4,1,cos(k)>0?mint:ice);
          // Kurbellänge und Phase entsprechen exakt dem vorderen Fuß.
          const pedal=x+5+5*sin(k),foot=y-5+5*cos(k);
          line(x+5,y-5,pedal,foot,3,ink);line(x+5,y-5,pedal,foot,1,ice);
          rect(pedal-2,foot,7,2,ink);rect(pedal-1,foot,4,1,orange);
          for(let j=0;j<3;j++){
            const a=j*2*Math.PI/3-2*k;
            line(hub,166,hub+sin(a)*7*ratio,166+cos(a)*7,1,steel);
          }
          rect(hub-1,165,3,3,cream);
        }
      }
      const top=y-(wide?34:small?41:46),half=wide?23:small?9:11;
      hits.push({type:'guest',id,label:g.name||'Gast',state:phases[g.phase]||'Training',
        l:x-half,r:x+half,top,bottom:y,x,y:round((top+y)*.5)});
      if(p.walking)return;
      if(state.waitView&&g.phase==='wait'&&Number.isInteger(g.phaseMinutes)){
        const color=g.phaseMinutes>=g.patience*.75?orange:gold;
        highlights.push(()=>{
          const text=g.phaseMinutes+'M',w=text.length*6+8;
          const yy=top-18;
          soft(x-round(w/2),yy,w,14,ink,1);
          center(text,x,yy+3,color);
          if(selected)arrow(x,yy-5,mint);
        });
        return
      }
      const feedback=effects.find(e=>e.id===id);
      if(feedback){
        const {gain,at,amount}=feedback;
        const yy=top-13-round(13*(t-at));
        highlights.push(()=>{
          soft(x-12,yy-3,25,14,ink);
          const tint=gain?mint:'#ff705b';
          sign((gain?'+':'-')+amount,x-(amount>=10?8:6),yy,tint);
          if(selected)arrow(x,top-5,gold);
        });
      }else if(selected){
        highlights.push(()=>arrow(x,top-9+round(sin(t*4)),gold));
      }else if(g.phase==='chat'){
        highlights.push(()=>bubble(x,top-11,'chat'));
      }else if(g.phase==='wait'){
        const s=equipmentList.find(item=>item.id===g.station);
        const n=(s?.queue||[]).indexOf(id)+1;
        highlights.push(()=>bubble(x,top-10,'wait',n));
      }else if(g.motivation<32){
        highlights.push(()=>bubble(x,top-11,'low'));
      }
    }
    function feet(x,y,tint){
      for(const [a,b] of [[-11,0],[-8,2],[-2,1],[2,3],[8,-1],[12,0]]){
        rect(x+a,y+b,3,2,tint);rect(x+a-1,y+b+1,1,1,tint);
      }
    }
    function cone(x,y){
      box(x-8,y-3,17,4,navy);
      for(let j=0;j<13;j++){
        const w=Math.floor(j*.35)+2;
        rect(x-w,y-15+j,2*w+1,1,ink);rect(x-w+1,y-15+j,2*w-1,1,j===5||j===6||j===10?snow:orange);
      }
    }
    function defects(x,y,w){
      const offset=round(2*sin(t*4));
      box(x-w/2,y-24,w,9,peach,ink,1);
      for(let j=2;j<w-5;j+=8)line(x-w/2+j,y-17,x-w/2+j+4,y-22,3,ink);
      for(const d of [-1,1])box(x+d*round(w*.32)-2,y-15,4,14,steel);
      rect(x-5,y-32,10,8,ink);rect(x-3,y-31,6,6,'#ff4537');
      if(offset>=0){
        rect(x-2,y-30,4,3,cream);
        line(x-7,y-31,x-9,y-34,2,orange);line(x+7,y-31,x+9,y-34,2,orange);
      }
    }
    function roomDetails(){
      const cases=state.incidents||state.cases||[];
      const seen=kind=>cases.some(v=>v.kind===kind);
      if(seen('clean')){
        ellipse(491,291,20,3,'#377484');ellipse(495,290,13,2,'#90d4e4');
        for(let i=0;i<5;i++)rect(476+i*6,289+round(sin(t*4+i)),3,1,cream);
        feet(476,292,'#965441');cone(506,290);
      }
      if(seen('locker')){box(390,245,13,11,'#eb6958');center('!',396,247,snow)}
      if(seen('heat')){
        for(let j=0;j<3;j++)for(let d=0;d<12;d++)rect(208+j*6+sin(d*.5+t*3),109+d,2,1,'#fd6445');
      }
      if(seen('noise')){
        for(let j=0;j<3;j++){
          const x=448+j*8,y=123-(((t*5+5*j)%15)|0);
          rect(x,y-6,2,7,ink);rect(x,y-6,4,2,ink);ellipse(x-2,y,2,1,ink);
        }
      }
      if(seen('crowd')||seen('queue')||seen('overflow')){
        for(const [kind,x,y] of [['crowd',180,289],['queue',stations.bench.x-12,176],['overflow',517,182]]){
          if(!seen(kind))continue;
          for(let j=0;j<3;j++){
            const l=x+j*9;
            line(l,y-5,l+4,y-3,3,ink);line(l+4,y-3,l,y,3,ink);
            line(l,y-5,l+4,y-3,1,gold);line(l+4,y-3,l,y,1,gold);
          }
        }
      }
    }
    function stationLights(){
      for(const s of equipmentList){
        const {id,status}=s,station=stations[id],{l,r}=station;
        const color=leds[status]||steel,x=round((l+r)/2),w=r-l;
        // Statusleuchten in der Zwischendecke. Man kann ein Gerät auch
        // unter einer trainierenden Person gezielt über die Leiste wählen.
        box(l,189,w,11,ink);
        rect(l+2,190,w-4,9,navy);
        rect(l+3,191,w-6,1,blue);
        const queue=s.queue?.length||0;
        const light=queue?x-8:x;
        if(status==='busy'){
          for(let j=0;j<5;j++){
            const h=3+round((1+sin(t*3+j*1.7))*1.6);
            rect(light-10+j*5,round(195-h/2),3,h,color);
          }
        }else if(status==='free'){
          rect(light-9,194,19,3,dark);rect(light-8,194,17,2,color);rect(light-7,194,3,1,snow);
        }else{
          center(status==='dirty'?'!':'X',light,191,color);
          for(const d of [-1,1])rect(light+d*7-1,194,3,2,color);
        }
        if(queue)center(String(queue),r-9,191,snow);
        if(state.waitView){
          const tint=queue?gold:status==='free'?mint:status==='busy'?ice:'#ff9486';
          rect(l+1,189,w-2,2,tint);
          if(queue){rect(l+1,191,w-2,8,gold);center('+'+queue,x,191,ink)}
        }
        hits.push({type:'station',id,label:s.name||id,state:s.hold&&s.physical==='ok'?'Gesperrt':stationLabel[status],l,r,top:118,bottom:201,x,y:195});
        if(s.hold&&s.physical==='ok'){
          // Die Störung ist behoben, die betriebliche Freigabe steht aus.
          box(x-6,151,13,16,steel,ink,2);rect(x-3,154,7,9,navy);
          box(x-10,158,21,17,gold,ink,2);rect(x-2,162,5,4,ink);rect(x-1,165,3,5,ink);
        }else if(status==='broken')defects(x,183,Math.min(w-6,42));
        else if(status==='dirty'){
          feet(x,180,'#6f4136');feet(x-4,184,'#654a3f');cone(x+11,180);
          for(let j=0;j<3;j++){rect(x-12+7*j,175-j%2*4,5,3,'#8e4835');rect(x-13+7*j,174-j%2*4,5,2,cream)}
        }
        if(isFocused('station',id))highlights.push(()=>brackets(l,116,w,85,gold));
      }
    }
    function brackets(x,y,w,h,tint){
      for(const sx of [-1,1])for(const sy of [-1,1]){
        const left=sx<0?x:x+w,top=sy<0?y:y+h;
        for(const [width,col] of [[4,ink],[2,tint]]){
          line(left,top,left-7*sx,top,width,col);line(left,top,left,top-6*sy,width,col);
        }
      }
    }
    function drawActors(){
      const entering=new Set(visitors.filter(v=>v.incoming).map(v=>v.mid));
      const rows=[];
      for(const [mid,actor] of actors){
        if(!entering.has(mid))rows.push([actor,position(actor)]);
      }
      rows.sort((a,b)=>a[1].y-b[1].y);
      for(const [actor,p] of rows)actorShape(actor,p);
      for(const [key,n] of overflow){
        const [x,y,w]=zones[key],side=x+w-18;
        highlights.push(()=>{
          soft(side-16,y+27,32,14,ink);
          center('+'+n,side,y+30,cream);
        });
      }
    }
    function hitObject(p){
      if(!p||!inspect)return null;
      let choice=null,distance=Infinity;
      for(let n=hits.length-1;n>=0;n--){
        const h=hits[n];
        if(p.x<h.l||p.x>h.r||p.y<h.top||p.y>h.bottom)continue;
        if(h.type==='station')return choice||h;
        const d=Math.hypot(p.x-h.x,(p.y-h.y)*.45);
        if(d<distance){choice=h;distance=d}
      }
      return choice;
    }
    function hotspot(type,id){
      return hits.find(h=>h.type===type&&h.id===id);
    }
    // Bleibt auch bei Zoom und CSS-Skalierung definiert. Keine Gastnamen
    // oder Spielstände werden im DOM gespiegelt.
    function locate(type,id){
      const h=hotspot(type,id),box=canvas.getBoundingClientRect();
      if(!h||!box.width||!box.height)return null;
      const sx=round(W/scale),sy=round(H/scale),left=round(cx-sx/2),top=round(cy-sy/2);
      const u=(h.x-left+.5)/sx,v=(h.y-top+.5)/sy;
      return u>=0&&u<=1&&v>=0&&v<=1?{x:box.left+u*box.width,y:box.top+v*box.height}:null;
    }
    function details(){
      // Fassadenbeleuchtung und Lüfter sind Dekoration. Der Tag-Nacht-
      // Wechsel folgt der übergebenen Studiozeit einschließlich Zeitraffer.
      const period=timeOfDay();
      const outside=period!=='day';
      for(const x of [152,196]){
        const phase=t*3.4+x;
        for(let i=0;i<4;i++){
          const a=phase+i*Math.PI/2;
          line(x+cos(a)*2,61+sin(a)*2,x+cos(a-.2)*4,61+sin(a-.2)*4,2,blue);
        }
      }
      // Eine schmale Reflexion wandert über die Photovoltaik.
      if(!outside){
        const x=round((t*16)%170);
        if(x<99)for(let k=1;k<17;k++)rect(447+x-k*.4,46+k,5,1,'#ffffeb54');
      }
      if(outside){
        const level=period==='night'?'#ffca6966':'#ffb94944';
        for(const x of [107,210,270,393,443,554,180,280,395,500]){
          const y=x===180||x===280||x===395||x===500?210:87;
          for(let j=0;j<21;j++)rect(x-9-j*.42,y+j,18+j*.84,1,'#ffee950d');
        }
        rect(237,22,165,1,level);
        const point=round((t*32)%162);
        rect(236+point,24,7,1,gold);rect(391-point,67,7,1,gold);
        for(let i=0;i<8;i++){
          const x=i%2?614+sin(t*.7+i)*16:22+cos(t*.42+i)*22;
          const y=197+Math.sin(i*12)*46+cos(t*.84+i)*7;
          if(sin(t*2+i)>.1){ellipse(x,y,3,3,'#ffec6433');rect(x,y,2,1,'#ffff94')}
        }
      }
      // Wellen auf dem See.
      for(let j=0;j<4;j++){
        const xx=(t*4+j*16)%65;
        rect(xx,188+j*3,3+j*2,1,outside?'#a29edf99':'#e0ffff99');
      }
    }
    function bird(x,y,a){
      const offset=round(3*sin(a));
      for(let s of [-1,1]){
        line(x,y,x+s*4,y-2+offset,1,blue);rect(x+s*4-1,y-2+offset,3,1,blue);
      }
    }
    function atmosphere(){
      c.drawImage(background.canvas,0,0);
      for(let i=0;i<6;i++)cloud((i*148+t*(i%2?3:2)+88)%870-114,[82,45,19,29,66,100][i],i%3===0?1.27:.82);
      if(timeOfDay()!=='night'){
        for(let i=0;i<3;i++)bird(655-((t*15+102+i*14)%680),23+sin(t*1.4-i)*4+(i%2)*8,t*4+i);
      }else{
        for(let i=0;i<7;i++)rect(i*112+12,39+cos(i*2)*28,1+round((1+sin(t*2+i))*.6),2,cream);
      }
      c.drawImage(landscape.canvas,0,0);skylineMotion();details();clock();
    }

    function access(){
      const near=visitors.find(v=>!v.exit&&v.age>=.83&&v.age<2.1);
      const flash=state.emergency||state.offline;
      const tint=flash?'#ff5257':near?(near.allowed?mint:near.pending?gold:'#ff5d43'):aqua;
      // Eine entriegelte Tür kann geschlossen bleiben. Das Glas verschiebt
      // sich bei Eintritt oder bei einem gemeldeten offenen Türflügel.
      const fraction=state.doorOpen?1:visitors.reduce((n,v)=>{
        if(v.exit||!v.allowed)return n;
        return Math.max(n,clamp(Math.min((v.age-1.42)*5,(2.57-v.age)*5),0,1));
      },0);
      const dx=round(16*fraction);
      c.save();c.beginPath();c.rect(95,228,34,75);c.clip();
      for(let j=0;j<2;j++){
        const x=95+j*17+(j===0?-dx:dx);
        box(x,228,17,75,steel);rect(x+2,231,13,68,'#4189a4');rect(x+3,232,11,45,'#70bfd3');
        line(x+13,236,x+3,253,3,'#b4eaf3');line(x+13,244,x+3,261,1,'#c7f7ff');
        rect(x+2,264,13,4,cream);rect(x+(j===0?13:2),269,2,11,navy);
        rect(x+3,294,11,3,'#30607c');
      }
      c.restore();
      rect(95,225,34,2,ink);rect(100,225,24,2,flash?tint:fraction?mint:ice);
      ellipse(82,303,9,2,'#1728414a');
      box(75,298,15,5,blue);box(78,269,9,30,steel);rect(79,269,2,28,ice);rect(84,275,2,22,blue);
      soft(71,249,22,30,ink);rect(73,251,18,4,blue);rect(74,252,16,2,tint);
      rect(75,256,14,14,snow);
      for(let i=0;i<3;i++)box(76+i%2*7,257+(i===2?7:0),5,5,cream);
      for(let i=0;i<3;i++)rect(78+i%2*7,259+(i===2?7:0),1,1,ink);
      rect(83,264,3,3,ink);rect(86,267,2,2,ink);rect(79,272,7,3,tint);
      if(near||state.offline)rect(72,257+((t*16)%12),20,1,tint);
      if(state.magnet&&fraction===0){
        const released=!state.locked;
        const x=released?112:109;
        soft(104,238,16,19,navy);
        rect(x,241,7,2,cream);rect(x,243,2,4,cream);rect(x+5,243,2,released?2:4,cream);
        rect(107,247,11,7,released?mint:cream);rect(111,249,3,3,navy);
      }
      if((state.alarm||flash)&&sin(t*5)>-.3){rect(74,220,75,4,'#ff4328');rect(133,273,12,2,orange)}
      if(state.emergency){
        tile('NOTFALL',181,251,'#ff4838');
        rect(88,190,494,4,sin(t*4)>0?'#ff4639':gold);
      }else if(state.offline)tile('OFFLINE',50,229,'#ff4838');
      else if(state.alarm)tile('ALARM',182,250,'#ff4838');
      if(!near&&!state.offline&&!state.emergency){
        const y=235+round(1.7*sin(t*4));
        for(let j=0;j<=5;j++){
          rect(74+j,y+j,17-j*2,4,ink);rect(76+j,y+j+1,13-j*2,2,peach);
        }
      }
      const leave=visitors.some(v=>v.exit&&v.age>.21&&v.age<1.17);
      if(leave)rect(538,228,30,63,navy);
    }
    function dog(x,y){
      c.save();c.translate(round(x),round(y));c.scale(-1,1);
      const a=sin(t*11);
      line(-7,-8,-11,-12+a*2,4,ink);line(-7,-8,-11,-12+a*2,2,cream);
      for(let s of [-1,1]){
        line(s*5,-5,s*5+s*2*a,-2,4,ink);line(s*5,-5,s*5+s*2*a,-2,2,cream);
      }
      soft(-9,-12,18,10,ink);soft(-8,-11,16,8,'#df7b30');rect(-6,-6,9,2,cream);
      soft(2,-17,12,12,ink);soft(3,-16,10,10,'#ed9236');
      rect(3,-19,4,4,ink);rect(10,-19,3,4,ink);rect(11,-12,1,2,ink);
      rect(10,-9,6,3,cream);rect(14,-10,3,2,ink);rect(5,-6,5,2,'#fb5045');c.restore();
    }
    function street(){
      // Hund und Passantin bleiben auf dem öffentlichen Weg.
      let x=485-(t*32)%765;
      if(x<-45)x+=765;
      if(x>-20&&x<708){
        ellipse(x,333,12,2,'#19244044');ellipse(x-31,333,12,2,'#19244044');
        person(x,333,5,'walk',t*6,-1);line(x-9,315,x-30,325,1,navy);dog(x-32,333);
      }
      // Schlafende Katze auf dem Dach.
      const k=sin(t*1.7)>0?1:0;
      soft(422,60+k,15,8,ink);soft(423,61+k,13,6,'#ef8c30');
      line(432,64,441,61+sin(t*3)*2,3,'#c85b31');rect(427,62,2,3,'#ac4e31');
      rect(419,57,9,10,'#bd5e32');rect(421,57,5,2,ink);rect(420,60,7,5,peach);
      rect(420,62,2,1,ink);rect(424,62,2,1,ink);rect(422,64,2,1,cream);
      if(sin(t*1.1)>.55)sign('Z',422,44-round(k*2),timeOfDay()==='night'?cream:ink);
      const carX=(t*85+212)%1260-110;
      if(carX<730){
        c.save();c.translate(round(carX),373);
        if(timeOfDay()!=='day'){
          for(let j=0;j<22;j++)rect(39+j*2,-16-j*.29,2,4+j*.83,'#ffeda744');
          rect(45,0,30,1,'#ffdfa688');rect(-56,-2,18,2,'#ff633f70');
        }
        ellipse(0,0,49,4,'#222f4d75');soft(-42,-21,87,20,ink,3);soft(-40,-20,83,16,'#e34532',3);
        soft(-28,-34,49,17,ink,3);rect(-26,-32,45,11,'#eb5935');
        box(-23,-31,20,12,'#72bcd7');box(-1,-31,18,12,'#72bcd7');
        line(-12,-30,-16,-21,2,'#d0f0f3');line(6,-30,2,-21,3,'#d0f0f3');
        for(let j=0;j<12;j++){rect(18,-31+j,3+j,1,ink);rect(19,-30+j,1+j,1,'#447997')}
        rect(-40,-18,80,2,orange);rect(-41,-15,6,5,'#ffbb34');rect(36,-16,7,4,cream);
        rect(-8,-15,5,2,navy);rect(12,-15,4,2,navy);rect(0,-16,1,11,'#b63c38');
        for(let x of [-25,27]){plate(x,-4,9,blue);ellipse(x,-4,4,4,ice);rect(x-1,-5,3,3,steel)}
        c.restore();
      }
      if(timeOfDay()==='night')rect(0,312,W,76,'#191a5c60');
    }
    function caption(x,y,txt,bg=ink,fg=cream){
      const chars=String(txt).toUpperCase().replace(/Ü/g,'UE').replace(/Ö/g,'OE').replace(/Ä/g,'AE')
        .normalize('NFD').replace(/[\u0300-\u036f]/g,'').slice(0,25).trim();
      const w=chars.length*6+13, minX=Math.floor(cx-W/(2*scale))+1, minY=Math.floor(cy-H/(2*scale))+1;
      const l=clamp(round(x-w/2),minX,minX+W/scale-w-3);
      if(y<minY)y+=36;
      soft(l,y,w,17,bg,2);sign(chars,l+7,round(y)+5,fg);
    }
    function arrow(x,y,col){
      soft(x-5,y-6,11,7,ink,1);rect(x-4,y-5,9,4,col);
      for(let j=0;j<5;j++){rect(x-4+j,y+j,9-2*j,2,ink);if(j<4)rect(x-3+j,y+j,7-j*2,1,col)}
    }
    function visit(v){
      const a=v.age;
      if(a<0&&!v.leaving)return;
      if(v.echo){if(a>=.83&&a<2.1)caption(84,224,'Kein Einlass',ink,'#ff8368');return}
      let x=0,y=309,dir=1,pose='walk',color=gold,msg=v.name;
      if(v.exit){
        if(a<0){
          const p=position(v.leaving);
          x=p.x;y=p.y;pose=p.pose;dir=p.dir;
          if(p.lift)liftCabin(p);
        }else{x=510+a*85;y=292+clamp((a-.42)*28,0,19)}
        color=mint;
      }else if(a<.88){
        x=-10+a*80;
      }else if(a<1.68){
        x=60;pose='scan';if(a>=1.13)color=v.allowed?mint:v.pending?gold:'#ff604b';
      }else if(!v.allowed){
        x=60-(a-1.68)*62;dir=-1;color=v.pending?gold:'#ff604b';
      }else{
        x=60+(a-1.68)*105;y=309-clamp((x-92)*.26,0,15);color=mint;
        if(x>335){
          x=335;pose='wave';c.globalAlpha=clamp((5-a)*2,0,1);
        }
      }
      if(v.exit)c.globalAlpha=clamp((1.78-a)*3,0,1);
      ellipse(x,y,14,3,'#11193744');person(x,y,v.id,pose,t*10,dir,v.look);
      if(v.incoming)hits.push({type:'guest',id:v.mid,label:v.name,state:'Ankunft',x,y:y-23,l:x-11,r:x+11,top:y-46,bottom:y});
      const top=y-56+round(sin(t*4));
      arrow(round(x),top,color);
      if(a>1.12&&!v.exit&&a<2.42)msg=v.allowed?'Zutritt':v.pending?'Prüffall':'Abgewiesen';
      if(msg&&x>2&&x<W-3)caption(x,top-25,msg,ink,color);
      c.globalAlpha=1;
    }
    function locations(){
      const list=Array.isArray(state.people)?state.people:[];
      for(const [key,[x,y,w]] of Object.entries(zones)){
        const n=list.filter(p=>p&&p.zone===key).length;
        if(!n)continue;
        // Der Empfang umfasst auch den Aufzug. Die Uhr darüber bleibt frei.
        const l=key==='desk'?287:Math.floor(x+w-19);
        const radius=n>99?14:11;
        ellipse(l,y+14,radius,11,ink);ellipse(l,y+14,radius-2,9,mint);
        center(String(n),l,y+11,ink);
      }
    }
    // Nur die Spielwelt kennt diese Figuren. Sie benutzen keinen Leser und
    // zählen nie zu den mintfarbenen Marken der eingecheckten Mitglieder.
    function arrangeAlerts(){
      alerts=[];
      for(const id of following.keys())if(!(state.extras||[]).some(e=>e.id===id))following.delete(id);
      for(const key of ['weights','cardio','course','desk','lockers']){
        const [l,top,width]=zones[key],floor=top<150?184:294;
        const extras=(state.extras||[]).filter(p=>p.zone===key);
        const incidents=(state.incidents||[]).filter(p=>p.zone===key&&!extras.some(q=>q.id===p.id));
        if(incidents.length)alerts.push({x:l+24,y:top+21,issue:incidents[0],count:incidents.length});
        const reserved=[];
        for(const actor of actors.values()){
          if(actor.g.zone===key)reserved.push(actor.goal.x);
        }
        extras.slice(0,3).forEach((issue,i)=>{
          // Bei belegten Stationen steht die zusätzliche Person daneben.
          // Auch die Hinweisblasen bleiben abseits anderer Personen.
          const center=l+width*.5;
          let bestX=round(center),best=Infinity;
          for(let x=l+13;x<=l+width-13;x++){
            const nearest=reserved.reduce((d,q)=>Math.min(d,Math.abs(q-x)),99);
            const score=Math.max(0,32-nearest)*5+Math.abs(x-center)*.16;
            if(score<best){best=score;bestX=x}
          }
          reserved.push(bestX);
          alerts.push({issue,x:bestX,y:floor-65,floor,count:i===2?extras.length-i:1});
        });
      }
    }
    // Die zweite Person nutzt dieselbe offene Tür, ohne selbst einen
    // Einlass anzufordern. Der Weg zum gemeldeten Raum führt über den Lift.
    const following=new Map();
    function alertPosition(a){
      const trip=following.get(a.issue.id);
      if(!a.floor||!trip)return a;
      const age=t-trip.at;
      if(age>=2.92){
        const p=position(trip);
        if(!p.walking){following.delete(a.issue.id);return a}
        return {...a,x:round(p.x),floor:round(p.y),y:round(p.y)-65,walking:true,dir:p.dir,lift:p.lift};
      }
      const x=age<1.68?round(-40+40*age):round(27+(age-1.68)*105);
      const floor=309-clamp(round((x-92)*.26),0,15);
      return {...a,x,floor,y:floor-65,walking:true};
    }
    function findAlert(p){
      return p&&alerts.map(alertPosition).find(a=>Math.abs(p.x-a.x)<(a.floor&&p.y>a.y+16?12:17)&&p.y>a.y-15&&p.y<(a.floor||a.y+19));
    }
    function drawAlerts(){
      const visible=alerts.map(alertPosition);
      for(const {x,floor,issue,walking,lift,dir} of visible){
        if(!floor)continue;
        const id=10+Math.abs(issue.member_id)%6,phase=t*2.7+id;
        const pose={weights:'squat',course:'dance',lockers:'locker',cardio:'dance',desk:'idle'}[issue.zone];
        if(lift)liftCabin({x,y:floor,lift});
        ellipse(x,floor,17,3,'#1519316b');
        ellipse(x,floor,14,2,issue.detected?'#ff785f':gold);
        person(x,floor,id,lift?'idle':walking?'walk':pose,walking?t*10:phase,dir||1);
      }
      for(const a of visible){
        const {x,issue,count}=a,y=a.y+round(sin(t*3+issue.id)*1.5);
        const mark=issue.detected?'!':'?',tint=issue.detected?'#ff7960':gold;
        const r=count>1?18:12;
        soft(x-r,y-12,2*r+1,26,ink,4);soft(x-r+2,y-10,2*r-3,21,tint,3);
        rect(x-r+5,y-10,2*r-9,2,cream);
        for(let i=0;i<6;i++)rect(x-6+i,y+13+i,13-i*2,1,ink);
        for(let i=0;i<6;i++)rect(x-5+i,y+10+i,11-i*2,1,tint);
        if(count>1)center(mark+count,x,y-6,ink,2);
        else center(mark,x,y-6,ink,2);
        // Lichtreflexe, deren Takt der Animationspause folgt.
        const offset=round(2*sin(t*4+issue.id));
        for(const d of [-1,1]){
          const xx=x+d*(r+5+offset);
          line(xx,y-5,xx+2*d,y-7,3,ink);line(xx,y-5,xx+2*d,y-7,1,gold);
          rect(xx-1,y+1,3,3,ink);rect(xx,y+2,1,1,cream);
        }
      }
    }
    function outline(key,color){
      const [x,y,w,h]=zones[key],d=Math.min(12,Math.floor(w/3)),f=2;
      for(let dx of [0,1])for(let dy of [0,1]){
        const xx=x+w*dx,yy=y+h*dy;
        rect(xx+dx*(f-d)-2,yy-2,d+4,f+4,ink);rect(xx-2,yy+dy*(f-d)-2,f+4,d+4,ink);
        rect(xx+dx*(f-d),yy,d,f,color);rect(xx,yy+dy*(f-d),f,d,color);
      }
    }
    function draw(){
      c=scene;hits=[];highlights=[];
      atmosphere();staff();access();street();
      if(own(zones,state.selected))outline(state.selected,gold);
      roomDetails();locations();stationLights();drawActors();
      for(const v of visitors)visit(v);
      if(followGuest!=null&&scale>1&&!drag){
        const person=hotspot('guest',followGuest);
        if(person)moveFocus(person.x,person.y);
      }
      for(const show of highlights)show();
      drawAlerts();
      if(pointer&&!moved){
        const alert=findAlert(pointer),object=hitObject(pointer);
        if(alert){
          const action=state.unstaffed?'MELDEN':'RUNDGANG';
          caption(pointer.x,pointer.y-25,alert.issue.detected?'VORFALL '+alert.issue.id:action);
        }else if(object){
          const {l,r,top,bottom,label,state:status}=object;
          brackets(l-1,top-1,r-l+2,bottom-top+2,mint);
          const title=object.type==='guest'?label.split(' ')[0]:label;
          caption((l+r)/2,top-23,title+' - '+(status||''),ink,mint);
        }else if(hover){
          const [x,y,w,h,label]=zones[hover];
          rect(x,y,w,h,'#fff78b23');outline(hover,mint);
          const hint=state.unstaffed&&hover==='desk'?'FERNDIENST':label;
          caption(pointer.x,pointer.y-25,hint);
        }
      }
      const sx=round(W/scale),sy=round(H/scale);
      output.imageSmoothingEnabled=false;
      output.drawImage(scene.canvas,round(cx-sx/2),round(cy-sy/2),sx,sy,0,0,canvas.width,canvas.height);
    }
    let frame;
    function tick(now){
      frame=requestAnimationFrame(tick);
      if(last&&now-last<32)return;
      const dt=last?Math.min(.11,(now-last)/1000):0;
      last=now;
      const speed=clamp(Number(state.speed)||0,0,10);
      if(!speed||document.hidden||canvas.clientWidth===0)return;
      t+=dt*speed;effects=effects.filter(e=>t-e.at<1.6);
      visitors.forEach(v=>v.age+=dt*speed);
      visitors=visitors.filter(v=>v.age<(v.exit?1.8:v.incoming?arrivalTime:v.allowed?5:3.1));
      draw();
    }
    function update(settings={}){
      const before=timeOfDay(),hour=state.hour,site=state.site,unstaffed=state.unstaffed;
      const identityChanged=state.signKey!==settings.signKey&&'signKey' in settings;
      Object.assign(state,settings);
      const changedSite=state.site!==site;
      if(changedSite||state.highlight?.type!=='guest'||state.highlight.id!==followGuest)followGuest=null;
      if(changedSite){
        visitors=[];currentHotspot=null;scale=1;cx=W/2;cy=H/2;hover='';pointer=null;drag=null;
        if(!('brand' in settings))state.brand=null;
        if(!('signKey' in settings))state.signKey='';
        if(!('signRaster' in settings))state.signRaster=null;
        if(!('people' in settings))state.people=[];
        if(!('training' in settings))state.training=null;
        if(!('incidents' in settings))state.incidents=[];
        if(!('extras' in settings))state.extras=[];
        if(!('highlight' in settings))state.highlight=null;
        canvas.style.touchAction='manipulation';
      }
      const movedEquipment=rearrange(state.training);
      if(changedSite||'people' in settings||'training' in settings||'highlight' in settings||!state.speed)syncActors(changedSite);
      if(changedSite||'extras' in settings||'incidents' in settings||'training' in settings)arrangeAlerts();
      if(identityChanged||changedSite||movedEquipment||before!==timeOfDay()||state.hour!==hour||unstaffed!==state.unstaffed)renderLayers();
      draw();
    }
    function renderLayers(){sky();scenery();c=scene}
    function play(event={}){
      if(!state.speed||fastForward)return;
      const name=String(event.name||'Gast').slice(0,28);
      const mid=event.member_id,exit=event.exit===true,allowed=event.allowed===true;
      const actor=exit?departing.get(mid):actors.get(mid);
      // Ein im Zeitraffer bereits beendeter Besuch taucht nicht als zweite
      // Person in der Welt auf. Abgelehnte Scans erreichen nur den Gehweg.
      if(state.training&&(allowed||exit)&&!actor)return;
      const incoming=!exit&&allowed&&!!actor;
      if(incoming&&visitors.some(v=>v.incoming&&v.mid===mid))return;
      const id=Number.isInteger(mid)&&mid>=0 ? mid :
               Array.from(name).reduce((sum,ch)=>sum+ch.charCodeAt(0),0)%cast.length;
      let age=0;
      const look=actor?.look||appearance(id);
      let leaving=null;
      if(exit&&actor){
        const goal={x:510,y:292},stops=route(position(actor),goal,t,actor.g);
        age=t-stops[stops.length-1].at;
        leaving={goal,stops};
      }else if(!exit){
        const prev=visitors.slice().reverse().find(v=>!v.exit);
        age=prev?Math.max(-2.2,Math.min(0,prev.age-.72)):0;
        if(incoming)actor.stops=route(origin,actor.goal,t+arrivalTime-age,actor.g);
      }
      const tail=allowed&&event.follow&&alerts.find(a=>a.issue.id===event.follow&&a.floor&&a.count===1);
      if(tail){
        const goal={x:tail.x,y:tail.floor};
        following.set(tail.issue.id,{at:t-age,goal,stops:route(origin,goal,t-age+2.92)});
      }
      const echo=!exit&&!allowed&&actor;
      visitors.push({name,id,mid,look,incoming,allowed,pending:event.pending===true,exit,leaving,echo,age});
      if(visitors.length>10)visitors.shift();
      draw();
    }
    function moveFocus(x,y){
      const hw=round(W/scale)/2,hh=round(H/scale)/2;
      cx=clamp(x,hw,W-hw);cy=clamp(y,hh,H-hh);
    }
    function focus(key,id){
      followGuest=key==='guest'?id:null;
      if(id!=null){
        const h=hotspot(key,id);
        if(h){moveFocus(h.x,(h.top+h.bottom)/2);draw()}
        return;
      }
      if(!own(zones,key))return;
      state.selected=key;
      const [x,y,w,h]=zones[key];moveFocus(x+w/2,y+h/2);draw();
    }
    function zoom(delta,event){
      const start=scale===1,anchor=event&&point(event);
      scale=delta?clamp(scale+.25*Math.sign(delta),1,3):1;
      canvas.style.touchAction=scale>1?'none':'manipulation';
      if(anchor){
        followGuest=null;
        const p=point(event);
        moveFocus(cx+anchor.x-p.x,cy+anchor.y-p.y);
        pointer=point(event);hover=hit(pointer);
      }else if(delta>0&&state.highlight){
        focus(state.highlight.type,state.highlight.id);
      }else if((start||delta>0)&&own(zones,state.selected))focus(state.selected);
      moveFocus(cx,cy);draw();
      return scale;
    }
    function point(e){
      const r=canvas.getBoundingClientRect();
      const sx=round(W/scale),sy=round(H/scale);
      return {x:round(cx-sx/2)+(e.clientX-r.left)*sx/r.width,y:round(cy-sy/2)+(e.clientY-r.top)*sy/r.height};
    }
    const cleanup=[];
    function listen(name,callback,options){
      canvas.addEventListener(name,callback,options);
      cleanup.push(()=>canvas.removeEventListener(name,callback,options));
    }
    listen('wheel',ev=>{
      if(!ev.deltaY||ev.ctrlKey||ev.metaKey)return;
      if(scale===1&&ev.deltaY>0)return;
      ev.preventDefault();
      zoom(ev.deltaY<0?1:-1,ev);
    },{passive:false});
    function hit({x,y}){
      if(x>=71&&x<151&&y>=201&&y<228)return 'entry';
      return Object.keys(zones).find(k=>{
        const [l,h,w,d]=zones[k];return x>=l&&x<l+w&&y>=h&&y<h+d;
      })||'';
    }
    listen('pointermove',ev=>{
      if(drag&&scale>1){
        const dx=ev.clientX-drag.x,dy=ev.clientY-drag.y;
        if(moved||Math.abs(dx)+Math.abs(dy)>4){
          moved=true;followGuest=null;hover='';canvas.style.cursor='grabbing';
          moveFocus(drag.cx-dx*W/canvas.clientWidth/scale,drag.cy-dy*H/canvas.clientHeight/scale);
          draw();return;
        }
      }
      moved=false;pointer=point(ev);hover=hit(pointer);
      canvas.style.cursor=hover?'pointer':scale>1?'grab':'default';draw();
    });
    listen('pointerleave',()=>{hover='';pointer=null;draw()});
    listen('pointerdown',ev=>{
      moved=false;
      if(scale>1){drag={x:ev.clientX,y:ev.clientY,cx,cy};canvas.setPointerCapture(ev.pointerId)}
    });
    listen('pointerup',()=>{drag=null});
    listen('pointercancel',()=>{drag=null;moved=false});
    listen('click',ev=>{
      if(moved){moved=false;return}
      const target=point(ev),alert=findAlert(target),key=alert?alert.issue.zone:hit(target);
      pointer=null;hover='';
      if(!alert){
        const object=hitObject(target);
        if(object){currentHotspot=object;draw();inspect(object.type,object.id);return}
      }
      if(key){state.selected=key;hover='';draw();onSelect(key,alert?.issue.id)}
    });
    let currentHotspot=null;
    function inspectNext(type,reverse){
      const list=type==='guest'?(state.training?.guests||state.people||[]).map(g=>({type,id:g.member_id})):hits.filter(h=>h.type===type);
      if(type==='guest')list.sort((a,b)=>a.id-b.id);
      if(!list.length||!inspect)return;
      const i=list.findIndex(h=>h.id===currentHotspot?.id);
      currentHotspot=list[(i<0?(reverse?list.length-1:0):i+(reverse?-1:1)+list.length)%list.length];
      pointer=null;hover='';
      focus(type,currentHotspot.id);
      inspect(type,currentHotspot.id);
    }
    listen('keydown',ev=>{
      if(ev.ctrlKey||ev.altKey||ev.metaKey)return;
      const list=Object.keys(zones),i=list.indexOf(state.selected);
      if(['ArrowRight','ArrowDown'].includes(ev.key))focus(list[(i+1)%list.length]);
      else if(['ArrowLeft','ArrowUp'].includes(ev.key))focus(list[(Math.max(0,i)-1+list.length)%list.length]);
      else if(ev.key==='Enter'&&i>=0)onSelect(state.selected);
      else if(ev.key==='g'||ev.key==='G')inspectNext('guest',ev.shiftKey);
      else if(ev.key==='t'||ev.key==='T')inspectNext('station',ev.shiftKey);
      else if((ev.key==='i'||ev.key==='I')&&alerts.length){
        const {issue}=alerts.find(a=>a.issue.zone===state.selected)||alerts[0];
        onSelect(issue.zone,issue.id);
      }
      else if(['+','-','0'].includes(ev.key))zoom(ev.key==='0'?0:ev.key==='+'?1:-1);
      else return;
      ev.preventDefault();
    });
    canvas.width=W;canvas.height=H;
    renderLayers();draw();frame=requestAnimationFrame(tick);
    return {update,play,zoom,focus,locate,destroy(){cancelAnimationFrame(frame);cleanup.forEach(remove=>remove())}};
  };
})();
