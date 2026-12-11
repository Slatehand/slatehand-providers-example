# SVG 动画渲染

`svg_render.svg` 实现 `video.render`。插件提交 SVG、画幅、时长与最多 6 张 PNG、JPEG 或 WebP 图片。
SVG 引用绑定资源时使用 `https://slatehand-materials.invalid/image-1` 等标签。该地址由 Chromium 在本次渲染内映射到受控输入字节。Chromium 按项目画幅选用短边 720 像素的画布，从第 0 帧开始按 30 fps 固定采样 SMIL 和 CSS 动画，FFmpeg 生成静音 H.264 MP4 和真实时长。

按 [根目录说明](../../../README.md#svg-程序化渲染) 构建镜像后，插件用 Docker 为每次任务启动无网络、只读根文件系统的容器。容器只挂载当前任务的输入和输出，并限制 CPU、内存、进程数和运行时间。浏览器仅加载 SVG、自带字体和绑定图片，源码中只有标记、样式和动画。容器退出后，插件归档观察状态并回收容器。句柄和产物留在该 bundle 的 `svg-render/` 运行目录，使 Core 重启后仍可继续观察与收回 MP4。
