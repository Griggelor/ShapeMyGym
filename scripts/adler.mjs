// Originale Pfade für die Benutzeroberfläche. Nur der Grafikbau braucht Node und Inkscape.
// Aufruf im Projektstamm mit node scripts/adler.mjs, anschließend mobile_assets311.py.
import {mkdirSync,writeFileSync,readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
const back='#082e36', ice='#ffffff', mint='#5cf5bd', green='#007965';
const orbit='M143 155 A276 276 0 0 1 591 416 C588 182 354 58 164 190Z M50 331 C5 527 164 669 327 658 Q462 649 548 533 C358 731 40 581 78 352Z';
const bird='M370 409 C431 370 451 397 469 412 Q478 375 438 362 C413 341 378 350 339 372 L311 362 L324 378 C246 344 122 163 113 92 Q79 136 120 217 Q87 188 57 124 Q34 185 105 251 Q74 239 22 183 Q13 244 92 286 Q49 280 19 252 Q22 303 104 326 L48 315 Q64 351 139 362 L91 360 Q115 395 190 400 L146 409 Q179 437 255 440 C225 464 176 468 129 471 Q128 497 171 493 L121 506 Q131 534 178 515 L136 542 Q156 565 196 535 L165 566 Q190 587 222 549 L211 582 Q243 593 265 544 L265 578 Q297 578 296 501 Q328 494 350 471 L327 500 Q391 530 452 532 L422 509 Q478 538 514 522 L481 501 Q551 528 579 503 L540 485 Q601 502 634 464 L587 466 Q648 445 671 385 C579 457 436 437 370 409Z M392 365 L424 367 Q411 381 392 365Z';
// Eigene Buchstabenkonturen, auf einem 300 Einheiten hohen Raster.
// Eine Kontur pro Buchstabe. Die absolute Form (M/L/Q/C/Z) wird hier
// gesetzt und direkt für SVG und das Schild in der Spielwelt ausgegeben.
const glyphs={
 S:[223, 'M213 0 L95 0 Q7 0 7 87 Q7 151 74 168 L135 183 Q157 188 157 205 Q157 234 125 234 L0 234 L0 300 L127 300 Q224 300 224 207 Q224 145 158 126 L96 110 Q74 104 74 87 Q74 65 101 65 L213 65 Z'],
 h:[201, 'M0 0 L68 0 L68 94 Q90 67 132 67 Q201 67 201 152 L201 300 L133 300 L133 160 Q133 128 105 128 Q68 128 68 174 L68 300 L0 300 Z'],
 a:[209, 'M142 73 L209 73 L209 300 L143 300 L143 279 Q124 305 87 305 Q0 305 0 186 Q0 67 88 67 Q124 67 142 94 Z M68 186 Q68 245 105 245 Q143 245 143 186 Q143 127 105 127 Q68 127 68 186 Z'],
 p:[210, 'M0 73 L66 73 L66 94 Q89 67 126 67 Q210 67 210 186 Q210 305 122 305 Q87 305 68 281 L68 372 L0 372 Z M67 186 Q67 245 105 245 Q142 245 142 186 Q142 127 105 127 Q67 127 67 186 Z'],
 e:[208, 'M205 208 L67 208 Q70 248 122 248 Q157 248 194 235 L194 291 Q158 305 115 305 Q0 305 0 187 Q0 67 108 67 Q208 67 208 172 Q208 193 205 208 Z M67 162 L143 162 Q140 121 106 121 Q72 121 67 162 Z'],
 M:[279, 'M0 300 L0 0 L71 0 L140 149 L208 0 L279 0 L279 300 L210 300 L210 135 L160 245 L119 245 L69 135 L69 300 Z'],
 y:[221, 'M0 73 L74 73 L112 210 L152 73 L223 73 L142 303 Q118 372 55 372 L15 372 L15 313 L47 313 Q67 313 78 290 Z'],
 G:[236, 'M227 1 L133 1 Q0 1 0 152 Q0 301 131 301 L235 301 L235 127 L120 127 L120 188 L164 188 L164 236 L133 236 Q73 236 73 152 Q73 66 137 66 L227 66 Z'],
 m:[300, 'M0 73 L65 73 L65 94 Q86 67 123 67 Q165 67 178 98 Q205 67 242 67 Q300 67 300 148 L300 300 L232 300 L232 157 Q232 128 210 128 Q184 128 184 165 L184 300 L116 300 L116 157 Q116 128 94 128 Q68 128 68 165 L68 300 L0 300 Z']
};
const layout=()=>{
 let x=684;
 const space=[19,18,26,17,28,13,5,14,14,0];
 const letters=Array.from('ShapeMyGym',(letter,i)=>{
  const [width,d]=glyphs[letter];
  const outline=d.replace(/(\d+) (\d+)/g,(_,u,v)=>Math.round(x+Number(u)+(300-v)*0.145)+' '+(194+Number(v)));
  x+=width+space[i];
  return outline;
 });
 return [letters.slice(0,5).join(' '),letters.slice(5,7).join(' '),letters.slice(7).join(' ')];
};
const [shape,my,gym]=layout();
const path=(d,c)=>'<path fill="'+c+'" fill-rule="evenodd" d="'+d+'"/>';
const icon=(a,b)=>path(orbit,b)+path(bird,a);
const symbol=(a,b)=>'<g transform="translate(6 7) scale(.93)">'+icon(a,b)+'</g>';
const lock=(a,b)=>symbol(a,b)+path(shape,a)+path(my,b)+path(gym,a);
const svg=(v,w,h,c,tag='ShapeMyGym')=>'<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="'+v+'"><title>'+tag+'</title>'+c+'</svg>';
const save=(file,data)=>writeFileSync(file,data+'\n');
const board='0 45 3200 620';
const markView='0 0 700 700';
const square=(corner=0)=>'<rect width="700" height="700" rx="'+corner+'" fill="'+back+'"/><g transform="translate(48 22) scale(.875)">'+icon(ice,mint)+'</g>';
const small='<svg aria-hidden="true" viewBox="'+markView+'">'+square(144)+'</svg>';
const word='<svg class="smg-lockup" viewBox="'+board+'" role="img" aria-label="ShapeMyGym">'+lock('currentColor','var(--eagle-accent, #5cf5bd)')+'</svg>';
mkdirSync('Marke',{recursive:true});
save('Marke/ShapeMyGym-Petrol.svg',svg('0 0 3440 900',1720,450,'<rect width="3440" height="900" fill="'+back+'"/><g transform="translate(124 96)">'+lock(ice,mint)+'</g>'));
save('Marke/ShapeMyGym-auf-Hell.svg',svg(board,1600,310,lock(back,green)));
save('Marke/ShapeMyGym-auf-Dunkel.svg',svg(board,1600,310,lock(ice,mint)));
save('Marke/ShapeMyGym-Einfarbig.svg',svg(board,1600,310,lock('#111111','#111111')));
save('Marke/ShapeMyGym-Adler.svg',svg(markView,700,700,square(0),'ShapeMyGym · Adler'));
// Für die Wortmarke allein die vorhandenen App-Symbole bytegenau erhalten.
if (!process.argv.includes('--web-only')) {
const ios='mobile/ios/Assets.xcassets/';
save(ios+'ClubMark.imageset/ClubMark.svg',svg(markView,72,72,square(144)));
const vector=(c,d)=>'    <path android:fillColor="'+c+'" android:fillType="evenOdd" android:pathData="'+d+'"/>';
save('mobile/android/app/src/main/res/drawable/club_mark.xml',[
'<?xml version="1.0" encoding="utf-8"?>','<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="1120" android:viewportHeight="1120">',
vector(back,'M0 0 H1120 V1120 H0Z'),'  <group android:translateX="215" android:translateY="186">',vector(mint,orbit),vector(ice,bird),'  </group>','</vector>'].join('\n'));
execFileSync('inkscape',['Marke/ShapeMyGym-Adler.svg','--export-width=1024','--export-png-color-mode=RGB_8','--export-filename='+ios+'AppIcon.appiconset/AppIcon.png']);
}
const embed=(file,re,str)=>{
 const s=readFileSync(file,'utf8');
 if(!re.test(s))throw Error(file);
 writeFileSync(file,s.replace(re,()=>str));
};
embed('web/shell.js',/^const gymSymbol=.*;$/m,'const gymSymbol='+JSON.stringify(small)+';');
embed('web/shell.js',/^const gymLockup=.*;$/m,'const gymLockup='+JSON.stringify(word)+';');
embed('web/sim/index.html',/(<div class="brand" id="simBrand">).*?(?=<div>Shape<b>)/,'<div class="brand" id="simBrand">'+small);
embed('web/sim/index.html',/<template id="smgDefault">.*?<\/template>/,'<template id="smgDefault">'+word+'</template>');
embed('web/sim/twin.html',/<nav><strong>.*?<\/strong>/,'<nav><strong>'+word+'</strong>');
embed('web/sim/world.js',/^  const eaglePaths = .*;$/m,'  const eaglePaths = [new Path2D('+JSON.stringify(orbit)+'),new Path2D('+JSON.stringify(bird)+'),new Path2D('+JSON.stringify(shape)+'),new Path2D('+JSON.stringify(my)+'),new Path2D('+JSON.stringify(gym)+')];');
