# OpenAI 图片 API

将密钥放在 Provider 仓库的 `var/secrets/openai-api-key`，配置后重启 Core。
插件由项目和 Playground 共用，默认模型为 `gpt-image-2.6-sunburst`，画质为中。
「Provider 设置」还可选择 `gpt-image-2.6-flare` 或 `gpt-image-2`，画质有自动、低、中、高四档。

- `openai_image.generate` 接受 0 至 5 张参考图。纯文字用 `/v1/images/generations`，有参考图时用 `/v1/images/edits`。
- `openai_image.edit` 需要 1 张底图，可附加 0 至 4 张参考图。按底图、参考图顺序提交给 `/v1/images/edits`。
- 输入图按顺序对应 `<Picture1>`、`<Picture2>` 等。接受 PNG、JPEG、WebP，每张最多 32 MiB。提示词上限 20000 字符。
- 画幅映射到宽高均为 16 的倍数的画布，例如 16:9 为 1536×864，2:1 为 1536×768。每次返回一张 PNG。

插件在 Core 所在主机排队，最多并发 4 个请求。取消排队任务会阻止发送。取消已发送的任务只丢弃本机结果，仍可能计费。
运行目录 `openai-image/` 按句柄保存 PNG 或终态标记，已完成的任务重启后仍可读取。
重启会中断未完成的任务，插件不会自动重发。超时或中断后请先核对用量再手动重试。
