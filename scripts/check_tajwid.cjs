/* Corpus and regression checks. No third-party dependencies. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const read=file=>JSON.parse(fs.readFileSync(path.join(root,file),'utf8'));
const texts=read('data/cards.json'),font=read('data/outlines.json');
const surahs=vm.runInNewContext(fs.readFileSync(path.join(root,'data/surahs.js'),'utf8')+';SURAHS;');
assert.equal(surahs.length,114);
const surah=n=>read(`data/surahs/${String(n).padStart(3,'0')}.json`);
const wordsOf=(data,aya)=>data.verses[aya-1][2].map(id=>data.words[id][0]);
const kindOf=card=>texts.cards[card[0]].kind;
// The 30 iqlab that v12 had missed in Al-Baqara.
const fixtures=read('scripts/fixtures/iqlab-v12-missed.json').cases,baqara=surah(2);
assert.equal(fixtures.length,30);
for(const c of fixtures) {
  assert.equal(wordsOf(baqara,c.application_ayah)[c.word_index],c.word);
  assert(baqara.cards[c.application_ayah-1].some(card=>kindOf(card)==='nun-change'&&card[1]===0&&card[2].some(t=>t[0]===c.word_index)),`Missing correction: ${c.application_ayah}/${c.word}`);
}
const letters=word=>word.match(/[\u0621-\u063a\u0641-\u064a\u0671\u06d2\u06d3]/gu)||[];
let anchors=0,iqlab=0,total=0;
for(const [n,name,count] of surahs.slice(1)) {
  const data=surah(n);
  assert.equal(data.surah,n);assert.equal(data.verses.length,count,name);assert.equal(data.cards.length,count,name);
  // Every letter that a card points at is drawn by a glyph.
  const drawn=data.words.map(([,,placed])=>new Set(placed.flatMap(([id,,,ci])=>font.outlines[id]?ci:[])));
  let page=0;
  data.verses.forEach(([p,juz,ids],i)=>{
    assert(p>=page&&p<=604&&juz>=1&&juz<=30,`Page or juz: ${n}:${i+1}`);page=p;total++;
    for(const card of data.cards[i])for(const [wi,ci] of card[2]) {
      assert(drawn[ids[wi]]?.has(ci),`Missing anchor: ${n}:${i+1}/${wi}/${ci}`);anchors++;
      if(kindOf(card)==='nun-change') {
        const own=letters(data.words[ids[wi]][0]).slice(ci+1).filter((c,k)=>k||!'اى'.includes(c));
        let next=own[0];
        for(let w=wi+1;!next&&w<ids.length;w++)next=letters(data.words[ids[w]][0])[0];
        for(const id of !next&&data.verses[i+1]?.[2]||[]){next=letters(data.words[id][0])[0];if(next)break;}
        assert.equal(next,'ب',`Unexpected iqlab before ${next}: ${n}:${i+1}/${wi}`);iqlab++;
      }
    }
  });
}
assert.equal(total,6208);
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
console.log(`PASS: 30 repaired cases, ${iqlab} iqlab targets before ba, ${anchors} anchors in 113 surahs, all Fatiha card/word/anchor mappings.`);
