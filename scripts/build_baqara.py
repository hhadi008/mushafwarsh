"""Compile selected educational annotations and word outlines from Warsh v10.
Run with a matching source TTF; displayed Quran words are never rewritten.
The source annotations are deterministic rule selections, not a certification
or a complete enumeration of all Warsh reading combinations.
"""
import sys,json,re,collections,unicodedata,argparse
from naql import naql_cards
from lin_mahmuz import lin_mahmuz_cards
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('font',nargs='?',type=Path,default=ROOT/'fonts/warsh-source.ttf')
parser.add_argument('--annotations-only',action='store_true',help='Compile annotations without regenerating word outlines.')
args=parser.parse_args()
FONT=args.font
V=json.loads((ROOT/'data/baqara.json').read_text(encoding='utf-8'))
FATHA='َ';KASRA='ِ';DAMMA='ُ';SUKUN='ْ';SHADDA='ّ'
VOWELS=set('ًٌٍَُِٖٗٞ');TANWIN=set('ًٌٍٖٗٞ')
HEAVY=set('خصضغطقظ');SUN=set('تثدذرزسشصضطظلن')
BASE=re.compile('[\u0621-\u063a\u0641-\u064a\u0671\u06d2]')
SOURCES={
 'ayman':'https://faculty.ksu.edu.sa/sites/default/files/ltjwyd_lmswr_4.pdf',
 'course':'https://linktr.ee/dr.aymanswaid',
 'warsh':'https://dr-nadyelkot.com/book7_page/أصول-رواية-ورش-عن-نافع/المد-المنفصل/',
 'mim':'https://dr-nadyelkot.com/book7_page/أصول-رواية-ورش-عن-نافع/ميم-الجمع/',
 'badal':'https://dr-nadyelkot.com/book7_page/أصول-رواية-ورش-عن-نافع/المد-البدل/',
 'ra':'https://gcp.islamweb.net/ar/library/content/245/30/باب-مذاهبهم-في-الراءات',
 'lam':'https://dr-nadyelkot.com/book7_page/باب-اللامات/',
 'nun':'https://gcp.islamweb.net/ar/library/content/245/27/باب-أحكام-النون-الساكنة-والتنوين'
}
# Original short teaching summaries, with sources recorded by topic.
DEFS={
 'heavy':('تفخيم حروف الاستعلاء','خص ضغط قظ','الحرف المشار إليه من حروف الاستعلاء؛ حافظ على تفخيمه مع ضبط مخرجه.', 'heavy','ayman'),
 'ra-heavy':('تفخيم الراء','راء مفخّمة','الراء المشار إليها مفخمة في هذا الموضع على وجه القراءة المعروض. تجنب المبالغة في تكريرها.', 'heavy','ra'),
 'ra-thin':('ترقيق الراء','راء مرقّقة','الراء المشار إليها مرققة في هذا الموضع. عند الأزرق يدخل في أسباب الترقيق الكسر اللازم والياء الساكنة في الكلمة، مع استثناءات مروية.', '', 'ra'),
 'lam-heavy':('تغليظ اللام عند الأزرق','بعد ص أو ط أو ظ','اللام المفتوحة المشار إليها مسبوقة بصاد أو طاء أو ظاء مفتوحة أو ساكنة؛ تُغلّظ على هذا الوجه.', 'heavy','lam'),
 'god-heavy':('تفخيم لام لفظ الجلالة','بعد فتح أو ضم','تفخّم لام لفظ الجلالة هنا لسبقها بفتح أو ضم، أو عند الابتداء بلفظ الجلالة.', 'heavy','lam'),
 'god-thin':('ترقيق لام لفظ الجلالة','بعد كسر','تُرقق لام لفظ الجلالة هنا لأن الحركة السابقة لها كسرة.', '', 'lam'),
 'moon':('اللام القمرية','إظهار اللام','أظهر لام التعريف قبل الحرف القمري المشار إليه.', '', 'nun'),
 'sun':('اللام الشمسية','إدغام لام التعريف','تدغم لام التعريف في الحرف الشمسي بعدها، فيُنطق الحرف التالي مشددا.', 'silent','nun'),
 'wasl':('همزة الوصل','تسقط في الوصل','لا تنطق همزة الوصل عند وصل هذه الكلمة بما قبلها. عند الابتداء بها تُنطق بالحركة المناسبة.', 'silent','course'),
 'silent':('حرف غير منطوق','حرف مرسوم لا يُنطق','الحرف المشار إليه محفوظ في رسم المصحف ولكنه غير منطوق في هذا الموضع.', 'silent','course'),
 'natural':('المد الطبيعي','حركتان','حرف المد المشار إليه يمد حركتين هنا، دون همز أو سكون يوجب زيادة المد.', '', 'course'),
 'stop':('المد العارض للسكون','عند الوقف: ٢ أو ٤ أو ٦','عند الوقف على رأس الآية يسكن الحرف الأخير، فيجوز مد حرف المد السابق له حركتين أو أربعًا أو ستًا.', 'stop','course'),
 'required':('المد اللازم','٦ حركات','حرف المد قبل السكون الأصلي أو الحرف المشدد يُمد ست حركات في الوصل والوقف.', 'required','course'),
 'connected':('المد المتصل عند الأزرق','٦ حركات','حرف المد والهمز بعده في الكلمة نفسها. يُمد المتصل ست حركات عند ورش من طريق الأزرق.', 'required','warsh'),
 'plural-sila':('صلة ميم الجمع عند ورش','عند الوصل: ٦ حركات','تُضم ميم الجمع وتُوصل بواو لفظية قبل همزة القطع؛ تمد الصلة ست حركات عند الأزرق. عند الوقف على الميم لا تُقرأ الصلة.', 'required','mim'),
 'major-sila':('مد الصلة الكبرى عند الأزرق','عند الوصل: ٦ حركات','تُوصل هاء الضمير بحرف المد الصغير المكتوب بعدها عند وصلها بالهمز التالي. تمد الصلة الكبرى ست حركات عند الأزرق، وتزول عند الوقف على الهاء.', 'required','warsh'),
 'separated':('المد المنفصل عند الأزرق','عند الوصل: ٦ حركات','حرف المد آخر كلمة والهمز أول الكلمة التالية. عند وصلهما يمد الأزرق ست حركات؛ وعند الوقف على الكلمة الأولى يزول سبب الانفصال.', 'required','warsh'),
 'hamza-substitution':('إبدال الهمزة الثانية','٦ حركات على وجه الإبدال','في الرسم المعروض أبدلت الهمزة الثانية ألفًا، وبعدها ساكن؛ تمد الألف ست حركات على وجه الإبدال المشبع.', 'required','course'),
 'badal':('مد البدل عند الأزرق','٢ أو ٤ أو ٦ بحسب الوجه','تقدم الهمز على حرف المد في هذا الموضع. للأزرق القصر والتوسط والإشباع، مع مراعاة وجه القراءة والتحريرات المرتبطة به.', 'badal','badal'),
 'ghunna':('غنة النون والميم المشددتين','صوت من الخيشوم','أظهر غنة النون أو الميم المشددة من الخيشوم مع إحكام مخرج الحرف، دون تحويل الغنة إلى حركة.', 'ghunna','ayman'),
 'qalqala':('القلقلة','قطب جد · بلا حركة زائدة','أخرج الحرف الساكن المشار إليه بقلقلة، دون إضافة فتحة أو ضمة أو كسرة، ودون ختمه بهمزة أو إطالته.', 'qalqala','ayman'),
 'nun-show':('الإظهار الحلقي','ء هـ ع ح غ خ','أظهر النون الساكنة أو التنوين قبل الحرف الحلقي، دون إدغام أو إخفاء.', '', 'nun'),
 'nun-hide':('الإخفاء الحقيقي','غنة مع إخفاء النون','أخف النون الساكنة أو التنوين قبل حرف الإخفاء المشار إليه، مع إبقاء الغنة والاستعداد لمخرج الحرف التالي.', 'ghunna','nun'),
 'nun-merge':('الإدغام بغنة','ي ن م و','تدغم النون الساكنة أو التنوين في الحرف التالي من ينمو، عند اجتماع الكلمتين، مع الغنة.', 'ghunna','nun'),
 'nun-plain':('الإدغام بلا غنة','ل ر','تدغم النون الساكنة أو التنوين في اللام أو الراء التالية، دون غنة.', 'silent','nun'),
 'nun-change':('الإقلاب','قبل الباء','تقلب النون الساكنة أو التنوين ميمًا مخفاة قبل الباء، مع الغنة، دون ضغط زائد على الشفتين.', 'ghunna','nun'),
 'mim-show':('الإظهار الشفوي','إظهار الميم الساكنة','أظهر الميم الساكنة قبل الحرف التالي، دون إخفاء أو إدغام. انتبه خصوصًا عند الفاء والواو.', '', 'course'),
 'mim-hide':('الإخفاء الشفوي','ميم ساكنة قبل باء','أخف الميم الساكنة قبل الباء مع الغنة، دون ضغط زائد على الشفتين.', 'ghunna','course'),
 'mim-merge':('الإدغام الشفوي','ميم ساكنة قبل ميم','تدغم الميم الساكنة في الميم التالية فتُنطق ميمًا مشددة بغنة.', 'ghunna','course'),
}
def groups(text):
 starts=[m.start() for m in BASE.finditer(text)]
 return [{'char':text[s].replace('ے','ي'),'marks':text[s+1:(starts[i+1] if i+1<len(starts) else len(text))], 'start':s,'end':starts[i+1] if i+1<len(starts) else len(text)} for i,s in enumerate(starts)]
def has(g,v):return v in g['marks']
def vowel(g):
 return next((x for x in [KASRA,DAMMA,FATHA] if has(g,x)),None)
def sak(g):return not any(x in g['marks'] for x in VOWELS) and not has(g,SHADDA)
def hamza(g):return g['char'] in 'ءأإآؤئ' or 'ٔ' in g['marks'] or 'ٕ' in g['marks']
def spelling(text):
 t=text.replace('ٰ','ا').replace('ے','ي').replace('ـ','')
 return ''.join(c for c in t if BASE.fullmatch(c)).replace('ٱ','ا')
compiled=[]; counts=collections.Counter()
for vi,v in enumerate(V):
 words=v['words']; G=[groups(t) for t in words]; buckets=collections.OrderedDict()
 def add(kind,wi,ci,when='both',paint=True):
  if wi<0 or wi>=len(G) or ci<0 or ci>=len(G[wi]):return
  key=(kind,when);entry=buckets.setdefault(key,{'kind':kind,'when':when,'targets':[],'paint':paint})
  target=[wi,ci]
  if target not in entry['targets']:entry['targets'].append(target)
 def nextletter(wi,ci):
  if ci+1<len(G[wi]):return wi,ci+1,G[wi][ci+1],'both'
  for nw in range(wi+1,len(G)):
   if G[nw]:return nw,0,G[nw][0],'both'
  if vi+1<len(V):
   # Cross-verse effects are deliberately excluded from the static highlights;
   # only explicit same-verse environments are selected here.
   return None
  return None
 for wi,gg in enumerate(G):
  if not gg:continue
  text=words[wi];spell=spelling(text);bases=''.join(g['char'] for g in gg)
  final=wi==len(words)-1
  initial=wi==next(i for i,x in enumerate(G) if x)
  # Definite article, including the attached conjunctions / prepositions.
  article=None
  if 'الله' not in bases:
   for j in range(min(3,len(gg)-2)):
    if gg[j]['char'] in 'اٱ' and gg[j+1]['char']=='ل' and (j>0 or '۬' in gg[j]['marks'] or '۪' in gg[j]['marks']) and all(g['char'] in 'وفبك' for g in gg[:j]):article=j;break
   if article is None:
    for j in [0,1]:
     if j+2<len(gg) and gg[j]['char']=='ل' and gg[j+1]['char']=='ل' and (j>0 or '۬' in gg[j]['marks'] or '۪' in gg[j]['marks']) and all(g['char'] in 'وف' for g in gg[:j]):article=j;break
  if article is not None:
   li=article+1;kind='sun' if gg[li+1]['char'] in SUN else 'moon';add(kind,wi,li)
   if gg[article]['char'] in 'اٱ':add('wasl',wi,article,'wasl' if initial and article==0 else 'both')
  # Explicitly marked hamzat al-wasl on verbs and names (not hamzat al-qat').
  for ci,g in enumerate(gg):
   if g['char'] in 'اٱ' and ('۬' in g['marks'] or '۪' in g['marks']) and ci<=1 and (ci==0 or gg[0]['char'] in 'وف') and any(bases[ci:].startswith(t) for t in ['است','اصط','اخت','ابت','اتق','اتخ','اذكر','اضرب','ادخل','اعلم','اعبد','اسجد','اقتل','اذبح','اضطر','اهبط']):
    add('wasl',wi,ci,'wasl' if initial and ci==0 else 'both')
   if g['char'] in HEAVY:add('heavy',wi,ci)
   if g['char'] in 'نم' and has(g,SHADDA):add('ghunna',wi,ci)
   if g['char'] in 'قطبجد' and has(g,SUKUN):add('qalqala',wi,ci)
   if g['char']=='ا' and ('۟' in g['marks'] or (ci==len(gg)-1 and ci>0 and gg[ci-1]['char']=='و' and has(g,SUKUN))):add('silent',wi,ci,'wasl' if initial and ci==0 else 'both')
   if g['char']=='ل' and ci>0 and has(g,FATHA) and gg[ci-1]['char'] in 'صطظ' and (has(gg[ci-1],FATHA) or has(gg[ci-1],SUKUN)):
    # Do not collapse the reported alternatives of musalla to a single colour.
    if not ('مصل' in bases and ci==len(gg)-2):add('lam-heavy',wi,ci)
   if g['char']=='ر':
    # Selected clear environments; ambiguous combinations remain uncoloured.
    islast=ci==len(gg)-1;vow=vowel(g);thin=False;clear=True
    if any(x in spell for x in ['إبراهيم','إسرائيل','عمران']):thin=False
    elif any(x in spell for x in ['ذكرا','حجرا','سترا','إمرا','وزرا','صهرا']):clear=False
    elif bases.count('ر')>1:clear=False
    elif vow==KASRA:thin=True
    elif ci>0:
     prev=gg[ci-1]
     if prev['char']=='ي' and sak(prev):thin=True
     elif has(prev,KASRA):thin=not(ci==1 and prev['char'] in 'بل')
     elif sak(prev) and ci>1 and has(gg[ci-2],KASRA) and prev['char'] not in HEAVY-set('خ'):thin=True
     if any(x['char'] in 'قضط' for x in gg[ci+1:ci+3]):thin=False
    if clear:
     if final and islast and vow==KASRA and not (ci>0 and gg[ci-1]['char']=='ي') and not any('۪' in x['marks'] for x in gg[:ci]):
      add('ra-thin',wi,ci,'wasl'); # Waqf can change the environment; do not guess.
     else:add('ra-thin' if thin else 'ra-heavy',wi,ci)
  # Allah: the lams form one source ligature, with a shared letter anchor.
  if 'الله' in bases or bases in ('لله','ولله','فلله'):
   lastlam=max(ci for ci,g in enumerate(gg) if g['char']=='ل')
   prevv=None
   if bases in ('لله','ولله','فلله'):prevv=KASRA
   elif bases.startswith(('بالله','وبالله','فبالله')):prevv=KASRA
   elif wi>0:
    pg=next((x for x in reversed(G[:wi]) if x),[])
    for q in reversed(pg):
     if vowel(q):prevv=vowel(q);break
   add('god-thin' if prevv==KASRA else 'god-heavy',wi,lastlam)
  # Nun sakinah / tanwin: marked source environments, same-verse only.
  for ci,g in enumerate(gg):
   # The small high mim replaces a tanwin component in this Warsh source.
   # It is also used on nun sakinah. Require the following ba in either case.
   if 'ۢ' in g['marks']:
    nxt=nextletter(wi,ci)
    if nxt and nxt[2]['char']=='ب':
     add('nun-change',wi,ci);continue
   tan=any(x in g['marks'] for x in TANWIN)
   nunsakin=g['char']=='ن' and sak(g)
   if not(tan or nunsakin):continue
   nxt=nextletter(wi,ci)
   if tan:
    for nw in range(wi+1,len(G)):
     if G[nw]:nxt=(nw,0,G[nw][0],'both');break
    else:nxt=None
   if not nxt:continue
   nw,nc,ng,when=nxt;ch=ng['char']
   # Warsh naql can move the initial hamza's vowel. No generic nun rule is
   # asserted for a plain alif whose pronunciation needs separate naql review.
   if ch in 'اٱ':continue
   if ch in 'ءأإؤئآهعحغخ':kind='nun-show'
   elif ch=='ب':kind='nun-change'
   elif ch in 'لر' and nw!=wi:kind='nun-plain'
   elif ch in 'ينمو' and nw!=wi:kind='nun-merge'
   elif ch in 'تثجدذزسشصضطظفقك':kind='nun-hide'
   else:continue
   add(kind,wi,ci,when)
  # Mim sakinah; the written plural-mim sila before hamza is handled separately.
  for ci,g in enumerate(gg):
   if g['char']=='م' and sak(g) and 'ۥ' not in g['marks']:
    nxt=nextletter(wi,ci)
    if nxt:
     nw,nc,ng,when=nxt
     if ng['char'] not in 'اٱ':add('mim-hide' if ng['char']=='ب' else 'mim-merge' if ng['char']=='م' else 'mim-show',wi,ci,when)
  # Source madd signs allow connected / separated / necessary selections.
  natural=[]
  for ci,g in enumerate(gg):
   if vi==0:continue # ALM is read by letter names, with a dedicated annotation.
   islong=False;small='ٰ' in g['marks'] or 'ۥ' in g['marks'] or 'ۦ' in g['marks']
   if small:islong=True
   elif ci>0 and not any(c in g['marks'] for c in VOWELS) and SHADDA not in g['marks']:
    prev=gg[ci-1]
    if g['char'] in 'اى' and has(prev,FATHA) and '۟' not in g['marks'] and not (g['char']=='ا' and has(g,SUKUN)):islong=True
    if g['char']=='ي' and has(prev,KASRA) and not has(g,SUKUN):islong=True
    if g['char']=='و' and has(prev,DAMMA) and not has(g,SUKUN):islong=True
   madd='ٓ' in g['marks'];kind=None
   if madd:
    after=gg[ci+1:];nxt=nextletter(wi,ci)
    if after and len(after)==1 and after[0]['char']=='ا' and (has(after[0],SUKUN) or '۟' in after[0]['marks']):
     after=[]
     nxt=nextletter(wi,ci+1)
    if after and (has(after[0],SHADDA) or sak(after[0])) and after[0]['char'] not in 'اويى':kind='hamza-substitution' if ci>0 and hamza(gg[ci-1]) else 'required'
    elif any(hamza(q) for q in after[:1]) or (small and hamza(g)):
     kind='separated' if small and g['char'] in 'يه' and ci==0 else 'connected'
    elif nxt and nxt[0]!=wi and hamza(nxt[2]):kind='separated'
    elif any('ۥ' in q['marks'] or 'ۦ' in q['marks'] for q in [g]) and nxt and hamza(nxt[2]):kind='separated'
    elif hamza(g) and ci>0:kind='connected'
   if kind:
    if kind=='separated' and any(x in g['marks'] for x in 'ۥۦ'):
     kind='plural-sila' if g['char']=='م' else 'major-sila' if g['char']=='ه' else kind
    add(kind,wi,ci,'both');continue # Same-verse word connections persist when stopping at the verse end.
   if islong:
    # Exclude unused terminal plural alif and vowels suppressed before wasl.
    if ci==len(gg)-1 and g['char']=='ا' and ci>0 and gg[ci-1]['char']=='و':continue
    nxt=nextletter(wi,ci)
    if nxt and nxt[0]!=wi and nxt[2]['char'] in 'اٱ' and ('۬' in nxt[2]['marks'] or '۪' in nxt[2]['marks']):continue
    if not small and ci>0 and hamza(gg[ci-1]) and 'إسرائيل' not in spell and not (ci>1 and sak(gg[ci-2])):
     add('badal',wi,ci);continue
    natural.append(ci)
  lastci=len(gg)-1
  stopci=None
  if final and lastci>0 and gg[lastci]['char'] not in 'اةىيو' and not any(x in gg[lastci]['marks'] for x in TANWIN):
   # Arid also applies to final nominative/genitive tanwin, which disappears
   # at waqf; accusative tanwin with a written alif is a different rule.
   if lastci-1 in natural:stopci=lastci-1
   elif 'ٰ' in gg[lastci-1]['marks']:stopci=lastci-1
  elif final and lastci>0 and gg[lastci]['char'] not in 'اةىيو' and any(x in gg[lastci]['marks'] for x in 'ٌٍٖٞ'):
   if lastci-1 in natural:stopci=lastci-1
  if stopci is not None:add('stop',wi,stopci,'waqf')
  for ci in natural:add('natural',wi,ci,'wasl' if ci==stopci else 'both')
  if final and gg[-1]['char'] in 'قطبجد' and not has(gg[-1],SUKUN):add('qalqala',wi,lastci,'waqf')
 if vi==0:
  add('required',0,1);add('required',0,2)
 rules=[]
 for (kind,when),entry in buckets.items():
  title,hint,explain,color,source=DEFS[kind]
  r={'kind':kind,'title':title,'hint':hint,'explain':explain,'when':when,'color':color,'source':SOURCES[source], 'targets':entry['targets'],'words':sorted(set(t[0] for t in entry['targets']))}
  if vi==0 and kind=='required':r.update(title='المد اللازم الحرفي',hint='لام وميم: ٦ حركات',explain='تقرأ الحروف المقطعة بأسمائها: ألف، لام، ميم. يمد حرف المد في لام وميم ست حركات، ولا يضاف مد إلى ألف.')
  rules.append(r);counts[kind]+=len(r['targets'])
 assert rules,('No selected rules',v['aya_no'])
 naql=naql_cards(words,V[vi+1]['words'] if vi+1<len(V) else None)
 rules.extend(naql)
 counts['naql']+=sum(len(r['targets']) for r in naql)
 lin=lin_mahmuz_cards(words)
 rules.extend(lin)
 counts['lin-mahmuz']+=sum(len(r['targets']) for r in lin)
 compiled.append({'aya_no':v['aya_no'],'rules':rules})
(ROOT/'data/baqara-annotations.json').write_text(json.dumps(compiled,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
if args.annotations_only:
 print('Compiled annotations for',len(V),'verses; outlines unchanged.')
 print('Selected rule anchors:',dict(counts))
 sys.exit(0)
# Shape whole source words with the exact matching font. Colours are applied
# later and cannot change Arabic joins, outlines, advances or diacritics.
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
tt=TTFont(FONT);glyphset=tt.getGlyphSet();order=tt.getGlyphOrder()
font=hb.Font(hb.Face(FONT.read_bytes()));hb.ot_font_set_funcs(font)
cache={}
def shaped(text):
 if text in cache:return cache[text]
 gg=groups(text);b=hb.Buffer();b.add_str(text);b.guess_segment_properties();hb.shape(font,b)
 infos=b.glyph_infos;positions=b.glyph_positions;clusters=sorted(set(i.cluster for i in infos));ends={c:next((x for x in clusters if x>c),len(text)) for c in clusters}
 x=0;paths=[];anchor={}
 for info,pos in zip(infos,positions):
  name=order[info.codepoint];pen=SVGPathPen(glyphset);transform=(1,0,0,-1,x+pos.x_offset,-pos.y_offset)
  glyphset[name].draw(TransformPen(pen,transform));d=pen.getCommands()
  letters=[ci for ci,g in enumerate(gg) if info.cluster<=g['start']<ends[info.cluster]]
  if not letters:
   letters=[ci for ci,g in enumerate(gg) if g['start']<=info.cluster<g['end']]
  bounds=BoundsPen(glyphset);glyphset[name].draw(TransformPen(bounds,transform))
  if d:
   paths.append({'d':d,'letters':letters})
   if bounds.bounds:
    for ci in letters:
     a=anchor.get(str(ci));q=bounds.bounds
     anchor[str(ci)]=[min(a[0],q[0]),min(a[1],q[1]),max(a[2],q[2]),max(a[3],q[3])] if a else list(q)
  x+=pos.x_advance
 assert all(info.codepoint!=0 for info in infos),('Missing glyph',text)
 data={'text':text,'advance':x,'anchors':anchor,'paths':paths};cache[text]=data;return data
out=ROOT/'data'/'glyphs';out.mkdir(exist_ok=True)
pages=collections.defaultdict(dict)
for v in V:pages[int(v['page'])][str(v['aya_no'])]=[shaped(t) for t in v['words']]
meta={'upem':tt['head'].unitsPerEm,'ascent':tt['hhea'].ascent,'descent':-tt['hhea'].descent}
for page,data in pages.items():
 (out/f'baqara-{page:03}.json').write_text(json.dumps({**meta,'verses':data},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('Compiled',len(V),'verses,',len(cache),'distinct source words,',len(pages),'pages')
print('Selected rule anchors:',dict(counts))
print('Glyph JSON size',sum(p.stat().st_size for p in out.glob('*.json')))
