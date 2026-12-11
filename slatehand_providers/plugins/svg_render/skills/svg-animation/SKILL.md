---
name: svg-animation
description: 为 Slatehand Segment 制作 SVG 信息动画，渲染为可审核的 MP4 候选。
---

读取目标 Segment 的 `video_prompt` 工作集。若当前为生成式视频，先用 `set_video_recipe` 选择 `render_options` 中的 SVG recipe，再读取当前工作集。

按 `context.duration_seconds` 和 `context.aspect_ratio` 设计动画。选择匹配的 `viewBox`，例如横屏 `0 0 1280 720`。用 `context.narration` 的剧本文字和 Scene 内起点编排画面。每个 Segment 的动画从 0 秒开始，文字与图表应留足阅读时间。用 SMIL 的 `animate`、`animateTransform` 或 CSS `@keyframes`。确保第 0 帧和最后一帧符合剪辑意图。

用一个独立的 `<svg xmlns="http://www.w3.org/2000/svg" viewBox="…">` 文档。可将项目中的图片绑定到 `bindings.images`，并在 `<image href="…">` 中填写工作集的素材标签。标签随绑定顺序编号。内嵌 CSS、路径、文字、渐变均可直接使用。动画无需外部脚本或字体文件。渲染器内置 Noto 字体，中文可用 `Noto Sans CJK SC`。

通过 `save_video_prompt` 保存 `recipe_inputs.params.composition_source`，`prompt_text` 填空字符串。保存后按用户授权用 `generate_media(kind="video")` 渲染。完成后把候选交给用户审核、选片并继续 Scene 成片。
