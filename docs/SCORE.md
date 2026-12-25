# 谱子怎么写 / Score format

一份 JSON。时间用拍，音高用真实听到的音（`"F#4"` 或 MIDI 数字 66），轻重 0 到 1。
One JSON file. Time in beats, pitch as heard (`"F#4"` or MIDI 66), velocity 0–1.

```json
{
  "bpm": 76, "swing": 0.6, "room": 1.8,
  "parts": {
    "tune": {
      "instrument": "kalimba",
      "role": "melody",
      "db": 0, "pan": 0, "reverb": 0.4,
      "notes": [[0, "C4", 1.5, 0.7], [1.5, "E4", 0.5, 0.6]]
    }
  }
}
```

| 字段 field | 意思 meaning |
|---|---|
| `bpm` | 每分钟几拍，须大于 0 positive tempo |
| `swing` | 半拍落在哪，0 到 1 之间。0.5 是平的，0.6 微微晃，0.67 是三连音摇摆。position of the off-beat, strictly between 0 and 1 |
| `room` | 混响时间，0.001 到 30 秒，0 关闭 reverb time in seconds, 0 disables it |
| `seconds` | 可省，至少到最后一个音结束 optional length through the last note |
| `seed` | 随机种子，非负整数 non-negative integer |
| `instrument` | 目录里的 id。CLI 和 Python 也能用本地 .sfz 路径 catalogue id or local .sfz path in CLI and Python |
| `role` | `lead`：吹的、拉的主旋律，自动加滑音、连奏、晚来的颤音，逐音推平音量。`melody`：弹的、敲的主旋律。其他随便写，听写报告按它分组。 |
| `db` | 按人耳算的音量，主旋律写 0，范围 −300 到 300 loudness relative to the lead, A-weighted |
| `pan` | −1 左，1 右 |
| `reverb` | 送多少到屋子里 0 到 1 reverb send |
| `tone` | 低通截止频率，如 `3000`，须低于 22050 Hz low-pass below 22050 Hz |
| `pedal` | `[[踩下的拍, 抬起的拍], …]` sustain pedal |
| `roll` | 和弦里手指前后差几秒 chord spread in seconds |
| `scoop` `vibrato` | 只对 `lead`：上滑和颤音的深度，单位音分 cents |
| `cc` | 开头拧好的旋钮 `{"21": 60}`，编号和值均为 0–127 的整数 initial controllers, integers 0–127 |
| `notes` | `[拍, 音高, 拍长, 轻重]`，轻重默认 0.7。音高写成数组就是和弦，`lead` 只写单音。Velocity defaults to 0.7. Pitch lists form chords except in `lead` parts |

鼓的键位看 `earshot info brush-kit`。For drum keys see `earshot info <id>`.

把上面的谱子存成 `score.json`，先用 `earshot check score.json` 离线检查，再用 `earshot play score.json --get -o out.wav` 演奏。拍从 0 开始，拍长须大于 0。允许单个声部留空，全谱至少要有一个音。报错中的 `parts.tune.notes[2][1]` 指 `tune` 声部第三个音的音高。

Save the example as `score.json`, run `earshot check score.json` offline, then `earshot play score.json --get -o out.wav`. Beats start at 0 and durations must be positive. Parts may be empty as long as the score contains a note. An error at `parts.tune.notes[2][1]` points to the pitch of the third note in `tune`.

`--part` 后面写声部名，如 `--part tune`。独奏保留整谱时间轴，`--get` 只下载该声部的乐器。Use `--part tune` to solo a named part on the original timeline. With `--get`, only its instrument is downloaded.

`--diagnose` 用同一次演奏的声部复听混音漏音，和 `--part` 二选一。输出的 WAV 和音符表都要用新名字。加 `--json` 后，`diagnosis` 每行的 `index` 对应音符表下标（从 0 开始），`part` 是原声部名，`label` 是混音报告的分组。状态 `solo_only` 表示仅独奏检出，`uncertain` 表示两边均未确认。无固定音高的打击乐跳过复听。

Use `--diagnose` to check mix misses against parts from the same performance. Choose either `--part` or `--diagnose` and a fresh name for the WAV and note list. With `--json`, each `diagnosis` row gives a zero-based note list `index`, original `part` and mix group `label`. The status is `solo_only` for a solo detection or `uncertain` when neither check confirmed the note. Unpitched percussion is skipped.
