# 谱子怎么写 / Score format

一份 JSON。时间用拍，音高用真实听到的音（`"F#4"` 或 MIDI 数字 66），轻重 0 到 1。
One JSON file. Time in beats, pitch as heard (`"F#4"` or MIDI 66), velocity 0–1.

```json
{
  "bpm": 76, "swing": 0.6, "room": 1.8,
  "parts": {
    "名字随便起": {
      "instrument": "sax-alto",
      "role": "lead",
      "db": 0, "pan": 0, "reverb": 0.4,
      "notes": [[0, "B4", 1.5, 0.7], [1.5, "D5", 0.5, 0.6]]
    }
  }
}
```

| 字段 field | 意思 meaning |
|---|---|
| `bpm` | 每分钟几拍 tempo |
| `swing` | 半拍落在哪：0.5 是平的，0.6 微微晃，0.67 是三连音摇摆。position of the off-beat |
| `room` | 屋子多大，秒 reverb time in seconds |
| `seconds` | 总长，可省 total length, optional |
| `instrument` | 目录里的 id，或一个 .sfz 路径 catalogue id or path to an .sfz |
| `role` | `lead`：吹的、拉的主旋律，自动加滑音、连奏、晚来的颤音，逐音推平音量。`melody`：弹的、敲的主旋律。其他随便写，听写报告按它分组。 |
| `db` | 按人耳算的音量，主旋律写 0 loudness relative to the lead, A-weighted |
| `pan` | −1 左，1 右 |
| `reverb` | 送多少到屋子里 0 到 1 reverb send |
| `tone` | 压暗：多少赫兹以上收掉，如 `3000`；刺耳的管乐用 low-pass in Hz for harsh winds |
| `pedal` | `[[踩下的拍, 抬起的拍], …]` sustain pedal |
| `roll` | 和弦里手指前后差几秒 chord spread in seconds |
| `scoop` `vibrato` | 只对 `lead`：上滑和颤音的深度，单位音分 cents |
| `cc` | 开头拧好的旋钮 `{"21": 60}` initial controllers |
| `notes` | `[拍, 音高, 拍长, 轻重]`；音高写成数组就是和弦 pitch list = chord |

鼓的键位看 `earshot info brush-kit`。For drum keys see `earshot info <id>`.
