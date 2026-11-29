# MOSS-SoundEffect v2.0

Playground「文字生成音效」通过 `moss_soundeffect.generate` 提交 1–1000 字的中英描述、0.1–30 秒时长和 Seed。
在 Provider 设置选择本地 Windows 或 Colab G4。节点按任务句柄回收 WAV。

插件使用受认证的 `/moss-soundeffect/generations`，并从 `/audio/<artifact_id>` 读取产物。
模型服务固定 BF16 和 100 步，输出 48 kHz 单声道 PCM16。Windows 使用 WSL 已部署的 ModelScope 权重。
Colab 从固定的 Hugging Face 快照下载并校验。
