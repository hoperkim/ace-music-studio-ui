let presetRefs=null;
function mountPresetBar(){
 const form=document.querySelector('#form'), cap=form?.querySelector('[name=caption]'), tools=document.querySelector('#compose-tools');
 if(!cap||!tools||document.querySelector('#os-presets'))return;
 const css=document.createElement('style');css.textContent=`
 :root{--dim:#afb3bd;--line:#35383f}
 #os-info{border-left:3px solid #f3ad61;padding:3px 10px;margin:0 0 14px;font-size:13px;line-height:1.55;overflow-wrap:anywhere}
 #os-info b{color:#ffc283} #os-info small{display:block;color:#b8bec9;font-size:12px}
 #os-presets{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 6px}
 #os-presets button,#os-bank button{font-size:13px;border-radius:8px;min-height:32px;height:auto;padding:7px 11px;white-space:normal}
 #os-presets .os-primary,#os-bank .os-primary{background:#ffc383;color:#231708;font-weight:750}
 #os-bank{border:1px solid #47484d;width:min(900px,96vw);padding:0;background:#17181b;color:#f5f3ed;border-radius:18px;max-height:90dvh}
 #os-bank::backdrop{background:#000b}
 #os-bank[open]{display:flex;flex-direction:column}
 #os-bank header,#os-bank footer,.os-search{padding:14px 20px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
 #os-bank header{border-bottom:1px solid #393a40} #os-bank header strong{font-size:19px;flex:1}
 #os-bank input[type=search]{width:auto;flex:1 1 200px;min-width:140px;background:#0e0f10;color:white;height:38px;padding:8px 12px}
 #os-bank select{width:auto;flex:0 0 auto;background:#26282d;height:38px;padding:5px 10px}
 .os-body{display:grid;grid-template-columns:168px 1fr;min-height:0;height:44vh}
 #os-groups,#os-rows{overflow:auto;padding:0 10px 12px;display:flex;flex-direction:column;gap:3px}
 #os-bank .os-body button{flex:none;display:flex;align-items:center;gap:8px;text-align:left;background:transparent;border:1px solid transparent;justify-content:space-between}
 #os-bank .os-body button:hover{background:#2c2d31}
 #os-bank button[aria-pressed=true]{background:#392e20;color:#ffce93;border-color:#755333}
 #os-rows button span{flex:1} #os-rows button small{font-size:12px;color:#b3baca;font-variant-numeric:tabular-nums}
 #os-bank footer{border-top:1px solid #393a40;background:#1e2024}
 #os-description{width:100%;font-size:14px;line-height:1.5;max-height:110px;overflow:auto;color:#dddee2}
 #os-bank footer label{margin-right:auto;display:flex;align-items:center;gap:8px;font-size:13px}
 #os-bank button:disabled{opacity:.4}
 @media(max-width:680px){.os-body{grid-template-columns:1fr;grid-template-rows:auto 1fr}#os-groups{flex-direction:row} #os-bank footer,.os-search,#os-bank header{padding:9px} #os-rows small:first-of-type{display:none}}
 @media(max-width:1200px){header.top{flex-wrap:wrap;gap:6px}header.top .top-right{flex-wrap:wrap;max-width:100%;gap:6px}}
 `;document.head.append(css);
 const info=document.createElement('div');info.id='os-info'; tools.after(info);
 const bar=document.createElement('div');bar.id='os-presets';bar.innerHTML='<button type="button" class="os-primary"></button><button type="button" hidden></button>';cap.closest('label').before(bar);
 const [open,undo]=bar.children;
 const dlg=document.createElement('dialog');dlg.id='os-bank';dlg.setAttribute('aria-labelledby','os-heading');
 dlg.innerHTML='<header><strong id="os-heading"></strong><button aria-label="닫기">✕</button></header><div class="os-search"><input type="search"><select></select><button id="os-star"></button></div><div class="os-body"><div id="os-groups"></div><div id="os-rows"></div></div><footer><div id="os-description"></div><label><input type="checkbox" checked><span></span></label><button id="os-append"></button><button class="os-primary"></button></footer>';
 document.body.append(dlg);
 const q=s=>dlg.querySelector(s),search=q('input'),speed=q('select'),star=q('#os-star'),groups=q('#os-groups'),rows=q('#os-rows'),desc=q('#os-description'),add=q('#os-append'),apply=q('.os-primary'),inst=q('[type=checkbox]');
 const lang=(a,b)=>detectKo()?a:b;
 let cat='',pick=null,fav=false,prior=null,after='',data={},current='';
 let likes=new Set();try{likes=new Set(JSON.parse(localStorage.getItem('ace-studio-likes')||'[]'))}catch{}
 const names=['Studio','Ochawon','Film','Jazz','Korean','Pop','Rock','Hip-hop','Electronic','Classical','Soul','World','Ambient'];
 const list=PRESETS.map(p=>({...p,group:'기존',bpm:+p.caption.match(/(\d+) BPM/)[1]}));
 let group='';
 for(const line of `오차원
종이극장|Paper theatre|66|dry pizzicato double bass, bassoon replies, muted wooden clicks, sly four-note question with a full bar of silence
불편한 활자|Crooked type|84|prepared upright, col legno viola, crooked clock pulse, sudden rests and a deadpan cadence
심야의 질문|Midnight question|62|felt grand, bowed bass harmonics, long unresolved sixths, close room
기계의 농담|Mechanical wit|96|bass clarinet, plucked cello, detuned spinet, dry offbeat answers in short groups of three
전단지 왈츠|Flyer waltz|105|small accordion, upright bass and wire brushes, faded street waltz in 3/4
무중력 서재|Weightless library|58|glass harmonica, muted vibraphone and sustained viola, slow weightless phrases
영화 · 다큐
필름 누아르|Film noir|72|muted trumpet and low tenor sax in a smoke-dark minor blues, sparse cymbal swells
추적 보도|Investigative documentary|112|muted cello ostinato over low piano octaves, restrained tension, no trailer hits
자연의 시간|Natural history|80|flowing harp arpeggios, pastoral oboe, strings opening into a luminous major ninth
실내 스릴러|Chamber thriller|92|sul ponticello tremolo, whispering bow noise, alternating low seconds and sudden silence
무성영화 추격|Silent cinema chase|136|honky-tonk piano, staccato reeds, brisk ragtime with comic stop-time
우주 서사|Orbital score|68|descending horn choir, slow contrabass swell, distant high string cluster resolving to a fifth
재즈 · 스윙
집시 재즈|Gypsy swing|168|acoustic lead guitar, la pompe rhythm, agile violin answers, bright two-beat bass
쿨 재즈|Cool jazz|104|flugelhorn, soft ride cymbal, walking bass and rootless piano voicings
비밥|Bebop|196|alto and trumpet in tight unison, fast chromatic runs, sharp ride accents
모달 재즈|Modal jazz|114|quartal piano over a Dorian bass vamp, tenor sax with long rests
빅밴드|Big band swing|148|tight brass punches, reeds in close harmony, four to the floor guitar, shout chorus
재즈 퓨전|Jazz fusion|126|syncopated fretless bass, electric piano, unison guitar lines in shifting accents
한국 · 전통
산조|Sanjo|72|Korean gayageum with expressive bends and sparse janggu, slowly intensifying rhythmic cycles
대금 여백|Daegeum solo|54|breathy daegeum flute, isolated low drum strokes, long spaces between ornaments
사물놀이|Samulnori|134|janggu and buk interlock, alternating jing resonance and sharp small gong replies
해금 실내악|Haegeum chamber|76|expressive haegeum with softly bowed cello, slow Korean pentatonic melody
국악 재즈|Korean jazz|96|geomungo bass riff, brush kit, daegeum and piano trading short phrases
민요 일렉트로|Korean folktronica|116|gutgeori-inspired lilt, plucked gayageum fragments, warm sub pulse
팝 · 가요
한국 발라드|Korean ballad|70|close piano, acoustic guitar, restrained verses opening to soaring strings
레트로 가요|Retro Korean pop|98|late 1980s chorus guitar, round synth bass, warm electric piano
트로트|Trot|128|bright two-beat rhythm, accordion turns, short brass replies and bending melody
드림팝|Dream pop|90|reverb guitar layers, soft backbeat, drifting ethereal harmonies
신스팝|Synth pop|118|round sequenced bass, luminous poly synth chords, tight electronic snare
댄스 팝|Dance pop|124|staccato piano hook, clean kick, syncopated bass, bright chorus lift
록 · 밴드
포스트 록|Post rock|88|delayed guitar harmonics over a single bass note, patient crescendo
슈게이즈|Shoegaze|102|blurred fuzz guitar, gliding pitch bends, buried drums, enveloping chords
서프 록|Surf rock|158|spring reverb tremolo picking, rolling floor toms, minor guitar riff
펑크 록|Punk rock|182|raw short power chords, rapid downstrokes, punchy snare fills
프로그레시브|Progressive rock|119|7/8 organ riff, agile electric bass, shifting guitar counterpoint
헤비 메탈|Heavy metal|146|palm-muted twin guitar gallop, double kick, harmonized lead hook
힙합 · 비트
붐뱁|Boom bap|88|dusty break drums, chopped minor piano, swung hats and a deep kick
재지 힙합|Jazz rap beat|92|muted horn fragments, lazy upright bass, warm sampled drums
트랩|Trap|142|tuned 808 glides, triplet hats, cold sparse bells, half-time snare
트립합|Trip hop|76|slow broken drums, dub bass, distant cinematic strings, smoky tape saturation
드릴|Drill|140|sliding sub bass, clipped syncopated kicks, tense plucked strings
실험 비트|Abstract beats|83|asymmetric cut-up drums, rubbery bass, detuned toy piano, changing loop lengths
전자 · 클럽
딥 하우스|Deep house|122|soft four-on-floor kick, offbeat hats, filtered minor ninth stabs
디트로이트 테크노|Detroit techno|132|rolling machine groove, metallic percussion and soulful analog chords
드럼 앤 베이스|Liquid drum and bass|174|flowing sub bass under crisp broken beats and floating pads
UK 개러지|UK garage|132|shuffled two-step kick pattern, clipped organ, bouncing bass
프렌치 하우스|French house|124|filtered disco guitar loops, pumping bass, handclap backbeat
애시드|Acid techno|138|resonant squelching bass sequence, dry kick and evolving filter sweeps
클래식 · 실내악
바로크|Baroque|108|harpsichord continuo, imitative two violin lines, cello sequences
현악 사중주|String quartet|84|interlocking inner voices, expressive viola melody, light classical phrasing
인상주의|Impressionist|64|solo piano, parallel ninth chords, whole-tone flourishes and delicate pedal
낭만주의|Romantic piano|68|rubato singing melody, rolling left hand arpeggios and warm resolution
미니멀리즘|Minimalism|112|repeating marimba and piano cells, gradual phase shifts, subtle harmonic movement
현대 무조|Atonal chamber|74|isolated bass flute, viola harmonics, angular intervals and suspended silence
소울 · 펑크
네오 소울|Neo soul|78|late pocket drums, Rhodes extensions, mellow bass slides
모타운|Motown soul|116|melodic electric bass, tambourine backbeat, bright horn responses
펑크 그루브|Funk|106|muted sixteenth guitar, clavinet, syncopated bass and tight brass
디스코|Disco|120|octave bass, sweeping strings, open hi-hats and clipped rhythm guitar
델타 블루스|Delta blues|82|fingerpicked resonator guitar, bottleneck slides, uneven foot taps
가스펠 소울|Gospel soul|76|Hammond organ swells, rolling 6/8 piano, handclaps and warm cadences
월드 · 어쿠스틱
보사노바|Bossa nova|126|nylon guitar syncopation, soft cross stick, airy flute in major sevenths
탱고|Tango|118|bandoneon and sharp violin accents, dramatic pauses over marcato bass
플라멩코|Flamenco|114|nylon rasgueado, palmas, cajon accents, tense Phrygian cadences
집시 왈츠|Musette waltz|144|Parisian musette accordion and acoustic guitar, lilting three-beat swing
켈틱 포크|Celtic folk|108|fiddle and wooden whistle, acoustic guitar and bodhran in a 6/8 jig
아프로비트|Afrobeat|109|interlocking highlife guitars, polyrhythmic percussion, horn ostinato
앰비언트 · 실험
테이프 루프|Tape loop|60|decaying piano fragments, slow wow and flutter, uneven looping
수중 드론|Underwater drone|48|slow filtered drones, submerged bells and deep resonant overtones
글리치|Glitch|106|micro-edited clicks, fractured digital chords, wide suspended pauses
뮤지크 콩크레트|Musique concrete|72|paper rustles, mechanical typewriter rhythms and pitched ceramic resonances
뉴에이지|New age|74|soft piano patterns and airy flute, gentle diatonic waves
다크 앰비언트|Dark ambient|52|low bowed metal, distant bass clarinet air, uneasy slowly changing drones`.split('\n')){
   if(!line.includes('|')){group=line;continue}
   const [ko,en,bpm,tone]=line.split('|');list.push({ko,en,bpm:+bpm,group,caption:en+', '+tone+', '+bpm+' BPM'});
 }
 const cats=[...new Set(list.map(p=>p.group))];
 const title=p=>lang(p.ko,p.en);
 function model(){
   const kind=document.querySelector('#create-tasks [aria-pressed=true]')?.dataset.task||'music';
   bar.hidden=kind!=='music'||form.dataset.task==='sfx'||form.dataset.task==='tts';
   info.hidden=tools.hidden;
   const hints={flash:['가사·연주곡 · ABC 악보 편집 · 커버','Lyrics, instrumental, ABC score and covers'],yue2:['멜로디·코드 기반 편곡 · 전체 곡 생성','Melody and chords, full song'], 'ace-step-1.0':['텍스트 기반 작곡 · 커버 미지원','Text to music, no cover'], 'ace-step-1.5':['텍스트 작곡 · 오디오 참조 커버','Text and audio reference'],audiocpp:['모델에 따라 지원 작업이 달라집니다','Capabilities depend on model']};
   const m=document.querySelector('#generation-model'),n=m&&!m.hidden?m.textContent:'';
   const state={ready:['준비 완료','Ready'],warming:['모델 준비 중','Warming up'],failed:['로딩 실패','Failed'],sleeping:['대기','Sleeping']}[data.readiness]||['상태 확인 중','Checking'];
   const line=[n||lang('실행 엔진','Engine'),lang(...state),data.lm_precision||data.flash_precision,(data.lm_backend||'').replace('vllm','vLLM')].filter(Boolean).join('  ·  ');
   const hint=lang(...(hints[data.model||((data.readiness==='ready')?'flash':'')]||['준비가 끝나면 지원 기능이 표시됩니다','Features appear when ready']));
   if(current===line+hint)return;current=line+hint;
   info.replaceChildren();const a=document.createElement('b'),b=document.createElement('small');a.textContent=line;b.textContent=hint;info.append(a,b)
 }
 async function sync(){try{const r=await fetch('/api/info',{cache:'no-store'});if(r.ok)data=await r.json()}catch{data={}}model()}
 new MutationObserver(model).observe(document.querySelector('#create-tasks'),{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
 sync();setInterval(()=>{if(!document.hidden)sync()},4000);
 function promptFor(p){return inst.checked?p.caption.replace(/,?\s*instrumental$/i,'').replace('clear expressive lead vocal','melodic lead guitar')+', instrumental, no vocals':p.caption.replace(/,?\s*instrumental$/i,'')}
 function preview(){desc.textContent=pick?promptFor(pick):lang('일치하는 스타일이 없습니다','No matches');add.disabled=apply.disabled=!pick;star.disabled=!pick;star.textContent=(likes.has(pick?.en)?'★ ':'☆ ')+lang('즐겨찾기','Favorite')}
 function render(){
  const keep=groups.scrollTop;
  groups.replaceChildren();rows.replaceChildren();
  for(const k of ['', '*',...cats]){
   const b=document.createElement('button');b.textContent=k==='*'?'★ '+likes.size:k?lang(k,names[cats.indexOf(k)]):lang('전체','All')+' '+list.length;
   b.setAttribute('aria-pressed',cat===k);b.onclick=()=>{cat=k;rows.scrollTop=0;render()};groups.append(b)
  }
  groups.scrollTop=keep;
  const terms={'피아노':'piano','기타':'guitar','베이스':'bass','바순':'bassoon','첼로':'cello','현악':'string','드럼':'drum','피치카토':'pizzicato','색소폰':'sax','플루트':'flute','하프':'harp','바이올린':'violin','오르간':'organ','트럼펫':'trumpet','어두운':'dark','따뜻한':'warm','가야금':'gayageum','신스':'synth'};
  const keyword=search.value.trim().toLowerCase();
  const subset=list.filter(p=>(!cat||(cat==='*'?likes.has(p.en):cat===p.group))&&[true,p.bpm<85,p.bpm>=85&&p.bpm<120,p.bpm>=120][speed.selectedIndex]&&[keyword,terms[keyword]].some(t=>t!==undefined&&[p.ko,p.en,p.group,p.caption].join(' ').toLowerCase().includes(t)));
  if(!subset.includes(pick))pick=subset[0];
  for(const p of subset){
   const b=document.createElement('button');b.setAttribute('aria-pressed',p===pick);
   const t=document.createElement('span'),g=document.createElement('small'),s=document.createElement('small');t.textContent=(likes.has(p.en)?'★ ':'')+title(p);g.textContent=lang(p.group,names[cats.indexOf(p.group)]);s.textContent=p.bpm+' BPM';b.append(t,g,s);
   b.onclick=()=>{pick=p;for(const x of rows.children)x.setAttribute('aria-pressed',x===b);preview()};rows.append(b)
  }preview()
 }
 function labels(){
  open.textContent=lang('스타일 찾기','Styles')+'  ·  '+list.length;undo.textContent=lang('적용 취소','Undo');
  q('strong').textContent=lang('스타일 프리셋','Style presets');search.placeholder=lang('장르·악기·분위기 검색','Search styles and instruments');
  search.setAttribute('aria-label',search.placeholder);speed.setAttribute('aria-label',lang('빠르기','Tempo'));const pos=speed.selectedIndex;speed.replaceChildren(...[lang('모든 빠르기','Any tempo'),'< 85 BPM','85–119 BPM','120+ BPM'].map(s=>new Option(s)));speed.selectedIndex=Math.max(0,pos);
  q('label span').textContent=lang('연주곡 지시 추가','Instrumental');apply.textContent=lang('설명 교체','Replace');add.textContent=lang('뒤에 추가','Append');model();render()
 }
 presetRefs={refresh:labels};labels();
 open.onclick=()=>{inst.checked=!form.querySelector('[name=lyrics]')?.value.trim();render();dlg.showModal();search.focus()};
 q('header button').onclick=()=>dlg.close();search.oninput=speed.onchange=render;inst.onchange=preview;
 star.onclick=()=>{if(likes.has(pick.en))likes.delete(pick.en);else likes.add(pick.en);try{localStorage.setItem('ace-studio-likes',JSON.stringify([...likes]))}catch{}render()};
 function write(v){cap.value=v;cap.dispatchEvent(new Event('input',{bubbles:true}));cap.dispatchEvent(new Event('change',{bubbles:true}))}
 function use(append){prior=cap.value;after=(append&&prior.trim()?prior.trimEnd()+'\n':'')+promptFor(pick);write(after);undo.hidden=false;dlg.close();cap.focus()}
 apply.onclick=()=>use(false);add.onclick=()=>use(true);undo.onclick=()=>{if(cap.value===after)write(prior);undo.hidden=true};cap.addEventListener('input',()=>{if(cap.value!==after)undo.hidden=true});
}
