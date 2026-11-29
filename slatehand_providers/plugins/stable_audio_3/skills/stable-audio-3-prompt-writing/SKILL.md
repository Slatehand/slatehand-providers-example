---
name: stable-audio-3-prompt-writing
description: 当前 Playground 文字生成音效（audio.generate）绑定 Stable Audio 3 Medium（stable_audio_3 插件）时，为 stable_audio_3.generate 编写音频提示词与时长，生成音效、采样、独奏乐器分轨或器乐配乐。
---

# Stable Audio 3 Prompt Writing

`stable_audio_3.generate` 只有三个参数：`prompt`（音频描述，1–1000 字）、`duration_seconds`（时长，1–380 秒）和 `seed`。模型服务固定运行 Stable Audio 3 `medium`（`steps=8`、`cfg_scale=1.0`、半精度），交付一条 WAV 音频。

## 能力边界

- `medium` 单模型覆盖三类纯文生音频：音效/采样（Samples & SFX）、独奏乐器/分轨（Stems & Solo Instruments）、器乐与氛围音乐（Music）。
- **不支持**参考音频输入（`init_audio` Audio-to-Audio、音色/风格迁移）、局部重绘（`inpaint_audio`）或续写（Continuation）。
- **不支持**负向提示词（`negative_prompt`），也不支持留空提示词的无条件生成（`prompt` 必填且 1–1000 字）；采样步数、CFG（`1.0`）与半精度由模型服务固定，不能调整。
- **不输出清晰可懂的人声演唱或对白**（官方说明模型偶尔会产生不可懂的人声质感）。用户需要带歌词的歌曲时改用 `audio.music`（如 YuE2），需要清晰语音/旁白时改用 TTS。
- 用户要求以上不支持的能力时，直接说明当前 Playground 不支持；不要把参数名或操作指令写进 `prompt` 冒充参数。

## 通用原则

- **贴合训练数据风格**：Stable Audio 3 基于 Freesound 与 AudioSparx 及其元数据训练，用英文写具体的声学/音乐描述并配合官方 AudioSparx 标签效果最稳；用户用中文描述时译成英文，同时保留专有风格词。
- **写细节，不写指令**：只描述声音本身，不写“请生成一段……”之类的指令，也不写步数、CFG、负向排除或其它实现说明；短提示词容易泛化，尽量补充发声体、动作、录制空间与质感。
- **按声音自然长度设 `duration_seconds`**：虽然上限为 380 秒（6 分 20 秒），但匹配所描述内容的真实长度效果最好。尤其是单次音效与采样（one-shots / SFX），应设短时长（例如 2–10 秒），不要把短音效拉长到几十秒。
- **善用随机性与 `seed`**：模型每次运行都会产生不同变体；需要复现或做微调对比时固定或显式切换 `seed`。

## 1. 音效与采样（Audio Samples & SFX）

默认主打场景：环境音效、动作拟音、单次采样（one-shots）与合成音效。

### 推荐标签

- 开头加 `TrackType: SFX` — 更容易生成语义合理的音效与采样。

### 核心三要素

1. **发声主体（Core source）**：具体是什么物体、乐器或合成器在发声；
2. **触发动作与时长演化（Action）**：声音怎么被触发、过程如何变化、衰减多快（例如猛力合上后快速衰减、先倒吸再超音速爆裂）；
3. **录制与音色特征（Production / characteristics）**：话筒位置、房间声学特征与效果处理（例如干房录音、复古铝带话筒、暗沉木质混响、轻微模拟失真）。

### 官方示例

```text
TrackType: SFX, A blunt, powerful "thud" made by slamming a wooden desk drawer shut. It has a pronounced low-mid body, making it feel heavy, and is given a touch of analog distortion for aggressive character.
```

```text
TrackType: SFX, A massive sub-bass note that mimics a vinyl record or tape machine being turned off. The pitch and speed drop simultaneously, causing the high-end harmonics to "smear" and thicken as the sound grinds to a halt at a sub-sonic frequency.
```

```text
TrackType: SFX, A classic, natural recording of 14-inch hi-hats played tightly closed. Zero ring and a very fast decay.
```

## 2. 独奏乐器与分轨（Stems & Solo Instruments）

适合需要单一乐器、局部器乐分轨或双乐器合奏的场景。

### 推荐标签

- 开头加 `TrackType: Instrument` — 最大化获得孤立的单一乐器；
- `Format: Duo` — 需要双乐器/多乐器组合时使用；
- `Genre: Funk` — 指定流派，可叠加多个，如 `Genre: Funk, Genre: Jazz`。

### 核心要素

- 乐器/分轨类型、流派（Genre）、情绪与能量（Mood & energy）、速度（如 `120 BPM`）；
- 演奏技法、录制环境与效果器（这些描述词在训练数据中非常常见，如指弹、复古棚实录、空旷混响）。

### 官方示例

```text
TrackType: Instrument, a sombre solo acoustic guitar track with cavernous reverb and delicate finger picking.
```

```text
TrackType: Instrument, Format: Duo, a dynamic Latin drums and percussion track.
```

```text
TrackType: Instrument, an epic solo electric guitar track, live-recorded in a vintage studio.
```

## 3. 器乐与氛围音乐（Music）

适合纯器乐、氛围音乐或配乐草稿（不需要清晰唱词时）。

### 推荐标签

- `TrackType: Music, VocalType: Instrumental` — 通常能得到更高音质、语义更连贯的器乐成品；
- `Genre: Funk` — 可指定多个流派或跨流派混搭（如 `Genre: Funk, Genre: Jazz`）；
- `Instruments: Guitar, Saxophone, Bass, Piano` — 明确核心配器清单。

### 核心要素

- **流派（Genre）**、**乐器与各自音色/演奏感（Instruments）**、**情绪与能量（Mood & energy）**、**速度（BPM，如 `120 BPM`）**；
- 配合 1–3 句描述编配推进、节奏律动、段落起伏与制作质感（如模拟设备、磁带温暖感）。

### 官方示例

```text
TrackType: Music, VocalType: Instrumental, A triumphant and stylish UK bass-flavoured tech-house tune that evokes feelings of the last tune played in a DJ set. The pumping four-to-the-floor kick is supported by an 808 bass that is syncopated. There are gliding emotional synth leads that build sections to their climax. Playful stabs and chops support the rhythm of the drums in sections. There is a beautiful gospel house piano that plays in the drop, giving the track a euphoric feeling.
```

```text
TrackType: Music, VocalType: Instrumental, A funky hip hop instrumental with live recorded instrumentation that has the vibe of a 70's TV show theme. The rhythm guitar strums lightly in the background, the lead guitar occasionally delivers jagged flanger-effected chords and phrases, and abstract sounds punctuate the beat with character. A close-mic'd electric piano plays hard with nostalgic supporting chords, flute glides over the beat adding an exciting texture, and the drums are full of swing and old school flavour. The production has a warm, textured sound associated with analogue gear and tape.
```

## 提交与汇报

- 一次只提交一条；需要对比时换 `seed` 或调整提示词/时长逐个提交，并在 `note` 写清区别（例如 `seed=2 缩短至 4 秒`）；
- 汇报时给出 `run_id`、`seed`、`duration_seconds` 与实际提交的完整 `prompt`；
- 没有听音能力时不编造听感结论，请用户在 Playground 页面试听确认。
