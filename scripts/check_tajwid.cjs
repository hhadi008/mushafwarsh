/* Corpus and regression checks. No third-party dependencies. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const read=file=>JSON.parse(fs.readFileSync(path.join(root,file),'utf8'));
const verses=read('data/baqara.json'),annotations=read('data/baqara-annotations.json');
const fixtures=read('scripts/fixtures/iqlab-v12-missed.json').cases;
assert.equal(fixtures.length,30);
for(const c of fixtures) {
  const v=verses[c.application_ayah-1];
  assert.equal(v.words[c.word_index],c.word);
  const rules=annotations[c.application_ayah-1].rules.filter(r=>r.kind==='nun-change');
  assert(rules.some(r=>r.when==='both'&&r.color==='ghunna'&&r.targets.some(t=>t[0]===c.word_index)),`Missing correction: ${c.application_ayah}/${c.word}`);
}
const letters=word=>word.match(/[\u0621-\u063a\u0641-\u064a\u0671\u06d2]/gu)||[];
const pages=new Map();let anchors=0,iqlab=0;
for(const v of verses) {
  const row=annotations[v.aya_no-1];assert.equal(row.aya_no,v.aya_no);
  if(!pages.has(v.page))pages.set(v.page,read(`data/glyphs/baqara-${String(v.page).padStart(3,'0')}.json`));
  const glyphs=pages.get(v.page).verses[v.aya_no];
  v.words.forEach((word,i)=>assert.equal(glyphs[i].text,word));
  for(const r of row.rules)for(const [wi,ci] of r.targets) {
    assert(glyphs[wi]?.anchors[ci],`Missing anchor: ${v.aya_no}/${wi}/${ci}`);anchors++;
    if(r.kind==='nun-change') {
      const base=letters(v.words[wi]);
      const next=base[ci+1]||letters(v.words[wi+1]||'')[0];
      assert.equal(next,'ب',`Unexpected iqlab before ${next}: ${v.aya_no}/${wi}`);iqlab++;
    }
  }
}
assert.equal(iqlab,62); // The original 32 targets plus the 30 frozen regressions.
const fatiha=read('data/fatiha-annotations.json');
const outlines=vm.runInNewContext(fs.readFileSync(path.join(root,'word-glyphs.js'),'utf8')+';WORD_GLYPHS;');
for(const [n,rules] of Object.entries(fatiha.rules)) {
  assert.equal(rules.length,fatiha.targets[n].length);
  rules.forEach((rule,i)=>{
    const targets=fatiha.targets[n][i];
    assert.deepEqual([...new Set(targets.map(t=>t[0]))].sort(),[...rule.words].sort(),`Card words and letter targets disagree: Fatiha ${n}/${rule.title}`);
    targets.forEach(([wi,ci])=>assert(outlines.verses[Number(n)-1][wi].anchors[ci],`Missing Fatiha anchor: ${n}/${wi}/${ci}`));
  });
}
console.log(`PASS: 30 repaired cases, ${iqlab} iqlab targets before ba, ${anchors} Baqara anchors, all Fatiha card/word/anchor mappings.`);
