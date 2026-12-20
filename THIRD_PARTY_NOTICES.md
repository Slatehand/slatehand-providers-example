# 第三方来源说明

本仓库自身代码与文档以 Apache License 2.0 发布（见根目录 `LICENSE`）。下列第三方材料按各自许可证使用，
不因随本仓库分发而改为 Apache-2.0。

## MiniMax H3 官方 Prompt Skill

- 上游仓库：https://github.com/MiniMax-AI/MiniMax-H3（`skills/h3-prompt-writing/`）
- 固定版本：`a107547fa669c509b8e6363fe18378d46ab3066c`
- 上游许可证：MiniMax H3 Community License Agreement（全文见本仓库路径下的 `LICENSE`）
- 本仓库路径：`slatehand_providers/plugins/minimax_h3/skills/h3-prompt-writing/`

`references/base-en.txt`、`references/ref-en.txt` 与 `SKILL.md` 在上游基础上做了修改（正文默认用英语，用户指定语言优先、
音效必写、默认不生成非画内配乐，以及 Slatehand 的导演边界、正面描述优先、旁白隔离与对白音频显式引用规则），`agents/openai.yaml` 未修改，
`references/cinematic-video-prompting.md` 为 Slatehand 独立编写。逐文件修改说明与上游要求的版权声明见同目录
`NOTICE`。该协议对适用地区、使用限制和高收入商用另有约定，使用者须自行遵守。

## SeedVR2 私有部署依赖

- 上游实现：https://github.com/itontonpi/seedvr2
- 上游许可证：Apache License 2.0
- 权重镜像：https://www.modelscope.cn/models/numz/SeedVR2_comfyUI 、https://huggingface.co/numz/SeedVR2_comfyUI
- 使用范围：私有 Windows 与 Colab 模型服务的外部运行时

本仓库不包含 SeedVR2 上游源码或模型权重，只包含独立编写的模型级 HTTP 插件、严格请求构造和
常驻 worker 启动适配。部署者仍须分别遵守上游实现与模型权重页面声明的许可证和使用条件。

## YuE2 私有部署依赖

- 上游实现：https://github.com/multimodal-art-projection/YuE（`yue2_infer` 0.1.5）
- 上游许可证：代码 Apache License 2.0；`m-a-p/YuE2-3B` 与 `m-a-p/YuE2-Vae` 权重为 CC BY-NC 4.0 附加创作者许可
  （见权重仓库 `LICENSE`）
- 权重镜像：https://www.modelscope.cn/models/m-a-p/YuE2-3B 、https://www.modelscope.cn/models/m-a-p/YuE2-Vae
- 使用范围：私有 Windows 与 Colab 模型服务的外部运行时，仅 Playground 歌曲生成

本仓库不包含 YuE2 上游源码、推理包或模型权重，只包含独立编写的模型级 HTTP 插件、严格请求构造和
一次性 worker 启动适配。部署者仍须遵守权重许可证的非商用与署名条件。

## YuE2 官方 Agent Skill

- 上游仓库：https://github.com/multimodal-art-projection/YuE（`skills/yue2-music/`）
- 固定版本：`1116bea76032bee5668e5f097294d082fa0b84f0`
- 上游许可证：Apache License 2.0（全文见本仓库路径下的 `LICENSE`）
- 本仓库路径：`slatehand_providers/plugins/yue2/skills/yue2-song-writing/`

`SKILL.md` 由 Slatehand 用中文改写：只保留风格描述与分段歌词的写法，删除本地安装、脚本、乐谱编辑、翻唱与听感对比
流程，增加 Playground 参数映射与能力边界；风格示例原样取自上游 `assets/prompt.json`。逐项修改说明见同目录 `NOTICE`。

## YuE2 官方纯音乐转谱脚本

- 上游仓库：https://github.com/multimodal-art-projection/YuE（`skills/yue2-music/instrumental/scripts/`）
- 固定版本：`1116bea76032bee5668e5f097294d082fa0b84f0`
- 上游许可证：MIT License，Copyright (c) 2026 yue2-music contributors（全文见本仓库路径下的 `LICENSE`）
- 本仓库路径：`default_model_providers_implement/yue2_instrumental/`

`abc_tools.py`、`compile_score.py`、`common.py`、`instrumentalize.py` 按字节原样保留，未修改；只由私有模型服务的
`yue2_worker.py` 在纯音乐请求中调用 `convert_score`。同目录 `README.md` 由 Slatehand 编写。

## whisper.cpp ASR 依赖

- 上游实现：https://github.com/ggml-org/whisper.cpp
- 上游许可证：MIT License
- 默认模型：`ggml-large-v3-turbo-q5_0.bin`
- 模型来源：https://huggingface.co/ggerganov/whisper.cpp
- 使用范围：Mac 和 Colab 的 Reference Voice 中英文转写服务

本仓库不包含 whisper.cpp 源码、二进制或模型权重，只包含独立 HTTP Provider adapter、
人类 UI 触发入口与启动配置。识别文字是可编辑候选，不作为未经确认的项目事实。

## Qwen Image 2.1 官方提示词模板与 NoctQ V4 权重

- 上游仓库：https://github.com/QwenLM/Qwen-Image-2.1
- 上游文件：`prompt_rewrite/prompts/system_prompt_t2i.txt`、`prompt_rewrite/prompts/system_prompt_edit.txt`
- 固定版本：`7307809d2c9d582be700a1b9b04d393fc9cdf865`
- 上游许可证：Qwen RESEARCH LICENSE AGREEMENT（仅限非商业的研究与评估用途；分发须附协议副本、NOTICE 与修改说明）
- 本仓库路径：`slatehand_providers/plugins/qwen_image/skills/qwen-image-prompt-writing/references/t2i-en.txt`、`edit-en.txt`
- SHA-256：`t2i-en.txt` `a77c9a06c59b120741141d9514b95682bb8761d02bec49ca61def7b2b3d9fb99`；
  `edit-en.txt` `e378fea686a1431581ba4c654d332ae96adad633f144ae738ec8ce9c4fd66439`

两个模板按字节原样引入，Slatehand 的适配规则写在同目录 `SKILL.md`，不修改原文；协议全文与上游要求的
版权声明见 `slatehand_providers/plugins/qwen_image/skills/qwen-image-prompt-writing/` 下的 `LICENSE` 与 `NOTICE`。
这两个模板只可用于非商业用途，商用须另行取得 Qwen 授权。Windows 与 Colab 服务使用的 NoctQ V4
（`NoctQ_V4_int8_convrot.safetensors`）是 Qwen Image 2.1 的 Civitai 社区微调权重，本仓库不包含
任何 Qwen 权重。Colab 从 https://huggingface.co/Noctaluna/Noct-Q-Uncensored-Qwen-Image-2.1 与
https://huggingface.co/Comfy-Org/Qwen-Image-2.1 下载固定版本。

Slatehand 独立编写的适配层将参考图写作规则统一到全局 `slatehand-image-prompt-writing`：
逐图说明用途、正文显式引用插件标签、引用说明不含文件名；Qwen 专用层保留 `<imageN>`、单图“图片”与画幅约定。
上述调整不修改两个上游模板原文或许可证。

## Stable Audio 3 官方 Prompt Guide

- 上游仓库：https://github.com/Stability-AI/stable-audio-3（`docs/guides/prompting.md`）
- 固定版本：`4007b6f2987bcb760626c2b4ae3e3541753984e9`
- 上游许可证：MIT License，Copyright (c) 2026 Stability AI（全文见本仓库路径下的 `LICENSE`）
- 本仓库路径：`slatehand_providers/plugins/stable_audio_3/skills/stable-audio-3-prompt-writing/`

`SKILL.md` 由 Slatehand 用中文改写：保留针对 `medium` 模型的通用原则，以及音效/采样、独奏乐器/分轨、器乐与氛围音乐的写作要素、AudioSparx 标签与英文示例；删除 Playground 未暴露的 Gradio 界面、无条件空提示词、Audio-to-Audio、Inpainting 与 Continuation 流程，补充 Playground 参数映射、能力边界与提交汇报规则。逐项修改说明见同目录 `NOTICE`。

## Colab 额外运行时

- IndexTTS2.5：https://github.com/index-tts/index-tts 与 https://huggingface.co/IndexTeam/IndexTTS-2.5 。
  运行时依赖 w2v-bert-2.0、CAMPPlus 和 BigVGAN。模型来源和固定版本见 Colab 安装脚本。
- Stable Audio 3：https://github.com/Stability-AI/stable-audio-3 与 https://huggingface.co/stabilityai/stable-audio-3-medium 。
  Medium 权重由 Hugging Face 根据 Stability AI Community License 授权下载。
- Demucs：https://github.com/facebookresearch/demucs ，MIT License，使用上游发布的 htdemucs 权重。

这些依赖在部署时从各上游安装，本仓库分发安装与调用代码。

## HunyuanVideo-Foley XXL 私有部署依赖

- 上游实现：[Tencent-Hunyuan/HunyuanVideo-Foley](https://github.com/Tencent-Hunyuan/HunyuanVideo-Foley)
  `df7b005b5023df2a9b73e1d66dd51d452799884e`
- XXL 权重：[tencent/HunyuanVideo-Foley](https://huggingface.co/tencent/HunyuanVideo-Foley)
  `3abd4e833b95b8db0fc9c687afc52483a48e9a97`
- 上游许可证：[Tencent Hunyuan Community License Agreement](https://github.com/Tencent-Hunyuan/HunyuanVideo-Foley/blob/main/LICENSE)
- 部署依赖包含 SigLIP2 与 CLAP 编码器，固定版本见 Colab 安装脚本。

上游实现和权重由 Windows WSL 与 Colab 部署环境读取。本仓库分发独立编写的 HTTP 插件和推理适配代码。

## MiniMax H3 Weapon Combat LoRA V1

模型作者为 JOKER141，权重以原始文件按需下载，仓库分发独立编写的适配代码与提示词指导。
固定版本 `5979d9fac7937fd2f5204e1613fa508253d856e5`。模型卡列出的许可证为 MiniMax H3 Community License Agreement。
[上游模型卡、作者示例与使用建议](https://huggingface.co/JOKER141/MiniMax-H3-Weapon-Combat-LoRA/tree/5979d9fac7937fd2f5204e1613fa508253d856e5) · [协议全文](slatehand_providers/plugins/minimax_h3/skills/h3-prompt-writing/LICENSE)


## SVG 渲染镜像

镜像在本机通过 Node 与 Debian 包管理器安装 Playwright Core（Apache-2.0）、Chromium、FFmpeg 和 Noto 字体。仓库保存构建配方和 Slatehand 渲染代码。软件包自带的许可证随安装进入镜像。
