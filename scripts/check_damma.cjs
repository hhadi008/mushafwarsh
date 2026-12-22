/* Damma contours: indexed parts only, source outlines frozen by hash. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {contourInfo,indexWord,indexOutline}=require('./build_damma.cjs');
const root=path.resolve(__dirname,'..');
const clean=x=>Array.isArray(x)?x.map(clean):x&&typeof x==='object'?Object.fromEntries(Object.entries(x).filter(([k])=>k!=='damma').map(([k,v])=>[k,clean(v)])):x;
const read=file=>fs.readFileSync(path.join(root,file),'utf8');
const hashes=JSON.parse(read('scripts/fixtures/damma-source-geometry.json'));
const templates=JSON.parse(read('scripts/damma-templates.json')).paths;
const keys=new Set(templates.map(d=>contourInfo(d).key));
const same=(data,file)=>assert.equal(crypto.createHash('sha256').update(JSON.stringify(clean(data))).digest('hex'),hashes[file],`Source text, path or anchor changed: ${file}`);
function checkMarks(glyph) {
  const parts=glyph.d.split(/(?=M)/).filter(Boolean),seen=new Set();
  for(const mark of glyph.damma||[]) {
    assert(!seen.has(mark.part));seen.add(mark.part);
    const info=contourInfo(parts[mark.part]);assert(info&&keys.has(info.key));
    assert.deepEqual(Array.from(mark.bounds),info.bounds);
  }
  return seen.size;
}
const font=JSON.parse(read('data/outlines.json'));same(font,'data/outlines.json');
for(const outline of font.outlines) {
  checkMarks(outline);
  const again=JSON.parse(JSON.stringify(outline));indexOutline(again);
  assert.equal(JSON.stringify(again),JSON.stringify(outline),'Indexing must be repeatable');
}
let baqara=0,all=0,fatiha=0;
for(const file of fs.readdirSync(path.join(root,'data/surahs'))) {
  const data=JSON.parse(read('data/surahs/'+file));
  for(const [,,words] of data.verses)for(const id of words) {
    const [text,,placed]=data.words[id];
    for(const [outline,,,,damma] of placed)if(damma) {
      assert(text.includes('ُ'));
      const n=(font.outlines[outline].damma||[]).length;all+=n;if(data.surah===2)baqara+=n;
    }
  }
}
const glyphs=vm.runInNewContext(read('word-glyphs.js')+';WORD_GLYPHS;');same(glyphs,'word-glyphs.js');
for(const words of glyphs.verses)for(const word of words) {
  for(const glyph of word.paths)fatiha+=checkMarks(glyph);
  const again=JSON.parse(JSON.stringify(word));indexWord(again);
  assert.equal(JSON.stringify(again),JSON.stringify(word),'Indexing must be repeatable');
}
// 3200: every damma that v14 enlarged in Al-Baqara.
assert.equal(baqara,3200);assert.equal(fatiha,6);assert(all>30000);
const withoutDamma={text:'بَ',paths:[{d:templates[0],letters:[0]}]};
assert.equal(indexWord(withoutDamma),0);assert(!withoutDamma.paths[0].damma);
console.log(`PASS: ${all+fatiha} dammas, frozen outlines, repeatable indexing and no enhancement on a word without damma.`);
