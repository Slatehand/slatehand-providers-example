"""将同步 Images API 转为可观察的本机任务。只持久化终态，避免重启时重发计费请求。"""

from __future__ import annotations

import base64
import hashlib
import re
from collections import OrderedDict
from contextlib import suppress
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4

from core.media_assets import MEDIA_EXTENSION, validate_media_bytes
from core.model_providers.boundary import (
    ArtifactDescriptor,
    GenerationObservation,
    GenerationPhase,
    ModelProviderError,
    ProviderHandle,
)
from core.model_providers.http import HttpTransport
from core.model_providers.recipe import MediaInput, RecipeRequest

from .manifest import MANIFEST

ENDPOINT = "https://api.openai.com/v1/images"
# 约 1.2 MP，宽高均为 16 的倍数，竖构图交换宽高。
_LANDSCAPE = {
    "1:1": (1024, 1024),
    "16:9": (1536, 864),
    "2:1": (1536, 768),
    "3:2": (1344, 896),
    "4:3": (1280, 960),
    "5:4": (1200, 960),
    "21:9": (1680, 720),
    "3:1": (1920, 640),
}
_ERRORS = {
    "authentication_failed": "OpenAI 认证失败，请检查本机 API Key。",
    "permission_denied": "OpenAI 拒绝访问，请检查项目和模型权限。",
    "rate_limit": "OpenAI 限流或额度不足，请检查配额与余额。",
    "request_rejected": "OpenAI 拒绝了图片请求，请检查提示词、输入图片和模型设置。",
    "transport_error": "OpenAI 请求超时或连接中断，无法确认是否已计费。",
    "service_error": "OpenAI 图片服务暂时不可用。",
    "invalid_response": "OpenAI 未返回有效的 PNG 图片。",
    "interrupted": "本机图片任务中断，未自动重发 OpenAI 请求。",
    "image_failed": "OpenAI 图片处理失败。",
}


def _size(ratio: str) -> str:
    if ratio in _LANDSCAPE:
        width, height = _LANDSCAPE[ratio]
    else:
        height, width = _LANDSCAPE[":".join(reversed(ratio.split(":")))]
    return f"{width}x{height}"


def _multipart(fields: dict[str, str], images: tuple[MediaInput, ...]) -> tuple[bytes, str]:
    boundary = uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode()
        )
    for index, image in enumerate(images, 1):
        filename = f"input-{index}.{MEDIA_EXTENSION[image.media_type]}"
        parts.extend(
            (
                (
                    f'--{boundary}\r\nContent-Disposition: form-data; name="image[]"; '
                    f'filename="{filename}"\r\nContent-Type: {image.media_type}\r\n\r\n'
                ).encode(),
                image.content,
                b"\r\n",
            )
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _generate(http: HttpTransport, request: RecipeRequest) -> bytes:
    fields = {
        "model": request.setting("model"),
        "quality": request.setting("quality"),
        "prompt": request.param("prompt"),
        "size": _size(request.param("aspect_ratio")),
        "output_format": "png",
    }
    images = request.slot("source_image") + request.slot("reference_image")
    if images:
        body, content_type = _multipart(fields, images)
        response = http.request(
            "POST", f"{ENDPOINT}/edits", content=body, content_type=content_type, timeout=600
        )
    else:
        response = http.request("POST", f"{ENDPOINT}/generations", json_body=fields, timeout=600)
    # 认证错误正文可能包含密钥片段，外部响应和异常原文一律不持久化。
    if response.status != 200:
        code = {401: "authentication_failed", 403: "permission_denied", 429: "rate_limit"}.get(
            response.status, "service_error" if response.status >= 500 else "request_rejected"
        )
        raise ModelProviderError(code, _ERRORS[code])
    try:
        data = response.json_object()["data"]
        if not isinstance(data, list) or len(data) != 1:
            raise ValueError
        image = base64.b64decode(data[0]["b64_json"], validate=True)
        validate_media_bytes("image/png", image)
        return image
    except (KeyError, TypeError, ValueError) as exc:
        raise ModelProviderError("invalid_response", _ERRORS["invalid_response"]) from exc


class OpenAIImageProvider:
    plugin_id = MANIFEST.plugin_id
    plugin_version = MANIFEST.plugin_version

    def __init__(self, directory: Path, http: HttpTransport) -> None:
        self._directory = directory
        self._http = http
        self._lock = Lock()
        self._queued: OrderedDict[Path, RecipeRequest] = OrderedDict()
        self._running: set[Path] = set()
        self._workers = 0

    def submit_recipe(self, request: RecipeRequest) -> ProviderHandle:
        MANIFEST.recipe(request.recipe_id)
        for image in request.slot("source_image") + request.slot("reference_image"):
            validate_media_bytes(image.media_type, image.content)
            if len(image.content) > 32 * 1024 * 1024:
                raise ValueError("OpenAI 单张输入图片不能超过 32 MiB。")
        job = self._directory / uuid4().hex
        job.mkdir(parents=True, mode=0o700)
        with self._lock:
            self._queued[job] = request
            if self._workers < 4:
                Thread(target=self._work, daemon=True, name="openai-image").start()
                self._workers += 1
        return ProviderHandle(self.plugin_id, self.plugin_version, job.name)

    def _work(self) -> None:
        while True:
            with self._lock:
                if not self._queued:
                    self._workers -= 1
                    return
                job, request = self._queued.popitem(last=False)
                self._running.add(job)
            try:
                self._run_job(job, request)
            finally:
                with self._lock:
                    self._running.remove(job)

    def _run_job(self, job: Path, request: RecipeRequest) -> None:
        temp = job / "output.tmp"
        try:
            image = _generate(self._http, request)
            temp.write_bytes(image)
            with self._lock:
                if not (job / "cancelled").exists():
                    temp.replace(job / "output.png")
                    return
        except Exception as exc:
            code = exc.code if isinstance(exc, ModelProviderError) else "image_failed"
            # 磁盘写入失败时也要继续处理队列；无终态文件的任务会显示为中断。
            with self._lock, suppress(OSError):
                if not (job / "cancelled").exists():
                    (job / "error").write_text(code if code in _ERRORS else "image_failed")
        with suppress(OSError):
            temp.unlink(missing_ok=True)

    def _job(self, handle: ProviderHandle) -> Path:
        if (
            handle.plugin_id != self.plugin_id
            or handle.plugin_version != self.plugin_version
            or not isinstance(handle.external_id, str)
            or not re.fullmatch("[0-9a-f]{32}", handle.external_id)
            or not (self._directory / handle.external_id).is_dir()
        ):
            raise ModelProviderError("invalid_handle", "OpenAI 图片任务句柄无效。")
        return self._directory / handle.external_id

    def observe(self, handle: ProviderHandle) -> GenerationObservation:
        job = self._job(handle)
        with self._lock:
            return self._observe(job)

    def _observe(self, job: Path) -> GenerationObservation:
        if (job / "cancelled").exists():
            return GenerationObservation(GenerationPhase.CANCELLED, 0, "已取消本机图片任务。")
        if (job / "output.png").exists():
            content = (job / "output.png").read_bytes()
            artifact = ArtifactDescriptor(
                "image", "image/png", len(content), hashlib.sha256(content).hexdigest()
            )
            return GenerationObservation(GenerationPhase.SUCCEEDED, 1, "图片已生成。", artifact)
        if job in self._queued:
            return GenerationObservation(GenerationPhase.QUEUED, 0, "等待提交 OpenAI 图片任务。")
        error = job / "error"
        if error.is_file():
            code = error.read_text()
            if code not in _ERRORS:
                code = "image_failed"
        elif job in self._running:
            return GenerationObservation(GenerationPhase.RUNNING, 0, "OpenAI 正在处理图片。")
        else:
            code = "interrupted"
        return GenerationObservation(GenerationPhase.FAILED, 0, _ERRORS[code], error_code=code)

    def cancel(self, handle: ProviderHandle) -> GenerationObservation:
        job = self._job(handle)
        with self._lock:
            state = self._observe(job)
            if state.phase not in (GenerationPhase.QUEUED, GenerationPhase.RUNNING):
                return state
            (job / "cancelled").touch()
            self._queued.pop(job, None)
            return self._observe(job)

    def read_artifact(self, handle: ProviderHandle, artifact_id: str) -> bytes:
        path = self._job(handle) / "output.png"
        if artifact_id != "image" or not path.is_file():
            raise ModelProviderError("artifact_unavailable", "OpenAI 图片不可用。")
        return path.read_bytes()
