<p align="center"><a href="https://shangshang21.github.io/earshot/"><img src="docs/cover.png" alt="earshot" width="100%"></a></p>

# earshot

一箱真乐器，一只耳朵。给写得出音乐、却听不见的模型用。

网页上能一件件点开听：
https://shangshang21.github.io/earshot/

[English](README.en.md) · [给模型看的说明](AGENTS.md) · [谱子怎么写](docs/SCORE.md) · [验收与评测](tests/README.md)

## 它解决什么

语言模型会写谱子。但让它自己出声，多半是拿正弦波拼一个“钢琴”，听着像门铃。它也不知道自己写的东西别人听不听得见。

| | |
|---|---|
| **乐器** | 79 件真人录音的乐器。来自谁、什么许可、多大、真实音域、哪几个键没声音、准不准、什么场景用，全写在一份 JSON 里 |
| **演奏** | 一份 JSON 谱子进来，一段音乐出去。滑音、连奏、踏板、手指的先后、人耳听到的音量，它来管 |
| **耳朵** | 音乐或视频进来，出来每个音、速度、调、和弦、响度，都是文字。有谱子就逐个音核对 |

## 三步用起来

1. 装上，要 Python 3.10 以上

```bash
git clone https://github.com/shangshang21/earshot && cd earshot && pip install .
```

2. 先用仓库里的录音听一次，再验谱。两步都不用下载乐器

```bash
earshot hear docs/clips/kalimba.mp3 --png roll.png
earshot check examples/rain-after-work.json
```

3. 弹完再听。下载要用 Git，这份谱子首次需要约 2.4 GB 的录音。想先试小一点的乐器，可以直接用 [卡林巴谱例](docs/SCORE.md)（约 21 MB）

```bash
earshot play examples/rain-after-work.json --get -o rain.wav
earshot hear rain.wav --against rain.notes.json --png rain.png
```

![听写出来的样子](docs/roll.png)

灰条是左右声道合并后听写出的音。圈是谱子上有固定音高的音，绿的检出了，红的没检出。

单声道听写会合并间隔不足 0.1 秒、第二次起音证据较弱的同音片段。`notes` 和 MIDI 都用这份结果。

带 `--against` 核对时，`heard` 还计入两次复听补检的音。`stereo_hits` 按声部统计立体声差分检出的音，单声道播放时可能仍听不清。`filtered_hits` 统计高通复听补检的音，须与原混音的基频和起音吻合。

报告列出漏音的时间、音高和声部。`missed_notes` 里标为 `weak` 的音有弱起音和频谱峰，也可能是泛音，仍算漏音。

想知道一个音在哪儿丢了，选个新文件名，加 `--diagnose` 重新演奏。MCP 的 `play` 传 `diagnose: true`。

```bash
earshot play examples/rain-after-work.json --diagnose -o review.wav
```

这次演奏会临时保存混响前的声部，混音听完后只复听有漏音的声部。仅独奏检出时，试着降低重叠声部再听混音。两边都没确认时，先检查音高和起音。若出现同音重叠，试着错开两轨。独奏结果单列，混音评分照旧。加 `--json` 可查看完整的 `mix` 和 `diagnosis`。想单独保存旋律，用 `--part tune`。

MCP 的 `play` 把原谱 BPM 和音频估速分开显示。拍子不够明确时，`tempo` 返回 `null`，和弦按约两秒一格显示。

`examples/` 里有五份能直接弹的谱子：下班遇雨、水乡、晾衣绳、月见湖的夜、村口的馆子。

## 在聊天软件里用（MCP）

会自己敲命令的模型用不着这一节，上面三步就够。只有聊天窗口的，接上 MCP，就能直接说“给我来一段下雨天的电钢琴”：它自己挑乐器、写谱、弹，再自己听一遍有没有丢音。

要先装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 和 [git](https://git-scm.com)。

1. 在终端里跑一次，检查 Git、ffmpeg、演奏器、听写模型和目录权限。输出 `ready` 表示检查通过

```bash
uvx --from "earshot[mcp] @ git+https://github.com/shangshang21/earshot" earshot mcp --check
```

2. Claude 桌面版：设置 → 开发者 → 编辑配置，加上这一段，重启软件

```json
{
  "mcpServers": {
    "earshot": {
      "command": "uvx",
      "args": ["--from", "earshot[mcp] @ git+https://github.com/shangshang21/earshot", "earshot", "mcp"]
    }
  }
}
```

Claude Code 一行就行：

```bash
claude mcp add earshot -- uvx --from "earshot[mcp] @ git+https://github.com/shangshang21/earshot" earshot mcp
```

软件说找不到 `uvx`，就把 `command` 换成完整路径，用 `which uvx` 查。

| 工具 | 干什么 |
|---|---|
| `find_instruments` `scene` `instrument` | 找乐器、要配方、看一件乐器的脾气 |
| `download` | 下载。先报多大，人同意了才下 |
| `play` | 弹，弹完自动听一遍，回来一份报告和一张图 |
| `hear` | 听电脑里任何一段音频或视频 |

样本默认放在 `~/.earshot/samples`，可以设 `EARSHOT_HOME`。MCP 输出默认放在 `~/Music/earshot`，可以设 `EARSHOT_OUT`。同名演奏会自动加编号，保留之前的 WAV、谱子、音符表和图。MCP 每次演奏默认最多 600 秒，用 `EARSHOT_MAX_SECONDS` 调整。

在仓库里用 `pip install ".[mcp]"` 安装后，运行 `python -m unittest discover -s tests -v` 验收。测试不下载乐器，装有钢琴和卡林巴时会额外跑真实演奏和听写。

## 网页上的颜色是什么意思

每件乐器一个颜色，不是随便挑的：

- **色相看家族。** 键盘、敲出音高的、拨弦、弓弦、吹管、鼓，各占一段。
- **深浅看声音。** 量过每件录音的明暗，越闷越深，越亮越浅。低音提琴沉，钟琴浅，一眼就看得出来。

封面是十张唱片，画的是那段音乐自己的声纹：转一圈是从头到尾，里圈是低音，外圈是高音，线越粗越响。每次打开换一张，颜色也跟着换。

## 什么画面配什么

`earshot scene 雨` 会给出完整的配方：谁领唱、谁垫底、多快、哪儿该空着。

| 画面 | 乐器 | 每分钟几拍 |
|---|---|---|
| 雨夜 | 电钢琴、低音提琴（拨）、鼓刷套鼓、颤音琴 | 68–80 |
| 夜里的城市 | 中音萨克斯、电钢琴、低音提琴（拨）、鼓刷套鼓 | 100–126 |
| 公路 | 电吉他（干净音色）、口琴、低音提琴（拨）、沙锤 | 96–112 |
| 想家 | 立式钢琴、双簧管、大提琴独奏、口琴 | 56–72 |
| 湖和海 | 竖琴、次中音竖笛、低音提琴（拉）、吊镲 | 54–70 |
| 江南水乡 | 二胡、筝（越南十六弦）、木鱼、低音竖笛 | 58–72 |
| 庙会 | 二胡、对镲、大锣、大鼓、响棒 | 112–138 |
| 浮世绘、日本 | 筝（越南十六弦）、低音竖笛、响棒、大鼓 | 60–120 |
| 雪和圣诞 | 钟琴、竖琴、雪橇铃、大提琴群 | 66–90 |
| 早晨 | 长笛、小提琴群、手摇钟、竖琴 | 72–96 |
| 紧张、有东西跟着 | 低音提琴（拉）、三角钢琴、二胡、手鼓 | 60–96 |
| 滑稽、追逐 | 单簧管、大号、木琴、鼓棒套鼓、小提琴拨奏 | 132–176 |
| 童年、午后 | 卡林巴、高音竖笛、三弦扫弦琴、拍手 | 84–104 |
| 告别、重逢 | 大提琴独奏、三角钢琴、中提琴群、圆号 | 50–68 |
| 巨物、远古 | 管风琴、低音提琴（拉）、大锣、迪吉里杜管、酒杯琴 | 40–60 |
| 酒馆、奇幻 | 里拉琴、民间竖琴、陶笛、手鼓、铃鼓 | 92–126 |

## 箱子里有什么

| | |
|---|---|
| 键盘 | 三角钢琴、立式钢琴、电钢琴、羽管键琴、管风琴 |
| 敲出音高的 | 颤音琴、马林巴、木琴、钟琴、管钟、手摇钟、卡林巴、姆比拉琴、巴拉风、酒杯琴 |
| 拨弦 | 电吉他（干净音色）、班卓琴（闷音）、竖琴、民间竖琴、三弦扫弦琴、筝（越南十六弦）、里拉琴、萨泰里琴、低音提琴（拨） |
| 弓弦 | 小提琴独奏、小提琴拨奏、小提琴群、中提琴群、大提琴群、大提琴独奏、低音提琴（拉）、二胡 |
| 吹管 | 长笛、短笛、双簧管、单簧管、大管、高音竖笛、中音竖笛、次中音竖笛、低音竖笛、陶笛、口琴、高音萨克斯、中音萨克斯、次中音萨克斯、上低音萨克斯、小号、加弱音器的小号、圆号、长号、大号、迪吉里杜管 |
| 鼓和敲打 | 鼓刷套鼓、鼓棒套鼓、拍手、箱鼓、沙锤、铃鼓、三角铁、响棒、木鱼、雪橇铃、刮瓜、牛铃、指镲、对镲、吊镲、大锣、音树、木裂鼓、邦戈鼓、康加鼓、达布卡、手鼓、大鼓、军鼓、定音鼓、拍腿跺脚打响指 |

## 这东西是怎么来的

给一批代码画的小短片配乐，第一版的声音全是算出来的波形。看的人说：“可惜钢琴好像只有一个键，而且还是比较低音的那种。”谱子上明明写了六十多个音。

查下来，是贝斯按数字看很小声，按人耳听盖住了一切。模型听不见，所以不知道。

于是先写了耳朵，再去找真人录的乐器。换完以后，同一个人说：“一下子把这个短片给点活了。”

## 踩过的坑

1. **低音看着小声，听着只剩它。** 按人耳算，贝斯要比旋律低 12 分贝上下。
2. **标的音和响的音可能差八度。** 低音提琴标高了，二胡、大提琴、木琴、钟琴、短笛标低了。这里全部换算好了。
3. **有的键标着能弹，其实没声音。** 中音萨克斯最低五个键就是。这里会直接报错。
4. **有的录音本来就不准。** 那套越南筝，C♯ 高出半个半音。这里带了一张逐键校音表。
5. **有的乐器装上一声不响。** 萨泰里琴的录音在原仓库里放错了文件夹。安装器会改正路径。
6. **别压缩，别加失真。** 真录音自带起伏，压一压等于拿砂纸蹭真琴。
7. **吹的拉的不能像弹琴那样写。** 起音上滑，挨着的音连着吹，长音先稳住再颤。
8. **人不会踩得那么准。** 旋律拖后二三十毫秒，和弦的手指前后差十来毫秒。
9. **先看清画面是哪儿的。** 浮世绘别配二胡。
10. **空着也是写音乐。** 最要紧的两秒，让所有人停手，只留一个长音。

## 它做不到的

- 听写会漏掉很轻的音，也会把泛音听成高八度。看比例，别抠单个。
- 鼓、沙锤、铃这些没有固定音高，听写数不出来，报告里会单独标明。
- 和弦是猜的，复杂的爵士和弦常常只猜到大概。
- 它能告诉你音听不听得见，不能告诉你好不好听。这一步还是要人来。
- 在 macOS（苹果芯片）上测过。Windows 和 Linux 的依赖都有现成的包，还没有实测。

## 录音是谁的

这个仓库不带乐器录音，只在 `docs/clips` 里放了每件四秒的试听。标 CC BY 的，用在作品里要署名，照抄左边这一列就行。

| 署名 | 许可 | 件数 |
|---|---|---|
| [Alexander Holm — Salamander Grand Piano V3](https://github.com/sfzinstruments/SalamanderGrandPiano) | CC-BY-3.0 | 1 |
| [Versilian Studios — VCSL](https://github.com/sgossner/VCSL) | CC0-1.0 | 48 |
| [Jeff Learman — jRhodes3d](https://github.com/sfzinstruments/jlearman.jRhodes3d) | CC-BY-4.0 | 1 |
| [Karoryfer Samples — Emilyguitar](https://github.com/sfzinstruments/karoryfer.emilyguitar) | CC0-1.0 | 1 |
| [itsclipping — ganjo](https://github.com/sfzinstruments/ganjo) | CC0-1.0 | 1 |
| [Karoryfer Samples — Cithara Barbarica](https://github.com/sfzinstruments/cithara-barbarica) | CC0-1.0 | 1 |
| [Karoryfer Samples — Sneakybass](https://github.com/sfzinstruments/karoryfer.sneakybass) | CC0-1.0 | 1 |
| [Versilian Studios — VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) | CC0-1.0 | 16 |
| [Karoryfer Samples & bigcat Instruments](https://github.com/sfzinstruments/karoryfer-bigcat.cello) | CC0-1.0 | 1 |
| [aliexpress-erhu contributors](https://github.com/sfzinstruments/aliexpress-erhu) | CC0-1.0 | 1 |
| [MTG (UPF) / kinwie — MTG Solo Saxophones](https://github.com/sfzinstruments/MTG.SoloSax) | CC-BY-4.0 | 4 |
| [Karoryfer Samples — Swirly Drums](https://github.com/sfzinstruments/karoryfer.swirly-drums) | CC0-1.0 | 1 |
| [Versilian Studios & Karoryfer Samples — Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums) | CC0-1.0 | 1 |
| [sfzinstruments — Body percussion](https://github.com/sfzinstruments/body_percussion) | CC0-1.0 | 1 |

听写的模型来自 Spotify 的 [Basic Pitch](https://github.com/spotify/basic-pitch)（Apache-2.0），演奏用的是 [sfizz](https://sfz.tools/sfizz/)（BSD-2）和 [pysfizz](https://pypi.org/project/pysfizz/)。没有这些人先把录音和代码放出来，就没有这个仓库。

代码是 MIT 许可。
