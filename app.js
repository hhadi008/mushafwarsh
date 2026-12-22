'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const ar = n => new Intl.NumberFormat('ar-u-nu-arab',{useGrouping:false}).format(n);
  const wordsOf = v => v.words || v.aya_text.trim().split(/\s+/).slice(0,-1);
  const tajwid = $('tajwid-dialog');
  const version = '?v=18';
  const glyphWords = new WeakMap(), dataCache = new Map();
  const names = {}, verseCount = {};
  for(const [n,name,count] of SURAHS){names[n]=name;verseCount[n]=count;}
  const lastSurah = SURAHS.length;
  const state = {surah:2,page:2,active:1,verses:[],rules:{},colored:true,clearDamma:true,reading:'waqf',fontSize:40,view:'page',segment:0,rulePage:0,focus:null};
  let readerRequest = 0, dialogRequest = 0, bookmark = null;
  let diagramRules = [], segmentWords = [], savedOpener = null, diagramGlyphs = null;
  const bookmarkKey = 'mushaf-warsh-reading-v2';
  const preferencesKey = 'mushaf-warsh-preferences-v1';
  const surahCacheLimit = 4;
  const parseVerseNumber = value => {
    const raw=String(value).trim().replace(/[٠-٩]/g,c=>'٠١٢٣٤٥٦٧٨٩'.indexOf(c)).replace(/[۰-۹]/g,c=>'۰۱۲۳۴۵۶۷۸۹'.indexOf(c));
    return /^\d+$/.test(raw)?Number(raw):NaN;
  };
  function savePreferences() {
    try {localStorage.setItem(preferencesKey,JSON.stringify({typographyVersion:2,fontSize:state.fontSize,colored:state.colored,clearDamma:state.clearDamma,reading:state.reading,view:state.view}));} catch (_) {}
  }
  function updateReadingNote() {
    $('reading-scope').hidden=state.reading!=='wasl';
    $('dialog-reading-scope').hidden=state.reading!=='wasl';
    $('color-context').textContent=state.reading==='waqf'?'لون المد العارض للسكون يُطبّق عند الوقف على رأس الآية.':'عند وصل الآيات تختفي علامة المد العارض؛ وتظهر أحكام النون والتنوين والنقل بين الآيتين.';
  }
  const priorities = {required:8,lin:7,badal:7,stop:6,naql:6,ghunna:5,taqlil:4,ibdal:4,heavy:4,qalqala:3,silent:2};
  try {
    const value=JSON.parse(localStorage.getItem(bookmarkKey));
    if(names[value?.surah] && Number.isInteger(value.ayah) && value.ayah>=1 && value.ayah<=verseCount[value.surah]) bookmark=value;
  } catch (_) {}
  try {
    const value=JSON.parse(localStorage.getItem(preferencesKey));
    if(Number.isInteger(value?.fontSize)&&value.fontSize>=26&&value.fontSize<=64) {
      state.fontSize=value.typographyVersion===2?Math.max(32,value.fontSize):Math.min(64,Math.max(40,value.fontSize+8));
    }
    if(typeof value?.colored==='boolean')state.colored=value.colored;
    if(typeof value?.clearDamma==='boolean')state.clearDamma=value.clearDamma;
    if(['waqf','wasl'].includes(value?.reading))state.reading=value.reading;
    if(['page','verse'].includes(value?.view))state.view=value.view;
  } catch (_) {}
  const fetchJSON = async path => {const r=await fetch(path);if(!r.ok)throw Error('missing '+path);return r.json();};
  // Files used by every surah: glyph outlines and texts of the cards.
  let sharedFiles = null;
  function getShared() {
    if(!sharedFiles)sharedFiles=Promise.all(['data/outlines.json','data/cards.json'].map(f=>fetchJSON(f+version))).then(([font,texts])=>{
      if(!font.upem || !font.ascent || !font.descent || !font.outlines?.length || !texts.cards?.length)throw Error('shared files');
      return {font,texts};
    }).catch(e=>{sharedFiles=null;throw e;});
    return sharedFiles;
  }
  async function loadFatiha() {
    const [verses,annotations]=await Promise.all([fetchJSON('data/warsh.json'),fetchJSON('data/fatiha-annotations.json'+version)]);
    const rules={};
    for(const [n,items] of Object.entries(annotations.rules)) rules[n]=items.map((r,i)=>({...r,targets:annotations.targets[n][i],hint:fatihaHint(r),source:r.reference?'':'https://d1.islamhouse.com/data/ar/ih_books/single_010/ar-elbasit.pdf'}));
    return {verses,rules,glyphs:{upem:WORD_GLYPHS.upem,ascent:WORD_GLYPHS.ascent,descent:WORD_GLYPHS.descent,word:(v,wi)=>WORD_GLYPHS.verses[v.aya_no-1][wi]}};
  }
  // A word of a surah file: [text, advance, [[outline, x, y, letters, damma?], …]].
  function expandWord([text,advance,placed],outlines) {
    const anchors={},paths=placed.map(([id,x,y,letters,damma])=>{
      const {d,box,damma:marks}=outlines[id];
      for(const ci of letters) {
        const a=anchors[ci],b=[box[0]+x,box[1]+y,box[2]+x,box[3]+y];
        anchors[ci]=a?[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])]:b;
      }
      return {d,x,y,letters,...(damma&&marks?{damma:marks}:{})};
    });
    return {text,advance,anchors,paths};
  }
  const whenNames = ['both','wasl','waqf'];
  function expandCard([kind,when,targets,contexts],texts) {
    const card=texts.cards[kind];
    if(!card)throw Error('card text');
    const rule={...card,when:whenNames[when],targets};
    if(contexts) {
      rule.contexts=contexts;
      if(contexts.some(c=>c.next_verse))rule.explain+=texts.boundary;
    }
    return rule;
  }
  async function loadSurah(surah) {
    const [data,{font,texts}]=await Promise.all([fetchJSON(`data/surahs/${String(surah).padStart(3,'0')}.json${version}`),getShared()]);
    if(data.surah!==surah || data.cards.length!==data.verses.length)throw Error('surah file');
    const verses=data.verses.map(([page,jozz,words],i)=>({sura_no:surah,aya_no:i+1,page,jozz,ids:words,words:words.map(w=>data.words[w][0])}));
    const rules={};
    data.cards.forEach((cards,i)=>{rules[i+1]=cards.map(card=>expandCard(card,texts));});
    const expanded=new Map();
    const word=(v,wi)=>{
      const id=v.ids[wi];
      if(!expanded.has(id))expanded.set(id,expandWord(data.words[id],font.outlines));
      return expanded.get(id);
    };
    return {verses,rules,glyphs:{upem:font.upem,ascent:font.ascent,descent:font.descent,word}};
  }
  async function getData(surah) {
    if(!dataCache.has(surah)) {
      const p=(surah===1?loadFatiha():loadSurah(surah)).then(data=>{
        const {verses,rules}=data;
        if(verses.length!==verseCount[surah] || verses.some((v,i)=>v.sura_no!==surah || v.aya_no!==i+1))throw Error('verse sequence');
        for(const v of verses) {
          if(!wordsOf(v).length || !rules[v.aya_no]?.length)throw Error('empty verse');
          for(const r of rules[v.aya_no]) for(const [wi,ci] of r.targets) if(wi>=wordsOf(v).length || ci<0)throw Error('annotation anchor');
        }
        return data;
      }).catch(e=>{if(dataCache.get(surah)===p)dataCache.delete(surah);throw e;});
      dataCache.set(surah,p);
    } else {
      const p=dataCache.get(surah);dataCache.delete(surah);dataCache.set(surah,p);
    }
    while(dataCache.size>surahCacheLimit)dataCache.delete(dataCache.keys().next().value);
    return dataCache.get(surah);
  }
  function fatihaHint(rule) {
    if(rule.hint)return rule.hint;
    if(rule.title.includes('العارض'))return 'عند الوقف: ٢ أو ٤ أو ٦ حركات';
    if(rule.title.includes('اللازم'))return '٦ حركات في الوصل والوقف';
    if(rule.title==='المد الطبيعي')return rule.when==='both'?'حركتان داخل الآية':'حركتان عند الوصل';
    if(rule.title.includes('تشديد'))return 'إعطاء الياء شدّتها';
    if(rule.title.includes('القمرية والشمسية')||rule.title.includes('الشمسية والقمرية'))return 'القمرية تُظهر، والشمسية تُدغم';
    if(rule.title.includes('القمرية'))return 'إظهار لام التعريف';
    if(rule.title.includes('الشمسية'))return 'إدغام لام التعريف';
    if(rule.title.includes('الحلقي'))return 'إظهار النون قبل العين';
    if(rule.title.includes('الشفوي'))return 'إظهار الميم الساكنة';
    if(rule.title.includes('همزة'))return 'تُنطق ابتداءً، وتسقط وصلًا';
    if(rule.title.includes('قراءة'))return 'من غير ألف بعد الميم';
    if(rule.title.includes('الوقف على'))return 'مْ دون حركة أو مد';
    return rule.when==='both'?'في الوصل والوقف':'عند الوصل';
  }
  function applies(r) {return r.when==='both' || r.when===state.reading;}
  function ruleColor(rule) {
    const colors={required:'#a51030',stop:'#ba482f',heavy:'#155daf',ghunna:'#28733c',qalqala:'#8050a4',badal:'#996024',silent:'#777b7e',naql:'#00766c',lin:'#893d76',taqlil:'#6b6400',ibdal:'#4a4e9e'};
    return colors[rule.color] || (rule.title.includes('مد')?'#ae273a':rule.title.includes('تفخيم')?'#155daf':'#286651');
  }
  function letterPaint(v,wi) {
    const result={};
    for(const r of state.rules[v.aya_no]||[]) if(r.color && applies(r)) for(const [word,ci] of r.targets) if(word===wi && (priorities[r.color]||0)>(priorities[result[ci]]||0))result[ci]=r.color;
    return result;
  }
  function coloredWord(v,word,wi,glyphs) {
    const data=glyphs.word(v,wi);
    if(!data || data.text!==word)throw Error('glyph source mismatch');
    const node=document.createElement('span');node.className='quran-word';node.dataset.word=wi;
    const source=document.createElement('span');source.className='quran-source';source.textContent=word;node.append(source);
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    const height=glyphs.ascent+glyphs.descent;
    svg.setAttribute('viewBox',`0 ${-glyphs.ascent} ${data.advance} ${height}`);
    svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');
    svg.style.width=`${data.advance/glyphs.upem}em`;svg.style.height=`${height/glyphs.upem}em`;
    node.style.verticalAlign=`${-glyphs.descent/glyphs.upem}em`;
    const paint=state.surah!==1 && state.colored?letterPaint(v,wi):{};
    for(const glyph of data.paths) {
      let type='';
      if(state.colored) {
        if(state.surah===1) {type=glyph.type;if(type==='stop'&&state.reading!=='waqf')type='';if(state.reading==='wasl'&&glyph.initial)type='silent';}
        else type=(glyph.letters||[]).map(ci=>paint[ci]).filter(Boolean).sort((a,b)=>(priorities[b]||0)-(priorities[a]||0))[0]||'';
        // Grey means « not pronounced »: a ligature with a pronounced letter keeps its ink.
        if(state.surah!==1&&type==='silent'&&glyph.letters.some(ci=>paint[ci]!=='silent'))type='';
      }
      appendGlyph(svg,glyph,type);
    }
    node.append(svg);glyphWords.set(node,{data,svg,meta:glyphs});return node;
  }
  function appendGlyph(svg,glyph,type) {
    const offset=glyph.x||glyph.y?`translate(${glyph.x} ${glyph.y})`:'';
    const add=(d,mark=null)=>{
      if(!d)return;
      const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',d);
      if(offset)path.setAttribute('transform',offset);
      if(type)path.setAttribute('class','tajwid-'+type);
      if(mark) {
        const [x,y,w,h]=mark.bounds,cx=x+w/2,bottom=y+h;
        path.setAttribute('transform',`${offset?offset+' ':''}translate(${cx} ${bottom}) scale(1.6) translate(${-cx} ${-bottom})`);
        path.setAttribute('stroke',type?ruleColor({color:type}):'var(--ink)');
        path.setAttribute('stroke-width','16');path.setAttribute('stroke-linejoin','round');
        path.setAttribute('data-damma','enhanced');
      }
      svg.append(path);
    };
    if(!state.clearDamma||!glyph.damma?.length){add(glyph.d);return;}
    const parts=glyph.d.split(/(?=M)/).filter(Boolean),indices=new Set(glyph.damma.map(m=>m.part));
    add(parts.filter((_,i)=>!indices.has(i)).join(''));
    for(const mark of glyph.damma)add(parts[mark.part],mark);
  }
  function verseContent(v,glyphs,indices=null,marker=true) {
    const frag=document.createDocumentFragment(),words=wordsOf(v),ending=document.createElement('span');ending.className='quran-ending';
    const list=indices || words.map((_,i)=>i);
    for(const wi of list) {
      const node=coloredWord(v,words[wi],wi,glyphs);
      if(marker && wi===words.length-1)ending.append(node);else frag.append(node,document.createTextNode(' '));
    }
    if(marker) {const m=document.createElement('span');m.className='verse-marker';m.textContent=ar(v.aya_no);m.setAttribute('aria-hidden','true');ending.append(m);frag.append(ending);}
    return frag;
  }
  function pages() {return [...new Set(state.verses.map(v=>Number(v.page)))];}
  function pageStart(page) {return state.verses.find(v=>Number(v.page)===page);}
  function pageVerses() {return state.verses.filter(v=>Number(v.page)===state.page);}
  function updateBookmark() {
    $('resume-position').hidden=!bookmark;
    if(bookmark)$('resume-position').textContent=`الموضع المحفوظ · ${names[bookmark.surah]} · آية ${ar(bookmark.ayah)}`;
    $('save-position').setAttribute('aria-pressed',String(bookmark?.surah===state.surah && bookmark?.ayah===state.active));
  }
  function readerError() {
    $('verses').replaceChildren();
    const p=document.createElement('p');p.className='loading';p.setAttribute('role','alert');p.textContent='تعذر تحميل الآيات. ';
    const retry=document.createElement('button');retry.className='reader-retry';retry.textContent='أعد المحاولة';retry.onclick=()=>selectSurah(state.surah,state.active);
    p.append(retry);$('verses').append(p);$('verses').setAttribute('aria-busy','false');
  }
  async function showPage(page,focusVerse=null) {
    const id=++readerRequest,surah=state.surah;
    state.page=page;
    $('verses').setAttribute('aria-busy','true');
    $('verses').replaceChildren(Object.assign(document.createElement('p'),{className:'loading',textContent:'جارٍ تحميل الآيات…'}));
    const p=pages(),index=p.indexOf(page),visible=pageVerses();
    $('page-previous').disabled=index===0&&surah===1;$('page-next').disabled=index===p.length-1&&surah===lastSurah;
    $('page-previous').textContent=index===0?'السورة السابقة':'الصفحة السابقة';
    $('page-next').textContent=index===p.length-1?'السورة التالية':'الصفحة التالية';
    $('page-status').textContent=`آيات ${ar(visible[0].aya_no)}–${ar(visible.at(-1).aya_no)}`;
    $('page-number').textContent=ar(page);$('mushaf-juzz').textContent=`الجزء ${ar(visible[0].jozz)}`;
    $('basmala').hidden=page!==p[0]||surah===9;
    $('verse-number').value=String(focusVerse || visible[0].aya_no);
    $('verse-jump-error').hidden=true;$('verse-number').removeAttribute('aria-invalid');
    try {
      const {glyphs}=await getData(surah);
      if(id!==readerRequest || surah!==state.surah)return;
      $('verses').replaceChildren();
      for(const v of visible) {
        const b=document.createElement('button');b.className='ayah';b.dataset.verse=v.aya_no;
        b.setAttribute('aria-label',`الآية ${ar(v.aya_no)}: ${wordsOf(v).join(' ')}، افتح أحكام التجويد`);b.setAttribute('aria-haspopup','dialog');
        b.append(verseContent(v,glyphs));b.onclick=()=>openVerse(v.aya_no,b);$('verses').append(b,document.createTextNode(' '));
      }
      $('verses').setAttribute('aria-busy','false');
      if(focusVerse) {const b=$('verses').querySelector(`[data-verse="${focusVerse}"]`);b?.focus({preventScroll:true});b?.scrollIntoView({block:'nearest',behavior:'smooth'});}
    } catch (_) {if(id===readerRequest)readerError();}
  }
  async function selectSurah(surah,ayah=1,lastPage=false) {
    const id=++readerRequest;state.surah=surah;state.active=ayah;
    $('surah-select').value=String(surah);$('previous-surah').disabled=surah===1;$('next-surah').disabled=surah===lastSurah;
    $('surah-title').textContent=`سورة ${names[surah]}`;$('mushaf-name').textContent=names[surah];
    $('reader').setAttribute('aria-label',`قراءة سورة ${names[surah]}`);document.title=`مصحف ورش · ${names[surah]}`;
    $('fatiha-listening').hidden=surah!==1;
    $('verse-jump-error').textContent=`اختر آية من ١ إلى ${ar(verseCount[surah])}.`;
    $('page-layout-note').hidden=surah===1;
    $('bookmark-status').textContent='';if(surah!==1)$('audio').pause();
    $('verses').setAttribute('aria-busy','true');$('verses').textContent='جارٍ تحميل الآيات…';
    renderLegend();
    try {
      const data=await getData(surah);
      if(id!==readerRequest)return;
      state.verses=data.verses;state.rules=data.rules;
      const v=lastPage?pageStart(pages().at(-1)):state.verses[ayah-1]||state.verses[0];state.active=v.aya_no;
      updateBookmark();await showPage(Number(v.page),ayah===1?null:v.aya_no);
    } catch (_) {if(id===readerRequest)readerError();}
  }
  function renderLegend() {
    const items=state.surah===1?[
      ['required','مد لازم','٦ حركات، في الوصل والوقف'],['stop','مد عارض للسكون','٢ أو ٤ أو ٦ حركات عند الوقف'],['heavy','تفخيم','الحرف الملوّن يُقرأ مفخمًا'],['silent','حرف غير منطوق','بحسب موضعه وطريقة الوصل']
    ]:[
      ['required','مد ست حركات','اللازم والمتصل والمنفصل وفواتح السور على الوجه المعروض'],['stop','مد عارض للسكون','٢ أو ٤ أو ٦ حركات عند الوقف'],['heavy','تفخيم وتغليظ','حروف الاستعلاء والراء واللام في مواضع مختارة'],['silent','حرف غير منطوق','بحسب موضعه وطريقة الوصل'],['ghunna','غنة','مواضع مختارة من الغنة والإخفاء والإدغام'],['qalqala','قلقلة','قطب جد عند السكون'],['badal','مد بدل','٢ أو ٤ أو ٦ بحسب وجه الأزرق'],['lin','مد اللين المهموز','التوسط ٤ حركات على الوجه المعروض؛ راجع البطاقة لأحكام الوقف'],['taqlil','تقليل','الألف بين الفتح والإمالة، قولًا واحدًا أو على الوجه المقدّم'],['ibdal','إبدال وتسهيل','همزة مفردة مبدلة، أو همزة ثانية من كلمة أو من كلمتين'],['naql','نقل حركة الهمزة','الحرف الذي تلقى الحركة عند وصل الكلمتين أو لام التعريف']
    ];
    $('legend-items').replaceChildren();
    for(const [type,title,detail] of items) {
      const li=document.createElement('li'),swatch=document.createElement('span'),strong=document.createElement('strong'),small=document.createElement('span');
      swatch.className=`swatch tajwid-${type}`;swatch.textContent='●';swatch.setAttribute('aria-hidden','true');strong.textContent=title;small.textContent=detail;li.append(swatch,strong,small);$('legend-items').append(li);
    }
  }
  async function repaintReader() {
    const request=readerRequest,surah=state.surah;
    try {const {glyphs}=await getData(surah);if(request!==readerRequest)return;
      for(const b of $('verses').querySelectorAll('.ayah')) {const v=state.verses[Number(b.dataset.verse)-1];b.replaceChildren(verseContent(v,glyphs));}
      if(tajwid.open)renderRules();
    }catch(_){readerError();}
  }
  function setReading(mode) {
    state.reading=mode;
    for(const name of ['wasl','waqf'])for(const prefix of ['reading-','dialog-'])$(prefix+name).setAttribute('aria-pressed',String(mode===name));
    updateReadingNote();savePreferences();
    state.rulePage=0;state.focus=null;repaintReader();
  }
  function chunkSize() {return Math.max(2,Math.round((window.innerWidth<=520?120:180)/state.fontSize));}
  function chunks() {
    const v=state.verses[state.active-1],size=chunkSize();return Math.ceil(wordsOf(v).length/size);
  }
  async function openVerse(n,opener=null) {
    if(n<1 || n>state.verses.length)return;
    const id=++dialogRequest;state.active=n;state.segment=0;state.rulePage=0;state.focus=null;
    if(opener)savedOpener=opener;
    $('tajwid-title').textContent=`أحكام الآية ${ar(n)}`;$('tajwid-surah').textContent=`سورة ${names[state.surah]} · ورش عن نافع`;
    if(!tajwid.open){tajwid.showModal();document.body.classList.add('modal-open');}
    $('selected-verse').textContent='جارٍ تحميل الآية…';$('annotations-top').replaceChildren();$('annotations-bottom').replaceChildren();$('tajwid-arrows').replaceChildren();
    $('rule-explain-text').textContent='اضغط على بطاقة الحكم لقراءة الشرح.';$('rule-source').hidden=true;
    $('rule-context').replaceChildren();$('rule-context').hidden=true;$('rule-reference').hidden=true;
    const v=state.verses[n-1];
    try {
      await getData(state.surah);
      if(id!==dialogRequest || !tajwid.open)return;
      renderRules();updateBookmark();
      if(Number(v.page)!==state.page)await showPage(Number(v.page));
      if(id===dialogRequest)$('verse-number').value=String(n);
    }catch(_){if(id===dialogRequest){$('selected-verse').textContent='تعذر تحميل الآية. أغلق النافذة وأعد المحاولة.';}}
  }
  async function renderRules() {
    const id=dialogRequest,v=state.verses[state.active-1];
    if(!v || !tajwid.open)return;
    const {glyphs}=await getData(state.surah);
    if(id!==dialogRequest || !tajwid.open)return;
    diagramGlyphs=glyphs;
    const size=chunkSize(),total=chunks();state.segment=Math.min(state.segment,total-1);
    const start=state.segment*size,end=Math.min(wordsOf(v).length,start+size);
    segmentWords=Array.from({length:end-start},(_,i)=>start+i);
    $('selected-verse').replaceChildren(verseContent(v,glyphs,segmentWords,end===wordsOf(v).length));
    const featured=r=>r.color==='naql'?2:r.color==='lin'?1:0;
    const rules=(state.rules[state.active]||[]).filter(r=>applies(r)&&r.targets.some(([wi])=>wi>=start&&wi<end)).sort((a,b)=>Number(featured(b))-Number(featured(a)));
    const rulePages=Math.max(1,Math.ceil(rules.length/6));state.rulePage=Math.min(state.rulePage,rulePages-1);
    diagramRules=rules.slice(state.rulePage*6,state.rulePage*6+6);
    $('annotations-top').replaceChildren();$('annotations-bottom').replaceChildren();
    const split=Math.ceil(diagramRules.length/2);
    diagramRules.forEach((rule,index)=>{
      const card=document.createElement('button');card.className='annotation-callout';card.dataset.rule=index;card.dataset.side=index<split?'top':'bottom';card.style.setProperty('--callout-color',ruleColor(rule));card.setAttribute('aria-pressed','false');
      const title=document.createElement('strong');title.textContent=rule.title;const hint=document.createElement('span');hint.textContent=rule.hint;card.append(title,hint);
      card.onclick=()=>selectRule(index);
      $(index<split?'annotations-top':'annotations-bottom').append(card);
    });
    $('segment-controls').hidden=total===1;$('segment-status').textContent=`مجموعة الكلمات ${ar(state.segment+1)} من ${ar(total)}`;
    const selector=$('segment-select');selector.replaceChildren();
    for(let i=0;i<total;i++) {
      const option=document.createElement('option');option.value=String(i);
      option.textContent=`${ar(i+1)} · ${wordsOf(v).slice(i*size,i*size+2).join(' ')}…`;selector.append(option);
    }
    selector.value=String(state.segment);
    $('previous-segment').disabled=state.segment===0;$('next-segment').disabled=state.segment===total-1;
    $('rule-page-controls').hidden=rulePages===1;$('rule-page-status').textContent=`الأحكام ${ar(state.rulePage+1)} من ${ar(rulePages)}`;
    $('previous-rule-page').disabled=state.rulePage===0;$('next-rule-page').disabled=state.rulePage===rulePages-1;
    $('previous-verse').disabled=state.active===1;$('next-verse').disabled=state.active===state.verses.length;
    document.querySelectorAll('.ayah').forEach(b=>b.classList.toggle('selected',Number(b.dataset.verse)===state.active));
    state.focus=null;$('rule-source').hidden=true;
    $('rule-context').replaceChildren();$('rule-context').hidden=true;$('rule-reference').hidden=true;
    $('rule-explain-text').textContent=diagramRules.length?'اضغط على بطاقة الحكم لقراءة الشرح.':'لا توجد بطاقة ضمن الأحكام المختارة لهذه الكلمات في وضع القراءة الحالي.';
    requestAnimationFrame(drawArrows);
  }
  async function selectRule(index) {
    const rule=diagramRules[index];if(!rule)return;state.focus=index;
    const request=dialogRequest,surah=state.surah,active=state.active;
    $('selected-verse').querySelectorAll('.arrow-focus').forEach(e=>e.classList.remove('arrow-focus'));
    for(const [wi] of rule.targets)$('selected-verse').querySelector(`[data-word="${wi}"]`)?.classList.add('arrow-focus');
    $('annotation-diagram').querySelectorAll('.annotation-callout').forEach((e,i)=>e.setAttribute('aria-pressed',String(i===index)));
    $('rule-explain-text').textContent=rule.explain;
    $('rule-source').href=rule.source;$('rule-source').hidden=!rule.source;
    $('rule-reference').textContent=rule.reference||'';$('rule-reference').hidden=!rule.reference;
    const context=$('rule-context');context.replaceChildren();context.hidden=true;
    const relevant=(rule.contexts||[]).filter(c=>segmentWords.includes(c.word??c.receiver_word));
    if(relevant.length&&diagramGlyphs) {
      if(relevant.some(c=>c.next_verse)) {
        const next=state.verses[active],current=state.verses[active-1],currentGlyphs=diagramGlyphs;
        if(next) {
          context.hidden=false;context.textContent='جارٍ تحميل وصلة الآيتين…';
          try {
            const {glyphs:nextGlyphs}=await getData(surah);
            if(request!==dialogRequest||state.focus!==index||diagramRules[index]!==rule||state.active!==active||state.surah!==surah||!tajwid.open)return;
            context.replaceChildren();context.append(verseContent(current,currentGlyphs,[relevant[0].receiver_word],true),document.createTextNode(' '),verseContent(next,nextGlyphs,[relevant[0].hamza_word],false));
          } catch (_) {
            if(request===dialogRequest&&state.focus===index&&diagramRules[index]===rule)context.textContent='تعذر تحميل كلمات الوصلة. أعد اختيار البطاقة للمحاولة.';
          }
        }
      } else {
        const first=Math.min(...relevant.map(c=>c.word??c.receiver_word)),last=Math.max(...relevant.map(c=>c.word??c.hamza_word));
        context.append(verseContent(state.verses[state.active-1],diagramGlyphs,Array.from({length:last-first+1},(_,i)=>first+i),false));
        context.hidden=false;
      }
    }
    requestAnimationFrame(drawArrows);
  }
  function letterRect(wi,ci) {
    const node=$('selected-verse').querySelector(`[data-word="${wi}"]`),entry=glyphWords.get(node);if(!entry)return;
    const box=entry.data.anchors[ci];if(!box)return;
    const rect=entry.svg.getBoundingClientRect(),height=entry.meta.ascent+entry.meta.descent;
    const left=rect.left+box[0]/entry.data.advance*rect.width,right=rect.left+box[2]/entry.data.advance*rect.width;
    const top=rect.top+(box[1]+entry.meta.ascent)/height*rect.height,bottom=rect.top+(box[3]+entry.meta.ascent)/height*rect.height;
    return {left,right,top,bottom,width:right-left,height:bottom-top};
  }
  function drawArrows() {
    if(!tajwid.open)return;
    const svg=$('tajwid-arrows'),bounds=$('annotation-diagram').getBoundingClientRect();svg.replaceChildren();
    if(state.focus===null)return;
    if(!bounds.width||!bounds.height)return;svg.setAttribute('viewBox',`0 0 ${bounds.width} ${bounds.height}`);
    for(const card of $('annotation-diagram').querySelectorAll('.annotation-callout')) {
      const index=Number(card.dataset.rule);if(state.focus!==null && state.focus!==index)continue;
      const rule=diagramRules[index],rect=card.getBoundingClientRect(),top=card.dataset.side==='top',color=ruleColor(rule);
      for(const [wi,ci] of rule.targets) {
        if(!segmentWords.includes(wi))continue;
        let dest=letterRect(wi,ci);
        const usable=r=>r && r.width>0 && r.height>0 && r.left>=bounds.left-1 && r.right<=bounds.right+1 && r.top>=bounds.top && r.bottom<=bounds.bottom+1;
        if(!usable(dest))dest=$('selected-verse').querySelector(`[data-word="${wi}"]`)?.getBoundingClientRect();
        if(!usable(dest))continue;
        const x1=rect.left+rect.width/2-bounds.left,y1=(top?rect.bottom:rect.top)-bounds.top,x2=dest.left+dest.width/2-bounds.left,y2=(top?dest.top+3:dest.bottom-3)-bounds.top;
        const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',`M ${x1} ${y1} C ${x1} ${(y1+y2)/2},${x2} ${(y1+y2)/2},${x2} ${y2}`);path.setAttribute('stroke',color);path.setAttribute('stroke-width',state.focus===index?'2.3':'1.7');path.setAttribute('fill','none');svg.append(path);
        const head=document.createElementNS('http://www.w3.org/2000/svg','path'),sign=top?-1:1;head.setAttribute('d',`M ${x2-3.5} ${y2+sign*7} L ${x2} ${y2} L ${x2+3.5} ${y2+sign*7}`);head.setAttribute('stroke',color);head.setAttribute('stroke-width','1.7');head.setAttribute('fill','none');svg.append(head);
      }
    }
  }
  function configureDialog(dialog,closeId) {
    $(closeId).onclick=()=>dialog.close();
    dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
    dialog.addEventListener('close',()=>{
      document.body.classList.remove('modal-open');
      if(dialog===tajwid){dialogRequest++;$('selected-verse').replaceChildren();$('tajwid-arrows').replaceChildren();document.querySelectorAll('.ayah.selected').forEach(b=>b.classList.remove('selected'));if(savedOpener?.isConnected)savedOpener.focus({preventScroll:true});}
    });
  }
  configureDialog(tajwid,'close-tajwid');configureDialog($('sources-dialog'),'close-sources');
  $('sources').onclick=()=>{$('sources-dialog').showModal();document.body.classList.add('modal-open');};
  for(const [n,name] of SURAHS) {
    const option=document.createElement('option');option.value=String(n);option.textContent=`${ar(n)} · ${name}`;$('surah-select').append(option);
  }
  $('surah-select').onchange=e=>selectSurah(Number(e.target.value));
  $('previous-surah').onclick=()=>selectSurah(state.surah-1);$('next-surah').onclick=()=>selectSurah(state.surah+1);
  function turnPage(step) {
    $('reader').scrollIntoView({block:'start'});
    const p=pages(),page=p[p.indexOf(state.page)+step];
    if(page!==undefined){state.active=pageStart(page).aya_no;showPage(page);updateBookmark();return;}
    if(names[state.surah+step])selectSurah(state.surah+step,1,step<0);
  }
  $('page-previous').onclick=()=>turnPage(-1);$('page-next').onclick=()=>turnPage(1);
  function requestedVerse() {
    const n=parseVerseNumber($('verse-number').value);
    if(!Number.isInteger(n)||n<1||n>state.verses.length){$('verse-jump-error').hidden=false;$('verse-number').setAttribute('aria-invalid','true');$('verse-number').focus();return null;}
    $('verse-jump-error').hidden=true;$('verse-number').removeAttribute('aria-invalid');return n;
  }
  $('verse-jump').onsubmit=async event=>{
    event.preventDefault();const n=requestedVerse();if(n===null)return;
    state.active=n;await showPage(Number(state.verses[n-1].page),n);updateBookmark();
  };
  $('save-position').onclick=()=>{
    const ayah=requestedVerse();if(ayah===null)return;
    try {const value={surah:state.surah,ayah};localStorage.setItem(bookmarkKey,JSON.stringify(value));bookmark=value;$('bookmark-status').textContent=`تم حفظ ${names[state.surah]} · الآية ${ar(ayah)} في هذا المتصفح.`;state.active=ayah;updateBookmark();}
    catch(_){$('bookmark-status').textContent='تعذر حفظ الموضع في هذا المتصفح.';}
  };
  $('resume-position').onclick=()=>{if(bookmark)selectSurah(bookmark.surah,bookmark.ayah);};
  $('segment-select').onchange=e=>{state.segment=Number(e.target.value);state.rulePage=0;renderRules();};
  $('previous-verse').onclick=()=>openVerse(state.active-1);$('next-verse').onclick=()=>openVerse(state.active+1);
  for(const [id,delta] of [['previous-segment',-1],['next-segment',1]])$(id).onclick=()=>{state.segment+=delta;state.rulePage=0;renderRules();};
  for(const [id,delta] of [['previous-rule-page',-1],['next-rule-page',1]])$(id).onclick=()=>{state.rulePage+=delta;renderRules();};
  function setView(page) {state.view=page?'page':'verse';$('verses').className='verses '+(page?'page-view':'verse-view');$('page-mode').setAttribute('aria-pressed',String(page));$('verse-mode').setAttribute('aria-pressed',String(!page));savePreferences();}
  $('page-mode').onclick=()=>setView(true);$('verse-mode').onclick=()=>setView(false);
  function resizeFont(delta) {
    const firstWord=state.segment*chunkSize(),oldSize=state.fontSize;
    state.fontSize=Math.max(32,Math.min(64,state.fontSize+delta));
    document.documentElement.style.setProperty('--verse-size',state.fontSize+'px');
    for(const prefix of ['', 'dialog-']) {
      $(prefix+'smaller').disabled=state.fontSize===32;$(prefix+'larger').disabled=state.fontSize===64;
    }
    if(tajwid.open&&oldSize!==state.fontSize){state.segment=Math.floor(firstWord/chunkSize());state.rulePage=0;renderRules();}
    savePreferences();
  }
  $('smaller').onclick=()=>resizeFont(-2);$('larger').onclick=()=>resizeFont(2);
  $('dialog-smaller').onclick=()=>resizeFont(-2);$('dialog-larger').onclick=()=>resizeFont(2);
  $('tajwid-colors').onchange=e=>{state.colored=e.target.checked;savePreferences();repaintReader();};
  function setDammaClarity(enabled) {
    state.clearDamma=enabled;
    for(const id of ['clear-damma','dialog-clear-damma'])$(id).checked=enabled;
    document.documentElement.classList.toggle('damma-clear',enabled);savePreferences();
    return repaintReader();
  }
  for(const id of ['clear-damma','dialog-clear-damma'])$(id).onchange=e=>setDammaClarity(e.target.checked);
  for(const name of ['wasl','waqf'])for(const prefix of ['reading-','dialog-'])$(prefix+name).onclick=()=>setReading(name);
  $('repeat').onchange=e=>{$('audio').loop=e.target.checked;};$('audio').addEventListener('error',()=>{$('audio-error').hidden=false;});
  if(typeof ResizeObserver!=='undefined')new ResizeObserver(()=>requestAnimationFrame(drawArrows)).observe($('annotation-diagram'));
  $('selected-verse').addEventListener('scroll',()=>requestAnimationFrame(drawArrows));
  let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(tajwid.open){state.rulePage=0;renderRules();}},120);});
  document.fonts?.ready.then(()=>requestAnimationFrame(drawArrows));
  $('tajwid-colors').checked=state.colored;
  for(const id of ['clear-damma','dialog-clear-damma'])$(id).checked=state.clearDamma;
  document.documentElement.classList.toggle('damma-clear',state.clearDamma);
  setView(state.view==='page');resizeFont(0);
  for(const name of ['wasl','waqf'])for(const prefix of ['reading-','dialog-'])$(prefix+name).setAttribute('aria-pressed',String(state.reading===name));
  updateReadingNote();
  selectSurah(bookmark?.surah||2,bookmark?.ayah||1);
})();
