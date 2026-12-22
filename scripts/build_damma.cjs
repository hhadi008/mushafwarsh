/* Index existing damma contours without rewriting any source outline.
   Run after build_surahs.py. No dependencies beyond Node.js. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..');
function contourInfo(d) {
  const tokens=d.match(/[A-Za-z]|-?\d*\.?\d+/g)||[];
  let axis=0,origin=[],shape=[],xs=[],ys=[];
  for(const token of tokens) {
    if(/^[A-Za-z]$/.test(token)) {
      if(!'MQLZ'.includes(token))return null;
      axis=0;shape.push(token);continue;
    }
    const n=Number(token);if(origin.length<2)origin.push(n);
    shape.push(Math.round((n-origin[axis])*1000)/1000);
    (axis===0?xs:ys).push(n);axis=1-axis;
  }
  if(!xs.length||!ys.length)return null;
  const x=Math.min(...xs),y=Math.min(...ys);
  return {key:shape.join(','),bounds:[x,y,Math.max(...xs)-x,Math.max(...ys)-y]};
}
const templates=JSON.parse(fs.readFileSync(path.join(__dirname,'damma-templates.json'),'utf8'));
const shapes=new Set(templates.paths.map(d=>contourInfo(d).key));
function indexWord(word) {
  const groups=[...word.text.matchAll(/[\u0621-\u063a\u0641-\u064a\u0671\u06d2]/g)].map((m,i,a)=>word.text.slice(m.index,a[i+1]?.index??word.text.length));
  let count=0;
  for(const glyph of word.paths) {
    delete glyph.damma;
    if(!word.text.includes('ُ')||(glyph.letters&&!glyph.letters.some(i=>groups[i]?.includes('ُ'))))continue;
    const marks=[];
    glyph.d.split(/(?=M)/).filter(Boolean).forEach((d,part)=>{
      const info=contourInfo(d);
      if(info&&shapes.has(info.key))marks.push({part,bounds:info.bounds});
    });
    if(marks.length){glyph.damma=marks;count+=marks.length;}
  }
  return count;
}
/* Shared outlines: index every contour; the words say where a damma is written. */
function indexOutline(outline) {
  delete outline.damma;
  const marks=[];
  outline.d.split(/(?=M)/).filter(Boolean).forEach((d,part)=>{
    const info=contourInfo(d);
    if(info&&shapes.has(info.key))marks.push({part,bounds:info.bounds});
  });
  if(marks.length)outline.damma=marks;
  return marks.length;
}
function build() {
  let shared=0,fatiha=0;
  const outlines=path.join(root,'data/outlines.json'),font=JSON.parse(fs.readFileSync(outlines,'utf8'));
  for(const outline of font.outlines)shared+=indexOutline(outline);
  fs.writeFileSync(outlines,JSON.stringify(font),'utf8');
  const target=path.join(root,'word-glyphs.js');
  const data=vm.runInNewContext(fs.readFileSync(target,'utf8')+';WORD_GLYPHS;');
  for(const words of data.verses)for(const word of words)fatiha+=indexWord(word);
  fs.writeFileSync(target,'const WORD_GLYPHS='+JSON.stringify(data)+';\n','utf8');
  console.log(`Indexed ${shared} shared and ${fatiha} Fatiha damma contours. Original d paths are unchanged.`);
}
if(require.main===module)build();
module.exports={contourInfo,indexWord,indexOutline};
