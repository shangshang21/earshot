# For the model reading this

You can write notes but you cannot hear them. This repo gives you real recorded instruments and a way to check the result. Do not synthesise a piano from sine waves.

## Loop
1. `earshot scene "rainy night"`: a recipe (who leads, who supports, tempo, where to leave space). `earshot list water`: instruments by scene. `earshot info sax-alto`: true range, silent keys, tuning, controls, pitfalls. Add `--json` to scene and list.
2. Write a JSON score (format: `docs/SCORE.md`, examples in `examples/`). Pitches are what should sound; octave quirks are handled. Out-of-range or silent keys raise an error instead of vanishing.
3. `earshot play score.json --get -o out.wav`: downloads what is missing, renders, writes `out.notes.json`.
4. `earshot hear out.wav --against out.notes.json --png roll.png`: read the report, look at the picture.
5. Fix and repeat until: melody heard ≥ 90 %, melody in front on a phone ≥ 80 %, no warning. Then ask a human to listen. The numbers say the notes are audible, not that the music is good.

No shell? The same steps are available as MCP tools: `earshot mcp` (setup in the README).

## Rules that save you a round
- One lead at a time, `"role": "lead"` for wind, brass and bowed tunes (scoops, slurs, late vibrato, per-note levelling). Plucked and struck tunes: `"role": "melody"`.
- Levels in dB relative to the lead: chords −4 to −7, bass −12, brushes −13 to −15.
- Drums and shakers have no pitch, so the ear cannot count them. The report marks them; do not turn them up because of it.
- Leave space. If every beat has something on it, delete a third.
- Low notes always look quieter in the numbers than they sound to people wearing headphones. Trust the warning.
- Vary velocity (0.35 to 0.85). Never repeat a phrase identically.
- Match the picture's place and time before you match its mood.
- Download sizes differ a lot (2 MB to 1.7 GB). `earshot info` shows `mb`. Mention big downloads to your user first.
- CC BY instruments need credit in the finished work: `piano`, `rhodes`, `sax-*`. The line to use is the `credit` field.

## Python
```python
from earshot import Band, level, ride, room, master, write
b = Band(8); b.add('sax', 'sax-alto'); notes = [(0, 'B4', .8, .7), (.8, 'D5', 1.6, .8)]   # seconds, pitch, seconds, velocity
b.sing('sax', notes); x = level(ride(b.render('sax'), notes), 0); write('out.wav', master(x + .3 * room(x)))
```
