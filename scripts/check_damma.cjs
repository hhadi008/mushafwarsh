/* The source geometry was compared with v13 before freezing these hashes. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {contourInfo,indexWord}=require('./build_damma.cjs');
const root=path.resolve(__dirname,'..');
const clean=x=>Array.isArray(x)?x.map(clean):x&&typeof x==='object'?Object.fromEntries(Object.entries(x).filter(([k])=>k!=='damma').map(([k,v])=>[k,clean(v)])):x;
const hashes=JSON.parse(fs.readFileSync(path.join(__dirname,'fixtures/damma-source-geometry.json'),'utf8'));
const templates=JSON.parse(fs.readFileSync(path.join(__dirname,'damma-templates.json'),'utf8')).paths;
const keys=new Set(templates.map(d=>contourInfo(d).key));
let baqara=0,fatiha=0;
for(const [file,expected] of Object.entries(hashes)) {
  const text=fs.readFileSync(path.join(root,file),'utf8');
  const data=file.endsWith('.js')?vm.runInNewContext(text+';WORD_GLYPHS;'):JSON.parse(text);
  const hash=crypto.createHash('sha256').update(JSON.stringify(clean(data))).digest('hex');
  assert.equal(hash,expected,`Source text, path or anchor changed: ${file}`);
  for(const words of Object.values(data.verses))for(const word of words) {
    for(const glyph of word.paths) {
      const parts=glyph.d.split(/(?=M)/).filter(Boolean);
      const seen=new Set();
      for(const mark of glyph.damma||[]) {
        assert(word.text.includes('ُ'));assert(!seen.has(mark.part));seen.add(mark.part);
        const info=contourInfo(parts[mark.part]);assert(info&&keys.has(info.key));
        assert.deepEqual(Array.from(mark.bounds),info.bounds);
        if(file.endsWith('.js'))fatiha++;else baqara++;
      }
    }
    const again=JSON.parse(JSON.stringify(word));indexWord(again);
    assert.equal(JSON.stringify(again),JSON.stringify(word),'Indexing must be repeatable');
  }
}
assert.equal(baqara,3200);assert.equal(fatiha,6);
const withoutDamma={text:'بَ',paths:[{d:templates[0],letters:[0]}]};
assert.equal(indexWord(withoutDamma),0);assert(!withoutDamma.paths[0].damma);
console.log(`PASS: ${baqara+fatiha} indexed dammas, 49 original geometry hashes, repeatable indexing and no enhancement on a word without damma.`);
