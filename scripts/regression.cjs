/* No dependencies. Integration checks against app.js with a minimal DOM.
   Browser rendering and real keyboard interaction are checked separately. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
class Element {
  constructor() {
    this.children=[];this.dataset={};this.attributes={};this.value='';this.hidden=false;
    this.style={setProperty(){}};
    this.classList={add(){},remove(){},toggle(){}};
  }
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=[...nodes];}
  setAttribute(k,v){this.attributes[k]=v;}
  removeAttribute(k){delete this.attributes[k];}
  addEventListener(){}
  focus(){}
  scrollIntoView(){}
  pause(){}
  getBoundingClientRect(){return {left:0,top:0,width:600,height:400,right:600,bottom:400};}
  showModal(){this.open=true;}
  querySelectorAll(){return [];}
  querySelector(){return null;}
}
const settle=()=>new Promise(resolve=>setImmediate(resolve));
async function boot(storage=new Map(),blocked=false) {
  const elements=new Map();
  for(const match of fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/id="([^"]+)"/g))elements.set(match[1],new Element());
  const document={getElementById:id=>{assert(elements.has(id),`Missing HTML element: ${id}`);return elements.get(id);},createElement:()=>new Element(),createElementNS:()=>new Element(),createDocumentFragment:()=>new Element(),createTextNode:text=>text,querySelectorAll:()=>[],body:new Element(),documentElement:new Element()};
  const context=vm.createContext({document,console,Intl,setTimeout,clearTimeout,window:{innerWidth:400,addEventListener(){}},requestAnimationFrame(){},localStorage:{getItem:k=>{if(blocked)throw Error('storage blocked');return storage.get(k)||null;},setItem:(k,v)=>{if(blocked)throw Error('storage blocked');storage.set(k,v);}},fetch:async file=>({ok:true,json:async()=>JSON.parse(fs.readFileSync(path.join(root,file.split('?')[0]),'utf8'))})});
  for(const file of ['data/surahs.js','word-glyphs.js'])vm.runInContext(fs.readFileSync(path.join(root,file),'utf8'),context);
  const source=fs.readFileSync(path.join(root,'app.js'),'utf8').replace(/\}\)\(\);\s*$/,'globalThis.audit={state,getData,dataCache,turnPage,selectSurah,renderRules,setReading,setView,resizeFont,drawArrows,applies,letterPaint,appendGlyph,selectRule};})();');
  vm.runInContext(source,context);
  await settle();
  return {api:context.audit,e:id=>document.getElementById(id),storage};
}
(async()=>{
  const t=await boot();
  assert.equal(t.api.state.verses.length,286);
  const {verses,glyphs}=await t.api.getData(2);
  const compound=glyphs.word(verses[3],verses[3].words.indexOf('أُنزِلَ')).paths.find(p=>p.damma?.length);
  assert(compound,'Compound alif/hamza/damma must be indexed');
  const svg=new Element();t.api.appendGlyph(svg,compound,'ghunna');
  const enhanced=svg.children.filter(n=>n.attributes['data-damma']==='enhanced');
  assert.equal(enhanced.length,1);assert.equal(enhanced[0].attributes.stroke,'#28733c');
  assert.match(enhanced[0].attributes.transform,/scale\(1\.6\)/);
  const place=`translate(${compound.x} ${compound.y})`;
  assert(enhanced[0].attributes.transform.startsWith(place),'The enlarged damma stays on its letter');
  const inkSvg=new Element();t.api.appendGlyph(inkSvg,compound,'');
  assert.equal(inkSvg.children.find(n=>n.attributes['data-damma']==='enhanced').attributes.stroke,'var(--ink)');
  const parts=compound.d.split(/(?=M)/).filter(Boolean);
  assert.equal(svg.children[0].attributes.d,parts.filter((_,i)=>!compound.damma.some(m=>m.part===i)).join(''),'Alif and hamza must not be scaled');
  await t.e('clear-damma').onchange({target:{checked:false}});
  assert.equal(t.e('dialog-clear-damma').checked,false);
  const originalSvg=new Element();t.api.appendGlyph(originalSvg,compound,'ghunna');
  assert.equal(originalSvg.children.length,1);assert.equal(originalSvg.children[0].attributes.d,compound.d);
  assert.equal(originalSvg.children[0].attributes.transform,place);
  const clarityReload=await boot(t.storage);assert.equal(clarityReload.api.state.clearDamma,false);
  await t.e('dialog-clear-damma').onchange({target:{checked:true}});
  assert.equal(t.e('clear-damma').checked,true);
  assert.equal((await boot(t.storage)).api.state.clearDamma,true);
  // Select a transfer whose receiving nun is inside the verse.
  await t.api.selectSurah(2,62);
  const transfer=t.api.state.rules[62].find(r=>r.kind==='naql-between');
  assert(transfer);const [receiver,letter]=transfer.targets[0];
  t.api.state.active=62;t.api.state.segment=Math.floor(receiver/3);t.e('tajwid-dialog').open=true;
  await t.api.renderRules();await t.api.selectRule(0);
  assert.equal(t.e('rule-reference').hidden,false);assert.match(t.e('rule-reference').textContent,/١٥٧/);
  assert.equal(t.e('rule-context').hidden,false);assert(t.e('rule-context').children.length>0);
  assert.equal(t.api.letterPaint(t.api.state.verses[61],receiver)[letter],'naql');
  // A boundary transfer is hidden at waqf and shown at wasl, with both verses.
  const boundary=t.api.state.rules[106].find(r=>r.kind==='naql-boundary');assert(boundary);
  assert.equal(t.api.applies(boundary),false);
  t.api.setReading('wasl');await settle();
  t.api.state.active=106;t.api.state.segment=Math.floor(boundary.targets[0][0]/3);
  await t.api.renderRules();await t.api.selectRule(0);
  assert.equal(t.api.applies(boundary),true);assert.equal(t.e('rule-context').hidden,false);
  assert.equal(t.e('rule-context').children.length,3,'Current verse ending, separator and next verse beginning');
  t.api.setReading('waqf');await settle();assert.equal(t.api.applies(boundary),false);
  assert.equal(t.e('rule-context').hidden,true);assert.equal(t.e('rule-reference').hidden,true);
  // Lin mahmuz in an internal word stays connected even in verse-end waqf mode.
  await t.api.selectSurah(2,20);
  t.api.state.active=20;t.api.state.segment=7;
  await t.api.renderRules();await t.api.selectRule(0);
  assert.match(t.e('rule-explain-text').textContent,/أربع حركات/);
  assert.match(t.e('rule-reference').textContent,/١٤٧/);
  assert.equal(t.e('rule-context').hidden,false);
  assert.equal(t.e('rule-context').children.length,1);
  assert.equal(t.api.letterPaint(t.api.state.verses[19],23)[1],'lin');
  const linRule=t.api.state.rules[20].find(r=>r.kind.startsWith('lin-'));
  assert(t.api.applies(linRule));
  t.api.setReading('wasl');await settle();assert(t.api.applies(linRule));
  const linPath=new Element();t.api.appendGlyph(linPath,{d:'M0 0L1 1'},'lin');
  assert.equal(linPath.children[0].attributes.class,'tajwid-lin');
  t.e('tajwid-dialog').open=false;await t.api.selectSurah(2);
  for(const n of [10,18,19,282]) {
    const verse=t.api.state.verses[n-1];
    for(const rule of t.api.state.rules[n].filter(r=>r.kind==='nun-change')) {
      assert(t.api.applies(rule));
      for(const [wi,ci] of rule.targets)assert.equal(t.api.letterPaint(verse,wi)[ci],'ghunna');
    }
  }
  for(const value of ['4','٤','۴']) {
    t.e('verse-number').value=value;t.e('save-position').onclick();
    assert.deepEqual(JSON.parse(t.storage.get('mushaf-warsh-reading-v2')),{surah:2,ayah:4});
  }
  const saved=t.storage.get('mushaf-warsh-reading-v2');
  for(const value of ['','0','287','-1','1.5','abc']) {
    t.e('verse-number').value=value;t.e('save-position').onclick();
    assert.equal(t.e('verse-jump-error').hidden,false);
    assert.equal(t.storage.get('mushaf-warsh-reading-v2'),saved);
  }
  t.e('verse-number').value='٢٨٢';await t.e('verse-jump').onsubmit({preventDefault(){}});
  assert.equal(t.api.state.active,282);
  assert.equal(t.api.state.page,48);
  t.e('tajwid-dialog').open=true;await t.api.renderRules();
  assert.equal(t.e('segment-select').children.length,43);
  t.e('segment-select').onchange({target:{value:'42'}});await settle();
  assert.equal(t.api.state.segment,42);
  assert.equal(t.e('next-segment').disabled,true);
  t.e('dialog-larger').onclick();await settle();
  assert.equal(t.api.state.fontSize,42);
  assert.equal(t.api.state.segment,42);
  t.api.resizeFont(20);await settle();
  assert.equal(t.api.state.segment,63); // Keep the first visible word after zoom.
  t.api.resizeFont(-20);await settle();
  t.e('dialog-smaller').onclick();await settle();
  assert.equal(t.api.state.fontSize,40);
  assert.equal(t.api.state.segment,42);
  t.api.state.focus=null;t.e('tajwid-arrows').append('stale arrow');t.api.drawArrows();
  assert.equal(t.e('tajwid-arrows').children.length,0);
  t.e('tajwid-dialog').open=false;
  t.api.resizeFont(6);t.api.setView(false);t.api.setReading('wasl');
  t.e('tajwid-colors').onchange({target:{checked:false}});await settle();
  const reloaded=await boot(t.storage);
  assert.equal(reloaded.api.state.fontSize,46);
  assert.equal(reloaded.api.state.view,'verse');
  assert.equal(reloaded.api.state.reading,'wasl');
  assert.equal(reloaded.api.state.colored,false);
  assert.equal(reloaded.e('reading-scope').hidden,false);
  await t.api.selectSurah(1);t.e('verse-number').value='٧';t.e('save-position').onclick();
  t.api.setReading('waqf');await settle();
  const visible6=t.api.state.rules[6].filter(t.api.applies);
  assert(visible6.some(r=>r.title==='الإظهار الحلقي'&&r.targets.some(([wi,ci])=>wi===2&&ci===1)));
  assert(visible6.some(r=>r.title==='الإظهار الشفوي'&&r.targets.some(([wi,ci])=>wi===2&&ci===3)));
  assert(!visible6.some(r=>r.title==='الإظهار الشفوي'&&r.targets.some(([wi])=>wi===3)));
  for(const [n,wi,ci] of [[1,3,2],[2,0,4],[4,0,2],[4,2,3],[5,1,3],[6,0,1],[6,1,3],[7,1,5]]) {
    assert(t.api.state.rules[n].filter(t.api.applies).some(r=>r.title==='المد الطبيعي'&&r.targets.some(t=>t[0]===wi&&t[1]===ci)),`Internal madd hidden in ayah ${n}`);
  }
  t.api.setReading('wasl');await settle();
  assert(t.api.state.rules[6].filter(t.api.applies).some(r=>r.title==='الإظهار الشفوي'&&r.targets.some(([wi])=>wi===3)));
  assert(t.api.state.rules[4].filter(t.api.applies).some(r=>r.title==='المد الطبيعي'&&r.targets.some(([wi,ci])=>wi===3&&ci===4)));
  assert(t.api.state.rules[6].filter(t.api.applies).some(r=>r.title==='الإظهار الحلقي'));
  const fatiha=await boot(t.storage);
  assert.equal(fatiha.api.state.surah,1);assert.equal(fatiha.api.state.active,7);
  assert.equal(fatiha.e('page-next').textContent,'السورة التالية');
  // Every surah opens; the cache keeps the four most recent ones.
  for(let n=2;n<=114;n++) {
    await t.api.selectSurah(n);
    assert.equal(t.api.state.surah,n);assert(t.api.state.verses.length>=3);
    assert.equal(t.e('basmala').hidden,n===9);
    assert.equal(t.e('verses').attributes['aria-busy'],'false',`Surah ${n} is not displayed`);
  }
  assert.equal(t.api.dataCache.size,4);assert.equal(t.e('next-surah').disabled,true);assert.equal(t.e('page-next').disabled,true);
  t.e('previous-surah').onclick();await settle();await settle();assert.equal(t.api.state.surah,113);
  await t.api.getData(111);assert(t.api.dataCache.has(111)&&t.api.dataCache.has(114)&&!t.api.dataCache.has(110));
  // Turning the last page opens the next surah; turning back returns to the last page.
  await t.api.selectSurah(2,286);t.api.turnPage(1);await settle();await settle();
  assert.equal(t.api.state.surah,3);assert.equal(t.api.state.active,1);
  t.api.turnPage(-1);await settle();await settle();
  assert.equal(t.api.state.surah,2);assert.equal(t.api.state.page,49);
  // A bookmark in a surah added in v18.
  await t.api.selectSurah(19);t.e('verse-number').value='٩٨';t.e('save-position').onclick();
  const maryam=await boot(t.storage);assert.equal(maryam.api.state.surah,19);assert.equal(maryam.api.state.active,98);
  t.e('verse-number').value='100';t.e('save-position').onclick();assert.equal(t.e('verse-jump-error').hidden,false);
  const corrupt=await boot(new Map([['mushaf-warsh-preferences-v1','not json'],['mushaf-warsh-reading-v2','{}']]));
  assert.equal(corrupt.api.state.fontSize,40);assert.equal(corrupt.api.state.surah,2);
  const migrated=await boot(new Map([['mushaf-warsh-preferences-v1',JSON.stringify({fontSize:34})]]));
  assert.equal(migrated.api.state.fontSize,42);
  const migratedAgain=await boot(migrated.storage);assert.equal(migratedAgain.api.state.fontSize,42);
  migratedAgain.api.resizeFont(100);assert.equal(migratedAgain.api.state.fontSize,64);
  assert.equal(migratedAgain.e('larger').disabled,true);assert.equal(migratedAgain.e('dialog-larger').disabled,true);
  migratedAgain.api.resizeFont(-100);assert.equal(migratedAgain.api.state.fontSize,32);
  assert.equal(migratedAgain.e('smaller').disabled,true);assert.equal(migratedAgain.e('dialog-smaller').disabled,true);
  const blocked=await boot(new Map(),true);
  blocked.e('verse-number').value='4';blocked.e('save-position').onclick();
  assert.match(blocked.e('bookmark-status').textContent,/تعذر/);
  assert.equal(blocked.api.state.verses.length,286);
  console.log('PASS: iqlab colors, Fatiha waqf/wasl, numeral and invalid input, long verse navigation, arrow reset, preferences, Fatiha bookmark, bounded LRU cache, corrupt and blocked storage.');
})().catch(error=>{console.error(error);process.exitCode=1;});
