"""手写的那一半目录：每件乐器从哪来、什么许可、适合什么场景、踩过什么坑。另一半（音域、音准、轻重）由 measure.py 弹一遍量出来。
The hand-written half of the catalogue. The measured half (range, tuning, dynamics) comes from measure.py."""
import json, pathlib
V = ('sgossner/VCSL', 'sfz', 'CC0-1.0', 'Versilian Studios — VCSL'); O = ('sgossner/VSCO-2-CE', 'SFZ', 'CC0-1.0', 'Versilian Studios — VSCO 2 CE')
I = lambda r, lic, who: ('sfzinstruments/' + r, '', lic, who)
CZ, CC_, SI, MS, EA, FA, RA = 'Chordophones/Zithers/', 'Chordophones/Composite Chordophones/', 'Idiophones/Struck Idiophones/', 'Membranophones/Struck Membranophones/', 'Aerophones/Edge-blown Aerophones/', 'Aerophones/Free Aerophones/', 'Aerophones/Reed Aerophones/'
S = []
def add(id, zh, en, fam, src, sfz, dirs, scene, scene_en, note='', note_en='', **k): S.append(dict(id=id, zh=zh, en=en, family=fam, repo=src[0], ref=src[1], license=src[2], credit=src[3], sfz=sfz, folders=[dirs] if isinstance(dirs, str) else dirs, scene=scene, scene_en=scene_en, note=note, note_en=note_en, **k))
# —— 键盘 ——
add('piano', '三角钢琴', 'Grand piano', 'keys', I('SalamanderGrandPiano', 'CC-BY-3.0', 'Alexander Holm — Salamander Grand Piano V3'), 'Salamander Grand Piano V3.sfz', '', '什么都行；慢的、近的、说心里话的时候最好', 'anything; best when slow, close and private',
    '一台 Yamaha C5，十六层力度，每隔小三度录一个键。左手一重就把旋律埋了：伴奏的力度压到旋律的六成。慢的段落踩踏板，换和弦时抬一下马上再踩。', 'Yamaha C5, 16 velocity layers, sampled every minor third. A loud left hand buries the tune: keep accompaniment near 60% of melody velocity. Re-take the pedal at every chord change.', cc={'64': 'sustain pedal'})
add('upright-piano', '立式钢琴', 'Upright piano', 'keys', V, CZ + 'Upright Piano, Knight.sfz', CZ + 'Upright Piano, Knight', '老房子、琴房、有点走音的回忆', 'old house, practice room, slightly worn memory')
add('rhodes', '电钢琴', 'Rhodes electric piano', 'keys', I('jlearman.jRhodes3d', 'CC-BY-4.0', 'Jeff Learman — jRhodes3d'), 'jRhodes3d-st.sfz', '', '夜里的城市、雨、下班以后', 'city at night, rain, after work',
    '1977 年的 Fender Rhodes Mark I。干声太老实，左右声道以每秒 4.6 次来回晃两成，味道就对了。九和弦、十三和弦里省掉根音，交给贝斯。', '1977 Rhodes Mark I. Dry it sounds plain: pan it left-right about 20% at 4.6 Hz. Leave chord roots to the bass.', cc={'64': 'sustain pedal'})
add('harpsichord', '羽管键琴', 'Harpsichord', 'keys', V, CZ + 'Harpsichord, English - Normal.sfz', CZ + 'Harpsichord, English', '宫廷、谜题、一本正经的滑稽', 'courts, puzzles, deadpan comedy', '真琴就不分轻重，靠音的疏密和装饰音来做强弱。', 'No dynamics on the real thing either. Shape phrases with density and ornaments.')
add('organ', '管风琴', 'Pipe organ', 'keys', V, EA + 'Pipe Organ - Quiet.sfz', EA + 'Pipe Organ', '高处、空旷、比人大的东西', 'height, emptiness, things larger than people')
# —— 敲出音高的 ——
add('vibraphone', '颤音琴', 'Vibraphone', 'mallets', V, SI + 'Vibraphone - Soft Mallets.sfz', SI + 'Vibraphone', '凌晨、霓虹、水面', 'small hours, neon, water')
add('marimba', '马林巴', 'Marimba', 'mallets', V, SI + 'Marimba.sfz', SI + 'Marimba', '赶路、小动物、好奇', 'errands, small animals, curiosity')
add('xylophone', '木琴', 'Xylophone', 'mallets', V, SI + 'Xylophone - Medium Mallets.sfz', SI + 'Xylophone', '骨头、玩具、摔跤', 'bones, toys, pratfalls')
add('glockenspiel', '钟琴', 'Glockenspiel', 'mallets', V, SI + 'Glockenspiel.sfz', SI + 'Glockenspiel', '星星、雪、开盒子的一下', 'stars, snow, the moment a box opens')
add('tubular-bells', '管钟', 'Tubular bells', 'mallets', V, SI + 'Tubular Bells 1.sfz', SI + 'Tubular Bells 1', '钟楼、整点、命运', 'clock towers, the hour, fate')
add('hand-chimes', '手摇钟', 'Hand chimes', 'mallets', V, SI + 'Hand Chimes.sfz', SI + 'Hand Chimes', '清晨、祝福、干净的东西', 'early morning, blessings, clean things')
add('kalimba', '卡林巴', 'Kalimba', 'mallets', V, 'Idiophones/Plucked Idiophones/Kalimba, Kenya.sfz', 'Idiophones/Plucked Idiophones/Kalimba, Kenya', '阳台、午后、一个人发呆', 'balcony, afternoon, daydreaming')
add('mbira', '姆比拉琴', 'Mbira', 'mallets', V, 'Idiophones/Plucked Idiophones/Mbira dzaVadzimu Nyamaropa, Zimbabwe, Low B.sfz', 'Idiophones/Plucked Idiophones/Mbira dzaVadzimu Nyamaropa, Zimbabwe, Low B', '循环、走不完的路、祖先', 'loops, endless roads, ancestors')
add('balafon', '巴拉风', 'Balafon', 'mallets', V, SI + 'Balafon - Traditional Mallet.sfz', SI + 'Balafon', '集市、热、尘土', 'markets, heat, dust')
add('wine-glasses', '酒杯琴', 'Wine glasses', 'mallets', V, 'Idiophones/Friction Idiophones/Wine Glasses - Slow.sfz', 'Idiophones/Friction Idiophones/Wine Glasses', '失重、梦、冰面', 'weightlessness, dreams, ice')
# —— 拨弦 ——
add('guitar', '电吉他（干净音色）', 'Clean guitar', 'plucked', I('karoryfer.emilyguitar', 'CC0-1.0', 'Karoryfer Samples — Emilyguitar'), 'emily_clean.sfz', '', '公路、傍晚、老朋友', 'open road, dusk, old friends')
add('banjo', '班卓琴（闷音）', 'Banjo (muted)', 'plucked', I('ganjo', 'CC0-1.0', 'itsclipping — ganjo'), 'ganjo.sfz', '', '叠在别的弦上，借它蒙皮的那一下脆劲', 'layer it under another string for the snap of the skin',
    '录的是闷着弦弹的，0.2 秒就没声了，唱不了旋律。拿来当拨片声、当节奏都好。', 'Recorded damped: gone in 0.2 s, so it cannot carry a tune. Great as a pick-attack layer or rhythm.')
add('concert-harp', '竖琴', 'Concert harp', 'plucked', V, CC_ + 'Concert Harp.sfz', CC_ + 'Concert Harp', '水、转场、往事', 'water, transitions, the past')
add('folk-harp', '民间竖琴', 'Folk harp', 'plucked', V, CC_ + 'Folk Harp.sfz', CC_ + 'Folk Harp', '炉火、故事开头', 'fireside, once upon a time')
add('strumstick', '三弦扫弦琴', 'Strumstick', 'plucked', V, CC_ + 'Strumstick.sfz', CC_ + 'Strumstick', '乡下、散步、轻松', 'countryside, strolling')
add('dan-tranh', '筝（越南十六弦）', 'Đàn tranh (zither)', 'plucked', V, CZ + 'Dan Tranh - Normal.sfz', CZ + 'Dan Tranh', '江南、浮世绘、风吹过水面', 'ink paintings, wind over water',
    '原录音每个键的音准差得很远：C# 高 51 音分，B 低 27 音分。目录里带了一张逐键校音表，用本库的安装器装会自动套上。', 'Raw samples are badly out of tune (C# +51 cents, B −27). The installer applies the per-key correction measured here.',
    tune={'B1': 4, 'C#2': 30, 'D#2': 28, 'F#2': 28, 'G#2': 10, 'B2': 22, 'C#3': 51, 'D#3': 2, 'F#3': -11, 'G#3': -8, 'B3': -27, 'C#4': -10, 'D#4': -4, 'F#4': -14, 'G#4': -7, 'B4': -21})
add('lyre', '里拉琴', 'Lyre', 'plucked', I('cithara-barbarica', 'CC0-1.0', 'Karoryfer Samples — Cithara Barbarica'), 'Programs/02-cithara_barbarica_finger.sfz', '', '神话、羊皮纸、篝火', 'myths, parchment, campfire')
add('psaltery', '萨泰里琴', 'Psaltery', 'plucked', V, CZ + 'Psaltery, Bowed and Plucked - Pluck.sfz', CZ + 'Psaltery, Bowed and Plucked', '修道院、雪、独白', 'cloisters, snow, monologue')
add('upright-bass', '低音提琴（拨）', 'Upright bass, plucked', 'plucked', I('karoryfer.sneakybass', 'CC0-1.0', 'Karoryfer Samples — Sneakybass'), 'Programs/02-sneakybass_pluck.sfz', '', '爵士的脚步、夜路、心跳', 'jazz walking, night streets, heartbeat',
    '按提琴的记谱法标音，比实际高八度：想听到 E1（28）要发 40。最低那几个键在耳机里很轰，切掉一些 95 赫兹以下。按人耳算，它该比旋律低 12 分贝左右。', 'Mapped in bass notation, an octave high: send 40 to hear E1 (28). Shelve down below 95 Hz and sit it about 12 dB (A-weighted) under the tune.', shift=12)
# —— 弓弦 ——
add('violin', '小提琴独奏', 'Solo violin', 'bowed', O, 'SViolinVib.sfz', 'Strings/Solo Violin', '一个人站在台上', 'one person on a stage')
add('violin-pizz', '小提琴拨奏', 'Solo violin, pizzicato', 'bowed', O, 'SViolinPizz.sfz', 'Strings/Solo Violin', '踮脚走路、小算盘', 'tiptoeing, small schemes')
add('violins', '小提琴群', 'Violin section', 'bowed', O, 'ViolinEnsSusVib.sfz', 'Strings/Violin Section', '天亮、重逢', 'daybreak, reunion')
add('violas', '中提琴群', 'Viola section', 'bowed', O, 'ViolaEnsSusVib.sfz', 'Strings/Viola Section', '垫在中间的那层暖', 'the warm layer in the middle')
add('cellos', '大提琴群', 'Cello section', 'bowed', O, 'CelloEnsSusVib.sfz', 'Strings/Cello Section', '土地、告别', 'earth, farewell')
add('cello', '大提琴独奏', 'Solo cello', 'bowed', I('karoryfer-bigcat.cello', 'CC0-1.0', 'Karoryfer Samples & bigcat Instruments'), 'Programs/01- Bowed (velocity layer).sfz', '', '最像人说话的那件', 'closest to a speaking voice')
add('contrabass', '低音提琴（拉）', 'Bowed double bass', 'bowed', O, 'ContrabassSusVB.sfz', 'Strings/Solo Contrabass', '门缝、海底、有东西跟着', 'door cracks, sea floor, being followed')
add('erhu', '二胡', 'Erhu', 'bowed', I('aliexpress-erhu', 'CC0-1.0', 'aliexpress-erhu contributors'), 'Programs/02-erhu_long.sfz', '', '水乡、庙会、说不出口的事', 'river towns, temple fairs, things unsaid',
    '实际比标的高八度：想听到 A4（69）要发 57。不认力度，轻重全靠 CC1；颤音深度是 CC21。日本题材别用它，那是另一件乐器的活。', 'Sounds an octave above its key: send 57 to hear A4. Ignores velocity; use CC1 for dynamics, CC21 for vibrato depth.', shift=-12, cc={'1': 'dynamics', '21': 'vibrato depth'}, flat_velocity=True)
# —— 吹管 ——
add('flute', '长笛', 'Flute', 'winds', O, 'FluteSusVib.sfz', 'Woodwinds/Flute', '早晨、鸟、轻', 'morning, birds, lightness')
add('piccolo', '短笛', 'Piccolo', 'winds', O, 'PiccoloSus.sfz', 'Woodwinds/Piccolo', '队伍最前面', 'the head of a parade')
add('oboe', '双簧管', 'Oboe', 'winds', O, 'OboeSusVib.sfz', 'Woodwinds/Oboe', '乡愁、黄昏的田', 'homesickness, fields at dusk')
add('clarinet', '单簧管', 'Clarinet', 'winds', O, 'ClarinetSus.sfz', 'Woodwinds/Clarinet', '老城、俏皮、猫', 'old towns, wit, cats')
add('bassoon', '大管', 'Bassoon', 'winds', O, 'BassoonVib.sfz', 'Woodwinds/Bassoon', '胖乎乎的角色、慢半拍的笑话', 'round characters, late jokes')
add('recorder-soprano', '高音竖笛', 'Soprano recorder', 'winds', V, EA + 'Baroque Soprano Recorder - Sustain.sfz', EA + 'Baroque Soprano Recorder', '小学、村口', 'school days, village green')
add('recorder-alto', '中音竖笛', 'Alto recorder', 'winds', V, EA + 'Baroque Alto Recorder - SusVib.sfz', EA + 'Baroque Alto Recorder', '森林、信', 'forests, letters')
add('recorder-tenor', '次中音竖笛', 'Tenor recorder', 'winds', V, EA + 'Baroque Tenor Recorder - Sustain.sfz', EA + 'Baroque Tenor Recorder', '湖、薄雾', 'lakes, thin mist')
add('recorder-bass', '低音竖笛', 'Bass recorder', 'winds', V, EA + 'Baroque Bass Recorder - Sustain.sfz', EA + 'Baroque Bass Recorder', '没有箫的时候，它最接近', 'the closest stand-in for a xiao or shakuhachi',
    '自己用弯音加起音的上滑和晚来的颤音，气声就出来了。', 'Add your own scoop and late vibrato with pitch bend and it breathes like a shakuhachi.')
add('ocarina', '陶笛', 'Ocarina', 'winds', V, EA + 'Ocarina, Typical - SusVib.sfz', EA + 'Ocarina, Typical', '冒险、山谷', 'adventure, valleys')
add('harmonica', '口琴', 'Harmonica', 'winds', V, FA + 'Harmonica-Hohner-Super64 - Normal.sfz', FA + 'Harmonica-Hohner-Super64', '货车、火车、想家', 'trucks, trains, homesickness')
add('sax-soprano', '高音萨克斯', 'Soprano sax', 'winds', I('MTG.SoloSax', 'CC-BY-4.0', 'MTG (UPF) / kinwie — MTG Solo Saxophones'), 'MTG Solo Saxophones/MTG Soprano Sax.sfz', '', '楼顶、晚风', 'rooftops, evening wind', cc={'1': 'vibrato', '11': 'expression', '64': 'legato'})
add('sax-alto', '中音萨克斯', 'Alto sax', 'winds', I('MTG.SoloSax', 'CC-BY-4.0', 'MTG (UPF) / kinwie — MTG Solo Saxophones'), 'MTG Solo Saxophones/MTG Alto Sax.sfz', '', '霓虹、赶路、一个人的晚上', 'neon, hurrying, nights alone',
    '相邻两个键的录音能差 6 分贝，直接弹会一惊一乍，要逐个音把音量推平（本库的 ride）。一句的头一个音从下面滑上来，长音过 0.3 秒再起颤音，就像人吹的了。CC64 在这里是连奏，不是踏板。', 'Neighbouring keys differ by up to 6 dB: ride the fader per note. Scoop into phrase starts, delay vibrato by 0.3 s. CC64 is legato here, not a pedal.', cc={'1': 'vibrato', '11': 'expression', '64': 'legato'})
add('sax-tenor', '次中音萨克斯', 'Tenor sax', 'winds', I('MTG.SoloSax', 'CC-BY-4.0', 'MTG (UPF) / kinwie — MTG Solo Saxophones'), 'MTG Solo Saxophones/MTG Tenor Sax.sfz', '', '酒馆打烊、烟、深蓝', 'closing time, smoke, deep blue', cc={'1': 'vibrato', '11': 'expression', '64': 'legato'})
add('sax-bari', '上低音萨克斯', 'Baritone sax', 'winds', I('MTG.SoloSax', 'CC-BY-4.0', 'MTG (UPF) / kinwie — MTG Solo Saxophones'), 'MTG Solo Saxophones/MTG Baritone Sax.sfz', '', '大个子、街角、放克', 'big characters, street corners, funk', cc={'1': 'vibrato', '11': 'expression', '64': 'legato'})
add('trumpet', '小号', 'Trumpet', 'winds', O, 'TrumpetSusVib.sfz', 'Brass/Trumpet', '宣布、日出', 'announcements, sunrise')
add('trumpet-muted', '加弱音器的小号', 'Muted trumpet', 'winds', O, 'TrumpetHarmonMuteSus.sfz', 'Brass/Trumpet', '深夜电台、独自开车', 'late radio, driving alone')
add('horn', '圆号', 'French horn', 'winds', O, 'FHornSus.sfz', 'Brass/F Horn', '远山、号角在很远的地方', 'far mountains')
add('trombone', '长号', 'Trombone', 'winds', O, 'TromboneVib.sfz', 'Brass/Tenor Trombone', '宽厚、出洋相', 'breadth, blunders')
add('tuba', '大号', 'Tuba', 'winds', O, 'TubaSus.sfz', 'Brass/Tuba', '大象、游行的脚步', 'elephants, marching feet')
add('didgeridoo', '迪吉里杜管', 'Didgeridoo', 'winds', V, 'Aerophones/Lip Aerophones/Didgeridoo.sfz', 'Aerophones/Lip Aerophones/Didgeridoo', '荒漠、地底', 'deserts, underground')
# —— 鼓和敲打 ——
add('brush-kit', '鼓刷套鼓', 'Drum kit with brushes', 'drums', I('karoryfer.swirly-drums', 'CC0-1.0', 'Karoryfer Samples — Swirly Drums'), 'Programs/Full_kit.sfz', '', '慵懒的爵士、雨、小酒馆', 'lazy jazz, rain, small bars',
    '60 和 64 是刷子在鼓皮上慢搅、快搅，长音，时值要给够。整体比旋律低 13 到 15 分贝就够了，听得见又不抢。', 'Keys 60/64 are slow/fast stirs and need full note lengths. Sit the kit 13–15 dB under the tune.',
    kit={'36': '底鼓 kick', '38': '点军鼓 tap', '41': '落地鼓 floor tom', '42': '踩镲闭 closed hat', '44': '脚踩镲 pedal hat', '46': '踩镲开 open hat', '49': '吊镲 crash', '51': '叮叮镲 ride', '60': '慢搅 slow stir', '62': '搅住 mute', '64': '快搅 fast stir'})
add('jazz-kit', '鼓棒套鼓', 'Drum kit with sticks', 'drums', I('virtuosity_drums', 'CC0-1.0', 'Versilian Studios & Karoryfer Samples — Virtuosity Drums'), 'Programs/01-basic-kit.sfz', '', '追车、摇摆、收尾的一下', 'chases, swing, the final hit')
for a in (('hand-claps', '拍手', 'Claps', 'Claps', '一群人', 'a crowd'), ('cajon', '箱鼓', 'Cajón', 'Cajon', '街头、木箱子', 'street corners'), ('shaker', '沙锤', 'Shaker', 'Shaker, Small', '走路的碎步', 'light footsteps'), ('tambourine', '铃鼓', 'Tambourine', 'Tambourine 1', '节日', 'festivals'), ('triangle', '三角铁', 'Triangle', 'Triangles', '一个点子冒出来', 'an idea appears'), ('claves', '响棒', 'Claves', 'Claves', '拍子木、开场', 'curtain up'), ('woodblock', '木鱼', 'Woodblock', 'Woodblock', '钟表、小脚步、点头', 'clocks, small steps, nods'), ('sleigh-bells', '雪橇铃', 'Sleigh bells', 'Sleigh Bells', '冬天', 'winter'), ('guiro', '刮瓜', 'Güiro', 'Guiro', '青蛙、赖皮', 'frogs, mischief'), ('cowbell', '牛铃', 'Cowbell', 'Cowbells', '牧场、舞池', 'pastures, dance floors'), ('finger-cymbals', '指镲', 'Finger cymbals', 'Finger Cymbals', '禅、停一下', 'stillness'), ('crash-cymbals', '对镲', 'Clash cymbals', 'Clash Cymbals 1', '庙会、开门', 'temple fairs, doors flung open'), ('cymbal', '吊镲', 'Suspended cymbal', 'Suspended Cymbal 1', '浪、光一点点亮起来', 'waves, light growing'), ('gong', '大锣', 'Gong', 'Gong 1', '巨物、结束', 'giants, endings'), ('mark-tree', '音树', 'Mark tree', 'Mark Trees', '魔法、转场', 'magic, transitions'), ('slit-drum', '木裂鼓', 'Slit drum', 'Slit Drum', '林子、信号', 'forests, signals')):
    add(a[0], a[1], a[2], 'drums', V, SI + a[3] + ('.sfz'), SI + a[3], a[4], a[5])
for a in (('bongos', '邦戈鼓', 'Bongos', 'Bongos', '咖啡馆、念诗', 'coffee house poetry'), ('conga', '康加鼓', 'Conga', 'Conga', '热天、舞', 'heat, dancing'), ('darbuka', '达布卡', 'Darbuka', 'Darbuka', '沙漠集市', 'desert markets'), ('frame-drum', '手鼓', 'Frame drum', 'Frame Drum', '仪式、心跳', 'ritual, heartbeat'), ('bass-drum', '大鼓', 'Bass drum', 'Bass Drum 1', '太鼓的替身、落地', 'taiko stand-in, landings'), ('snare', '军鼓', 'Snare drum', 'Snare Drum, Modern 1', '列队、悬着的一口气', 'marching, held breath'), ('timpani', '定音鼓', 'Timpani', 'Timpani 1 - Hit', '山、命运敲门', 'mountains, fate')):
    add(a[0], a[1], a[2], 'drums', V, MS + a[3] + '.sfz', MS + a[3].replace(' - Hit', ''), a[4], a[5], *(('只有一个键。想要不同大小的鼓，自己写个小映射把它拉高拉低（examples 里有）。', 'One key only. Write a tiny mapping that repitches it if you want several drum sizes.') if a[0] == 'bass-drum' else ()))
add('body', '拍腿跺脚打响指', 'Body percussion', 'drums', I('body_percussion', 'CC0-1.0', 'sfzinstruments — Body percussion'), 'Programs/body.sfz', '', '几个人围着，手边什么都没有', 'friends around a table, nothing at hand')
# —— 量过之后补的：八度、混进去的怪键、作者放错的文件夹 ——
OCT = ('标的音比响的低八度，已换算。', 'Mapped an octave below what sounds; corrected here.')
FIX = dict(xylophone=dict(shift=-12, note=OCT[0], note_en=OCT[1]), lyre=dict(shift=-12, note=OCT[0], note_en=OCT[1]), piccolo=dict(shift=-12, note=OCT[0], note_en=OCT[1]),
    glockenspiel=dict(shift=-12, note=OCT[0] + '声音很尖，放远一点，每次只给几个音。', note_en=OCT[1] + ' Piercing: set it back and use few notes.'),
    cello=dict(shift=-12, clamp=[36, 84], note=OCT[0] + '目录里只留 C2 到 C6，再高的键是把低音硬拉上去的。', note_en=OCT[1] + ' Kept to C2–C6; higher keys are stretched samples.'),
    timpani=dict(note='五面鼓各有各的脾气，音准能差半个半音，要跟旋律同度时先听一下。', note_en='Each drum drifts by up to half a semitone. Check before doubling a tune.'),
    didgeridoo=dict(effects=True, note='十二个键是十二种吹法，不是音阶。', note_en='Twelve keys, twelve articulations. Not a scale.'),
    psaltery=dict(folders=[CZ + 'Harpsichord, Italian/Psaltery, Bowed and Plucked'], moved=['Psaltery, Bowed and Plucked/', 'Harpsichord, Italian/Psaltery, Bowed and Plucked/'], note='原仓库里，它的录音被放进了意大利羽管键琴的文件夹，直接用会一声不响。用这里的安装器装就好。', note_en='Upstream, its samples sit inside the Italian harpsichord folder, so the stock mapping is silent. The installer here repairs the paths.'))
for s in S: s.update(FIX.get(s['id'], {}))
for s in S:                                                                 # 弯音轮拧到底是多少音分：多数是 200，这几件是 1200，按 200 写滑音会多滑六倍
    if s['id'] in ('erhu', 'cello', 'upright-bass', 'guitar'): s['bend'] = 1200
MORE = dict(                                                                  # 真拿去配片子以后又踩到的
    erhu=('长弓要两三百毫秒才拉稳，快一点的旋律换顿弓（Programs/04-erhu_marcato.sfz），很短的音用短弓（03-erhu_short）。前一个音要提前十毫秒松开，叠着按会触发慢起音。', 'The long bow takes 200 to 300 ms to settle. For faster tunes use Programs/04-erhu_marcato.sfz, for very short notes 03-erhu_short. Release each note 10 ms early: overlaps trigger the slow attack.'),
    cello=('默认没有颤音，推 CC111 才有。D4 和 C#4 的泛音比本音响，主旋律绕开它们。', 'No vibrato by default; raise CC111. The overtones of D4 and C#4 are louder than the notes themselves.'),
    clarinet=('A#4 附近那组录音，泛音比本音响，听着像高八度。长音起得慢，要提前按。', 'Samples around A#4 have an overtone louder than the note, so it can read an octave high. Long notes speak late; start early.'),
    strumstick=('碰哪根弦都带出 G4 和 C5 的共鸣，写 C 大调最顺，别的调会糊。', 'Every string wakes the G4 and C5 resonance: lovely in C major, muddy elsewhere.'),
    body=('跺脚和响指的录音里有很重的低频轰隆，切掉 70 赫兹以下，跺脚再配一面鼓。', 'Stomps and snaps carry heavy rumble. Cut below 70 Hz and double the stomp with a drum.'))
MORE['trumpet-muted'] = ('高次泛音很冲，在谱子里写 `"tone": 1500` 压暗就不刺了。', 'Very bright overtones; set `"tone": 1500` in the score.')
MORE['kalimba'] = ('手工调的音，不在平均律上：标 83、84 的那两根高了半个半音，别用；75、76 高 27 音分，73、74 高 19，63、64 高 15。跟别的琴合奏，挑准的那几根写。', 'Hand tuned, not equal tempered: keys 83/84 are 51 cents sharp (avoid), 75/76 +27, 73/74 +19, 63/64 +15. In an ensemble, write for the true ones.')
MORE['mbira'] = ('音高是部落里自己的调法：46 到 48 高 37 音分，49 到 51 低 21，59、60 高 30。独奏很美，合奏要绕开。', 'Its own traditional tuning: 46–48 +37 cents, 49–51 −21, 59/60 +30. Beautiful alone; steer around those with other instruments.')
MORE['finger-cymbals'] = ('余音很长，别排密。', 'Rings long. Space the hits.')
MORE['cymbal'] = ('60 到 66 键是从小到大滚上去的一整段，不是一下；要一声就用别的键。', 'Keys 60–66 are swelling rolls, not single hits.')
MORE['shaker'] = ('60 键是连着摇的一整段，单下用别的键。', 'Key 60 is a continuous roll; use the others for single shakes.')
MORE['bass-drum'] = ('第二面鼓的 60、61 键几乎没声音，换旁边的键。', 'On bass drum 2, keys 60/61 are nearly silent; use a neighbour.')
MORE['wine-glasses'] = ('起音约十分之一秒，弹不快。', 'Takes about a tenth of a second to speak. Not for fast notes.')
for s in S:
    if s['id'] in MORE: s['note'] = s['note'] + MORE[s['id']][0]; s['note_en'] = s['note_en'].rstrip() + ' ' + MORE[s['id']][1]
p = pathlib.Path(__file__).parent.parent / 'earshot/data/shelf.json'; p.write_text(json.dumps(S, ensure_ascii=False, indent=1)); print(len(S), '件', {f: sum(s['family'] == f for s in S) for f in dict.fromkeys(s['family'] for s in S)})
