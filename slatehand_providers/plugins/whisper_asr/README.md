# Whisper ASR Provider

该插件连接独立运行的 `whisper.cpp` HTTP server，将 WAV 提交为中英文转写请求。返回文字是可编辑候选，不会直接写入项目业务 authority；用户确认并提交
Breeze Voice Clone / Direction 时，`reference_transcript` 才随 Generation 持久化。

模型、Metal、权重和服务进程属于 Provider 部署，不进入 Core 或项目 JSON。

`manifest.py` 声明槽位与参数，`plugin.py` 提供安装工厂。实现通过 `execute_recipe` 同步返回文字。

Scene 字幕通过同一 recipe 的 `execute_timed_recipe` 请求带时间码的分段。Mac HTTP server 使用
`verbose_json`，Colab 模型服务通过带 `timestamps=true` 的已认证请求返回秒级起止时间。普通转写继续返回纯文字。
