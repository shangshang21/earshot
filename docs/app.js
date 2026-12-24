const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)], root = document.documentElement, TAU = Math.PI * 2;
const FAM = { keys: ['键盘', 'Keys'], mallets: ['敲出音高的', 'Mallets'], plucked: ['拨弦', 'Plucked'], bowed: ['弓弦', 'Bowed'], winds: ['吹管', 'Winds'], drums: ['鼓和敲打', 'Drums'] };
let L = localStorage.getItem('lang') || (navigator.language.startsWith('zh') ? 'zh-CN' : 'en'), D = [], P = {}, E = {}, SC = [], fam = '', cur = null, au = new Audio(), raf = 0;
const zh = () => L === 'zh-CN', T = (a, b) => zh() ? a : b, col = (f) => getComputedStyle(root).getPropertyValue('--' + f).trim(), N12 = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B'], nn = (p) => N12[p % 12] + (Math.floor(p / 12) - 1);
function fit(c) { const r = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1), w = Math.round(r.width * d), h = Math.round(r.height * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h } const g = c.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, w, h); return [g, w, h, d] }
// 声纹画成弧：里圈低、外圈高，粗细是响度。played 之前的亮，之后的淡
function rings(g, pr, cx, cy, r0, r1, a0, a1, ink, played = 1, gain = 1) {
  const n = pr.length, F = pr[0].length, st = (r1 - r0) / F, da = (a1 - a0) / n; g.strokeStyle = ink; g.lineCap = 'butt';
  for (let f = 0; f < F; f++) { const r = r0 + (f + .5) * st; let t = 0;
    while (t < n) { const v = +pr[t][f]; let u = t + 1; while (u < n && +pr[u][f] === v && (u / n < played) === (t / n < played)) u++;
      if (v > 1) { g.globalAlpha = t / n < played ? 1 : .34; g.lineWidth = Math.max(.6, st * .94 * Math.pow(v / 9, 1.25) * gain); g.beginPath(); g.arc(cx, cy, r, a0 + t * da, a0 + u * da + .002); g.stroke() } t = u } }
  g.globalAlpha = 1;
}
function tileDraw(c, s, played = 1) { const [g, w, h, d] = fit(c); if (!P[s.id] || !w) return; const big = h / d > 360; const Q = Math.PI / 2, [cx, cy, r0, r1, a0, a1] = { keys: [w * .03, h * .965, w * .13, h * (big ? .80 : .775), -Q, 0], bowed: [w * .97, h * .965, w * .13, h * (big ? .80 : .775), -2 * Q, -Q], plucked: [w * .5, h * .90, w * .07, Math.min(w * .47, h * .66), -2 * Q, 0], winds: [w * .02, h * .53, w * .08, Math.min(w * .93, h * .355), -Q, Q], mallets: [w * .5, h * .54, w * .07, Math.min(w * .45, h * .34), -Q, 3 * Q], drums: [w * .5, h * .54, w * .15, w * .72, -Q, 3 * Q] }[s.family]; rings(g, P[s.id], cx, cy, r0, r1, a0, a1, s.ink ? '#101215' : '#fff', played) }
function stop() { au.pause(); cancelAnimationFrame(raf); if (cur) { cur.end(); cur = null } }
function run(src, step, end, from = 0) { const same = cur && cur.src === src; stop(); if (same) return false; au.src = src; const me = cur = { src, end }; if (from) au.addEventListener('loadedmetadata', () => au.currentTime = from, { once: true }); au.play().catch(() => { if (cur === me) stop() });
  const k = () => { if (cur !== me) return; if (au.ended) { stop(); return } step(au.currentTime, au.duration || 1); raf = requestAnimationFrame(k) }; k(); return true }
const say = (s, c) => run(`clips/${s.id}.mp3`, (t, d) => tileDraw(c, s, t / Math.min(d, 4)), () => tileDraw(c, s, 1));
// —— 墙 ——
const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { tileDraw($('canvas', e.target), e.target._s); io.unobserve(e.target) } }), { rootMargin: '500px' });
const paint = (e, s) => { e.style.setProperty('--c', s.tone); e.style.setProperty('--k', s.ink ? '#101215' : '#fff') };
function tile(s) { const b = document.createElement('button'); b.className = 'tile'; b.dataset.f = s.family; paint(b, s); b._s = s; b.innerHTML = `<canvas></canvas><b></b><i></i>`; label(b); return b }
function label(b) { const s = b._s; $('b', b).textContent = T(s.zh, s.en); $('i', b).textContent = T(s.scene, s.scene_en) }
const recipe = (q) => q && SC.find((c) => c.zh === q || c.en.toLowerCase() === q || c.words.split(' ').includes(q) || c.words.split(' ').some((w) => w.length > 1 && q.includes(w)) || c.zh.includes(q));
function match(s, q, r) { if (fam && s.family !== fam) return false; if (!q) return true; if (r && r.cast.includes(s.id)) return true; return [s.id, s.zh, s.en, s.scene, s.scene_en].join(' ').toLowerCase().includes(q) }
function filter() {
  const q = $('#q').value.trim().toLowerCase(), W = $('#wall'), R = recipe(q), old = new Map($$('.tile', W).filter((t) => !t.hidden).map((t) => [t, t.getBoundingClientRect()])); let n = 0;
  $$('.tile', W).forEach((t) => { t.hidden = !match(t._s, q, R); const k = R ? R.cast.indexOf(t._s.id) : -1; t.style.order = R ? (k < 0 ? 99 : k) : ''; n += !t.hidden });
  const H = $('#how'); H.hidden = !R; if (R) { $('b', H).textContent = T(`${R.zh}　每分钟 ${R.bpm[0]} 到 ${R.bpm[1]} 拍`, `${R.en}, ${R.bpm[0]}–${R.bpm[1]} bpm`); $('p', H).textContent = T(R.how, R.how_en) }
  if (!matchMedia('(prefers-reduced-motion:reduce)').matches) $$('.tile', W).filter((t) => !t.hidden).slice(0, 40).forEach((t) => { const a = old.get(t), b = t.getBoundingClientRect(); if (a) t.animate([{ transform: `translate(${a.x - b.x}px,${a.y - b.y}px)` }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' }); else t.animate([{ clipPath: 'inset(100% 0 0 0)' }, { clipPath: 'inset(0)' }], { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' }); if ($('canvas', t).width < 320) requestAnimationFrame(() => tileDraw($('canvas', t), t._s)) });
  $('#count').textContent = n ? T(`${n} 件`, `${n} instrument${n > 1 ? 's' : ''}`) : T('没有直接对得上的。换个更具体的东西试试，比如“鲸”“猫”“站台”。', 'No direct match. Try something concrete, like “whale”, “cat” or “platform”.');
  $$('#sc button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.q.toLowerCase() === q)); $$('#fm button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === fam));
}
function open(s) {
  const C = $('#card'); C.innerHTML = ''; paint(C, s); const t = tile(s); t.setAttribute('aria-label', T('再听一遍', 'Play again')); C.append(t); const I = document.createElement('div'); I.id = 'info';
  const hole = new Set(s.silent_keys || []), drum = s.effects || (s.family === 'drums' && s.id !== 'timpani'), cc = s.cc ? Object.entries(s.cc).map(([a, b]) => `CC${a} ${b}`).join('，') : '';
  const kb = drum ? '' : `<div id="kb" title="${nn(s.range[0])} – ${nn(s.range[1])}">${Array.from({ length: 88 }, (_, i) => i + 21).map((k) => `<span class="${k >= s.range[0] && k <= s.range[1] ? (hole.has(k) ? 'hole' : 'on') : ''}${[1, 3, 6, 8, 10].includes(k % 12) ? ' black' : ''}"></span>`).join('')}</div>`;
  const rows = [[T('能弹', 'Range'), drum ? (s.sounding ? T('键 ', 'keys ') + s.sounding.join(' ') : s.kit ? Object.entries(s.kit).map(([a, b]) => `${a} ${zh() ? b.replace(/ [a-z].*$/i, '') : b.replace(/^[^a-z]+/i, '')}`).join(T('，', ', ')) : `${s.range[0]}–${s.range[1]}`) : `${nn(s.range[0])} – ${nn(s.range[1])}（${s.range[0]}–${s.range[1]}）${hole.size ? T('，其中 ', ', silent: ') + [...hole].map(nn).join(' ') + T(' 没有录音', '') : ''}`],
    s.tuning_cents && [T('音准偏差', 'Tuning'), `${s.tuning_cents[0]} … +${Math.max(0, s.tuning_cents[1])} ${T('音分', 'cents')}`], [T('最轻到最响', 'Dynamics'), s.dynamics_db < 3 ? T('不分轻重', 'velocity ignored') : `${s.dynamics_db} ${T('分贝', 'dB')}`], cc && [T('旋钮', 'Controls'), cc], [T('大小', 'Size'), s.mb >= 1024 ? (s.mb / 1024).toFixed(1) + ' GB' : s.mb + ' MB'], [T('来源', 'Source'), `<a href="https://github.com/${s.repo}">${s.credit}</a>`], [T('许可', 'Licence'), s.license]].filter(Boolean);
  I.innerHTML = `<button id="x" aria-label="${T('关闭', 'Close')}">×</button><h3>${T(s.scene, s.scene_en)}</h3>${s.note ? `<p>${T(s.note, s.note_en || s.note)}</p>` : ''}${kb}<dl>${rows.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl><button class="cmd">earshot get ${s.id}</button>`;
  C.append(I); $('#x').onclick = () => $('#dlg').close(); t.onclick = () => say(s, $('canvas', t)); cmds(I); $('#dlg').showModal(); $('#dlg').scrollTop = 0; requestAnimationFrame(() => { tileDraw($('canvas', t), s); stop(); say(s, $('canvas', t)) });
}
function cmds(e = document) { $$('.cmd', e).forEach((b) => { if (b._c) return; b._c = b.textContent; b.append(Object.assign(document.createElement('em'), { textContent: T('复制', 'Copy') })); b.onclick = async () => { let ok = true; try { await navigator.clipboard.writeText(b._c) } catch { ok = false } const m = $('em', b); m.textContent = ok ? T('复制好了', 'Copied') : T('长按选中复制', 'Select to copy'); setTimeout(() => m.textContent = T('复制', 'Copy'), 1600) } }) }
// —— 首屏唱片 ——
let spin = Math.random(), RE = [], rec = null, look = null;
// 底、圈、输入框里的字。每次打开随机配一张唱片，不和上回重样
const LOOK = [['#cf1130', '#fff'], ['#2338d6', '#fff'], ['#0a7a52', '#fff'], ['#f2a900', '#101215'], ['#101215', '#ffc21f'], ['#ff6a3d', '#101215'], ['#f6bfcc', '#a30f36'], ['#0b3b46', '#8fe3c8'], ['#dcdfd3', '#2338d6'], ['#5b2ba6', '#ffd3ee'], ['#8fd0ea', '#0b2447'], ['#cfe34c', '#17301f'], ['#7a1f2b', '#ffd9a0'], ['#e9e2cf', '#c23a1a']];
const bags = {}, other = (n, was) => { const b = bags[n] ??= []; if (!b.length) { b.push(...Array(n).keys()); for (let i = n - 1; i; i--) { const j = Math.floor(Math.random() * (i + 1)); [b[i], b[j]] = [b[j], b[i]] } if (b[n - 1] === was) b.reverse() } return b.pop() };      // 洗一副牌，发完再洗
function dress(first) {
  let was = {}; try { was = JSON.parse(localStorage.getItem('record') || '{}') } catch {} const r = other(RE.length, first ? was.r : RE.indexOf(rec)), k = other(LOOK.length, first ? was.k : LOOK.indexOf(look)); stop(); rec = RE[r]; look = LOOK[k]; localStorage.setItem('record', JSON.stringify({ r, k }));
  root.style.setProperty('--bg', look[0]); root.style.setProperty('--fg', look[1]); const dark = (c) => { const n = parseInt(c.slice(1).replace(/^(.)(.)(.)$/, '$1$1$2$2$3$3'), 16); return ((n >> 16) * .3 + (n >> 8 & 255) * .59 + (n & 255) * .11) }; root.style.setProperty('--bg-ink', dark(look[0]) < 130 && look[0] !== '#101215' ? look[0] : dark(look[1]) < 130 && look[1] !== '#101215' ? look[1] : '#cf1130'); named(); disc(-1);
}
function named() { if (!rec) return; $('#rn').textContent = T(`放一段《${rec.zh}》`, `Play “${rec.en}”`); $('#tm').textContent = mm(rec.seconds) }
function disc(p) { const [g, w, h] = fit($('#disc')); if (!rec) return; const c = w / 2, a = -Math.PI * .75 - (p < 0 ? spin : p * TAU); g.save(); rings(g, rec.print, c, c, w * .085, w * .492, a, a + TAU, look[1], p < 0 ? 1 : p + .0001, 1.05); g.fillStyle = look[1]; g.beginPath(); g.arc(c, c, w * .012, 0, TAU); g.fill(); if (p >= 0) { g.strokeStyle = look[0] === '#101215' ? '#fff' : '#101215'; g.lineWidth = w * .0035; const q = -Math.PI * .75; g.beginPath(); g.moveTo(c + Math.cos(q) * w * .05, c + Math.sin(q) * w * .05); g.lineTo(c + Math.cos(q) * w * .5, c + Math.sin(q) * w * .5); g.stroke() } g.restore() }
const mm = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
function heroPlay() { const on = run(`clips/_${rec.id}.mp3`, (t, d) => { disc(t / d); $('#tm').textContent = mm(t) }, () => { $('#pi').setAttribute('d', 'M3 1l13 8-13 8z'); named(); disc(-1) }); if (on) $('#pi').setAttribute('d', 'M2 1h5v16H2zM11 1h5v16h-5z') }
// —— 耳朵 ——
let mix = 'good', at = 0;
function roll(p = -1) {
  const [g, w, h, d] = fit($('#roll')), R = E[mix]; if (!R) return; const s = R.seconds, lo = 24, hi = 84, top = 30 * d, bot = h - 74 * d, X = (t) => t / s * w, Y = (n) => bot - (n - lo) / (hi - lo) * (bot - top), rh = (bot - top) / (hi - lo);
  g.font = `600 ${13 * d}px "Helvetica Neue",sans-serif`; R.chords.forEach(([t, c], i) => { g.fillStyle = i % 2 ? 'rgba(255,255,255,.045)' : 'rgba(255,255,255,.0)'; g.fillRect(X(t), 0, X(R.chords[i + 1]?.[0] ?? s) - X(t), bot); g.fillStyle = '#fff'; g.fillText(c.replace('#', '♯'), X(t) + 5 * d, 17 * d) });
  for (let n = lo; n <= hi; n += 12) { g.fillStyle = 'rgba(255,255,255,.2)'; g.fillRect(0, Y(n), w, d) }
  for (const [t, n, l, v] of R.notes) { const live = p >= t && p < t + l; g.fillStyle = n < 52 ? '#6f86ff' : n >= 64 ? '#ff4a63' : '#c9cdc6'; g.globalAlpha = live ? 1 : p < 0 ? .3 + .7 * v : p > t ? .95 * (.35 + .65 * v) : .28; const k = live ? rh * .5 : 0; g.fillRect(X(t), Y(n) - rh - k / 2, Math.max(2 * d, X(l) - d), rh * .86 + k) } g.globalAlpha = 1;
  R.loudness.forEach((v, i) => { const bh = Math.max(d, (v + 60) / 48 * 56 * d); g.fillStyle = p >= i ? '#fff' : 'rgba(255,255,255,.34)'; g.fillRect(X(i) + d, h - bh, X(1) - 2 * d, bh) });
  if (p >= 0) { g.fillStyle = '#ffb81f'; g.fillRect(X(p) - d, 0, 2.5 * d, h) }
}
function ear() { $$('.sw button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.m === mix)); const o = $('#out'); o.textContent = ''; (E[mix]?.report || '').split('\n').forEach((l) => { const s = document.createElement('span'); s.textContent = l + '\n'; if (l.startsWith('⚠')) s.className = 'w'; o.append(s) }); roll() }
const earPlay = (from = 0) => run(`clips/_${mix}.mp3`, (t) => { at = t; roll(t) }, () => roll(), from);
// —— 坑 ——
const PIT = [
  ['低音在你眼里很小声，在别人耳朵里只剩它', '音量数字不管人耳的灵敏度。按人耳算，贝斯要比旋律低 12 分贝上下。第一次配乐就栽在这儿：旋律写了六十多个音，听的人说“好像只有一个键”。', 'The bass looks quiet to you and is all anyone hears', 'Raw levels ignore how ears work. A-weighted, keep the bass about 12 dB under the tune. Our first score had sixty melody notes; the listener said it sounded like one key.'],
  ['标的音高和响的音高，可能差八度', '低音提琴按记谱法标，高八度；二胡反过来，低八度。目录里的音域都是弹过、量过的真实音高。', 'The label and the sound can be an octave apart', 'Upright bass is mapped an octave high, the erhu an octave low. Ranges in this catalogue were played and measured.'],
  ['标着能弹的键，有的根本没声音', '中音萨克斯最低那五个键是哑的，吉他高处也缺两个。写进去不会报错，只会少几个音。这里超出就报错。', 'Some mapped keys are silent', 'The alto sax is mute on its lowest five mapped keys. Nothing complains, notes just vanish. Here you get an error instead.'],
  ['便宜的琴声，多半是轻重没分开', '同一个录音调大调小，不等于弹重弹轻。重的那一下音色也变亮。挑有多层力度的音源，质感立刻不一样。', 'Cheap piano usually means one velocity layer', 'Turning a recording up is not the same as playing harder; a hard hit is also brighter. Pick sources with many velocity layers.'],
  ['别压缩，别加失真', '真录音自带起伏。习惯性地压一压、加点饱和，等于拿砂纸蹭真琴。只抬总响度，冒尖的地方轻轻按住就够。', 'Do not squash it', 'Real recordings already breathe. Compression and saturation sand that off. Raise the overall level, catch the peaks, stop there.'],
  ['吹的和拉的，不能像弹琴那样写', '一句的头一个音从下面滑上来，挨着的音连着吹，长音先稳住三分之一秒再起颤音。这几件事不做，萨克斯就是电子琴。', 'Winds and strings are not keyboards', 'Scoop into the first note, slur neighbours, hold a long note steady for a third of a second before vibrato. Skip these and a sax becomes a toy organ.'],
  ['人不会踩得那么准', '旋律比拍子拖二三十毫秒，和弦的几个手指前后差十来毫秒，左手比右手轻。太齐的音乐，听的人说不出哪儿不对，就是不想再听。', 'Nobody plays that exactly', 'Let the tune lag 20 to 30 ms, spread chord notes by about 10 ms, keep the left hand lighter. Perfect grids feel wrong before anyone can say why.'],
  ['先看清画面是哪儿的', '给一部浮世绘短片配乐，差点用了二胡。好听，但是串门了。没有合适的乐器时，找发声方式相近的，别找名气相近的。', 'Check where the picture comes from', 'We nearly scored a ukiyo-e short with an erhu. Lovely, and wrong. When the right instrument is missing, choose one that makes sound the same way.'],
  ['空着，也是写音乐', '画面里最重要的那两秒，让所有人停手，只留一个长音，比再加三件乐器管用。', 'Leaving space is writing', 'For the two seconds that matter most, have everyone stop and leave one long note. It beats adding three more instruments.'],
  ['听写工具会听错，看比例', '很轻的音会漏，泛音会被听成高八度，快的地方会糊。别抠单个音，看“旋律听见几成”和两种混音之间的差别。', 'The ear makes mistakes too', 'It misses very soft notes, hears overtones as octaves, and blurs fast runs. Read percentages and compare mixes; do not argue with single notes.']];
function lang() {
  root.lang = L; document.title = T('earshot：一箱真乐器，一只耳朵', 'earshot: real instruments and an ear for models'); $('#q').placeholder = T('一个场景', 'a scene'); $$('.tile').forEach(label); $$('.n').forEach((e) => e.textContent = D.length); $$('.cmd em').forEach((m) => m.textContent = T('复制', 'Copy'));
  $('#sc').innerHTML = SC.map((s) => `<button data-q="${T(s.zh, s.en)}">${T(s.zh, s.en)}</button>`).join(''); $('#fm').innerHTML = Object.entries(FAM).map(([k, v]) => `<button data-f="${k}" style="--c:${`var(--${k})`}">${T(...v)}</button>`).join('');
  $('#pl').innerHTML = PIT.map((p) => `<li><h3>${T(p[0], p[2])}</h3><p>${T(p[1], p[3])}</p></li>`).join('');
  const C = {}; D.forEach((s) => (C[s.credit] ??= { s, n: 0 }).n++); $('#cr').innerHTML = Object.values(C).map(({ s, n }) => `<li><a href="https://github.com/${s.repo}">${s.credit}</a>　${s.license}　${T(`${n} 件`, `${n}`)}</li>`).join(''); filter(); ear(); named();
}
Promise.all(['data.json', 'prints.json', 'ear.json', 'scenes.json', 'records.json'].map((f) => fetch(f).then((r) => r.json()))).then(([d, p, e, sc, re]) => {
  SC = sc; D = d; P = p; E = e; RE = re; const W = $('#wall'); D.forEach((s) => { const t = tile(s); t.onclick = () => open(s); W.append(t); io.observe(t) }); cmds(); lang(); dress(true);
  $('#q').oninput = filter; $('#sc').onclick = (ev) => { const b = ev.target.closest('button'); if (!b) return; $('#q').value = $('#q').value === b.dataset.q ? '' : b.dataset.q; filter() }; $('#fm').onclick = (ev) => { const b = ev.target.closest('button'); if (!b) return; fam = fam === b.dataset.f ? '' : b.dataset.f; filter() };
  $('#play').onclick = $('#disc').onclick = heroPlay; $('#next').onclick = () => { const on = cur; dress(); if (on) heroPlay() }; $$('.sw button').forEach((b) => b.onclick = () => { const was = cur && cur.src.includes('/_'), t = was ? au.currentTime : 0; stop(); mix = b.dataset.m; ear(); earPlay(t) }); $('#roll').onclick = (ev) => { const r = ev.currentTarget.getBoundingClientRect(), t = (ev.clientX - r.left) / r.width * E[mix].seconds; stop(); earPlay(t) };
  let vis = true; new IntersectionObserver((x) => vis = x[0].isIntersecting).observe($('#hero')); if (!matchMedia('(prefers-reduced-motion:reduce)').matches) { let l = 0; (function k(n) { requestAnimationFrame(k); if (!vis || document.hidden || (cur && rec && cur.src === `clips/_${rec.id}.mp3`) || n - l < 32) return; spin += Math.min(80, n - l) / 1000 * .05; l = n; disc(-1) })(0) }
  let rz; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { disc(-1); roll(); $$('.tile').forEach((t) => !t.hidden && $('canvas', t).width > 320 && tileDraw($('canvas', t), t._s)) }, 150) });
});
$('#lang').onclick = () => { L = zh() ? 'en' : 'zh-CN'; localStorage.setItem('lang', L); $('#q').value = ''; lang() }; $('#dlg').addEventListener('close', stop); $('#dlg').onclick = (e) => { if (e.target === $('#dlg')) $('#dlg').close() };
