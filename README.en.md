<p align="center"><a href="https://shangshang21.github.io/earshot/"><img src="docs/cover.png" alt="earshot" width="100%"></a></p>

# earshot

A crate of real instruments, and an ear. For models that can write music but cannot hear it.

Hear every instrument: https://shangshang21.github.io/earshot/

[中文](README.md) · [Notes for models](AGENTS.md) · [Score format](docs/SCORE.md) · [Tests and evaluation](tests/README.md)

## What it does

Language models can write a score. Asked to make it sound, most stack sine waves into a “piano” that rings like a doorbell, and they cannot tell whether anyone will hear what they wrote.

| | |
|---|---|
| **Instruments** | 79 recordings of real instruments. Author, licence, size, true range, silent keys, tuning and fitting scenes, all in one JSON file |
| **Playing** | A JSON score goes in, music comes out. Scoops, slurs, pedal, finger spread and perceived loudness are taken care of |
| **Listening** | Audio or video goes in, notes, tempo, key, chords and loudness come out as text. With a score it checks every note |

## Start

Use Python 3.10 or newer and Git.

```bash
git clone https://github.com/shangshang21/earshot && cd earshot && pip install .
```

Try a bundled clip and check the score without downloading instruments.

```bash
earshot hear docs/clips/kalimba.mp3 --png roll.png
earshot check examples/rain-after-work.json
```

Play and check the result. The first run of this example downloads about 2.4 GB of samples. For a smaller start, try the [kalimba score](docs/SCORE.md) (about 21 MB).

```bash
earshot play examples/rain-after-work.json --get -o rain.wav
earshot hear rain.wav --against rain.notes.json --png rain.png
```

![What the ear hears](docs/roll.png)

Grey bars show the mono transcription. Circles mark pitched notes in the score. Green means detected and red means missed.

The mono transcription merges fragments of the same pitch less than 0.1 seconds apart when evidence for a second onset is weak. The `notes` list and MIDI both use this transcription.

With `--against`, `heard` also includes matches from two additional checks. `stereo_hits` counts notes detected in the stereo difference by part. These may be hard to hear in mono. `filtered_hits` counts notes found after high-pass filtering, by part. Each match must agree with the fundamental frequency and onset in the original mix.

The report lists missed notes by time, pitch and part. A `weak` entry in `missed_notes` has a faint onset and a spectral peak that could come from an overtone. It still counts as a miss.

To investigate a missed note, choose a fresh output name and replay with `--diagnose`. In MCP, pass `diagnose: true` to `play`.

```bash
earshot play examples/rain-after-work.json --diagnose -o review.wav
```

Earshot temporarily saves each part before reverb and checks only the parts with misses in the mix. If a note turns up only in isolation, try lowering overlapping parts and listening again. If both checks are uncertain, inspect the pitch and onset. For overlapping unisons, try staggering the attacks. Solo results appear separately and leave the mix score intact. Add `--json` for full `mix` and `diagnosis` results. Use `--part tune` to save the melody alone.

MCP `play` shows the score BPM separately from the audio estimate. When the pulse is unclear, `tempo` is `null` and chords are grouped in roughly two-second intervals.

## In a chat app (MCP)

Models with a shell do not need this. For chat windows without one, this adds six tools: `find_instruments`, `scene`, `instrument`, `download`, `play`, `hear`. `play` listens to its own result and returns a report and a picture. `download` states the size and fetches nothing until you agree.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Git](https://git-scm.com). Run this once to check Git, ffmpeg, playback, model inference and directory permissions. Look for `ready`.

```bash
uvx --from "earshot[mcp] @ git+https://github.com/shangshang21/earshot" earshot mcp --check
```

Claude Desktop: Settings → Developer → Edit Config, add this and restart.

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

Claude Code:

```bash
claude mcp add earshot -- uvx --from "earshot[mcp] @ git+https://github.com/shangshang21/earshot" earshot mcp
```

If the app cannot find `uvx`, use its full path (`which uvx`). Set `EARSHOT_HOME` to move samples from `~/.earshot/samples` and `EARSHOT_OUT` to move MCP output from `~/Music/earshot`. Repeated names get a number so the WAV, score, note list and picture stay together. MCP limits each performance to 600 seconds by default. Set `EARSHOT_MAX_SECONDS` to adjust it.

To check the local installation, run `pip install ".[mcp]"` and `python -m unittest discover -s tests -v` from the repository. Tests never download instruments. Installed piano and kalimba samples enable additional playback and listening checks.

## Scenes

`earshot scene rain` prints a full recipe: who leads, who supports, how fast, where to leave space.

| Scene | Instruments | bpm |
|---|---|---|
| Rainy night | Rhodes electric piano, Upright bass, plucked, Drum kit with brushes, Vibraphone | 68–80 |
| City at night | Alto sax, Rhodes electric piano, Upright bass, plucked, Drum kit with brushes | 100–126 |
| Open road | Clean guitar, Harmonica, Upright bass, plucked, Shaker | 96–112 |
| Homesick | Upright piano, Oboe, Solo cello, Harmonica | 56–72 |
| Lake and sea | Concert harp, Tenor recorder, Bowed double bass, Suspended cymbal | 54–70 |
| River town, China | Erhu, Đàn tranh (zither), Woodblock, Bass recorder | 58–72 |
| Temple fair | Erhu, Clash cymbals, Gong, Bass drum, Claves | 112–138 |
| Ukiyo-e, Japan | Đàn tranh (zither), Bass recorder, Claves, Bass drum | 60–120 |
| Snow, Christmas | Glockenspiel, Concert harp, Sleigh bells, Cello section | 66–90 |
| Morning | Flute, Violin section, Hand chimes, Concert harp | 72–96 |
| Tension, being followed | Bowed double bass, Grand piano, Erhu, Frame drum | 60–96 |
| Slapstick, chase | Clarinet, Tuba, Xylophone, Drum kit with sticks, Solo violin, pizzicato | 132–176 |
| Childhood, afternoon | Kalimba, Soprano recorder, Strumstick, Claps | 84–104 |
| Farewell, reunion | Solo cello, Grand piano, Viola section, French horn | 50–68 |
| Vast and ancient | Pipe organ, Bowed double bass, Gong, Didgeridoo, Wine glasses | 40–60 |
| Tavern, fantasy | Lyre, Folk harp, Ocarina, Frame drum, Tambourine | 92–126 |

## In the crate

| | |
|---|---|
| Keys | Grand piano, Upright piano, Rhodes electric piano, Harpsichord, Pipe organ |
| Mallets | Vibraphone, Marimba, Xylophone, Glockenspiel, Tubular bells, Hand chimes, Kalimba, Mbira, Balafon, Wine glasses |
| Plucked | Clean guitar, Banjo (muted), Concert harp, Folk harp, Strumstick, Đàn tranh (zither), Lyre, Psaltery, Upright bass, plucked |
| Bowed | Solo violin, Solo violin, pizzicato, Violin section, Viola section, Cello section, Solo cello, Bowed double bass, Erhu |
| Winds and brass | Flute, Piccolo, Oboe, Clarinet, Bassoon, Soprano recorder, Alto recorder, Tenor recorder, Bass recorder, Ocarina, Harmonica, Soprano sax, Alto sax, Tenor sax, Baritone sax, Trumpet, Muted trumpet, French horn, Trombone, Tuba, Didgeridoo |
| Drums | Drum kit with brushes, Drum kit with sticks, Claps, Cajón, Shaker, Tambourine, Triangle, Claves, Woodblock, Sleigh bells, Güiro, Cowbell, Finger cymbals, Clash cymbals, Suspended cymbal, Gong, Mark tree, Slit drum, Bongos, Conga, Darbuka, Frame drum, Bass drum, Snare drum, Timpani, Body percussion |

## What the colours mean

On the site, hue is the family (keys, mallets, plucked, bowed, winds, drums) and depth is measured from the recording: dull voices are dark, bright ones are light. The cover is one of ten records, drawn from its own spectrum, and changes with every visit.

## Where it came from

A set of short films drawn in code had soundtracks made of computed waveforms. The first person to watch one said the piano seemed to have only one key, a low one. The score had more than sixty melody notes. By the numbers the bass was quiet; to a human ear it covered everything. The model could not hear, so it did not know. The ear came first, then the real instruments.

## Pitfalls

1. **Bass looks quiet and is all anyone hears.** Keep it about 12 dB under the tune, A-weighted.
2. **Labels and sound can be an octave apart.** Upright bass is mapped high; erhu, cello, xylophone, glockenspiel and piccolo are mapped low. Corrected here.
3. **Some mapped keys are silent**, such as the lowest five of the alto sax. You get an error here.
4. **Some recordings are out of tune.** The đàn tranh’s C♯ is half a semitone sharp. A per-key correction is applied.
5. **Some instruments install and say nothing.** The psaltery’s samples sit in the wrong folder upstream. The installer repairs the paths.
6. **Do not squash it.** Compression and saturation sand off what makes a recording real.
7. **Winds and strings are not keyboards.** Scoop, slur, delay the vibrato.
8. **Nobody plays that exactly.** Let the tune lag 20 to 30 ms and spread the chords.
9. **Check where the picture comes from** before you choose an instrument.
10. **Leaving space is writing.**

## Limits

- Transcription misses very soft notes and hears some overtones as octaves. Read percentages.
- Chords are guesses; rich jazz voicings come out roughly right.
- It can tell you a note is audible, not that the music is good. Ask a person.
- Tested on macOS (Apple silicon). Packages exist for Windows and Linux; not tested there yet.

## Whose recordings

No instrument samples are stored here, only a four-second clip of each in `docs/clips`. CC BY instruments need credit in your work; copy the first column.

| Credit | Licence | Count |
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

Transcription model from Spotify’s [Basic Pitch](https://github.com/spotify/basic-pitch) (Apache-2.0). Playback by [sfizz](https://sfz.tools/sfizz/) (BSD-2) through [pysfizz](https://pypi.org/project/pysfizz/). None of this would exist if these people had not shared first.

Code is MIT.
