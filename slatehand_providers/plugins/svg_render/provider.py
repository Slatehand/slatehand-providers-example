from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
from contextlib import suppress
from pathlib import Path
from threading import RLock
from uuid import uuid4

from core.model_providers.boundary import (
    ArtifactDescriptor,
    GenerationObservation,
    GenerationPhase,
    ModelProviderError,
    ProviderHandle,
)
from core.model_providers.manifest import COMPOSITION_SOURCE
from core.model_providers.recipe import RecipeRequest

PLUGIN_ID = "svg_render"
IMAGE = "slatehand-svg-render:1"
ARTIFACT_ID = "video"
DIMENSIONS = {"16:9": (3840, 2160), "9:16": (2160, 3840), "2:1": (3840, 1920)}
_IMAGE_LIMIT = 24 * 1024 * 1024
_JOB_ID = re.compile(r"[0-9a-f]{32}")
_ERRORS = {
    "invalid_svg": "源码须为有效的独立 SVG 文档，可使用 SMIL 和 CSS 动画。",
    "invalid_material": "SVG 图片未能读取，请检查是否绑定素材及使用正确的图片序号。",
    "render_timeout": "SVG 渲染超时，请缩短动画或简化画面。",
    "render_failed": "SVG 渲染失败，请检查源码或本机渲染环境。",
}


class SvgRenderProvider:
    plugin_id = PLUGIN_ID
    plugin_version = 2
    legacy_plugin_versions = (1,)

    def __init__(self, directory: Path):
        self._directory = directory.resolve()
        self._lock = RLock()

    def submit_recipe(self, request: RecipeRequest) -> ProviderHandle:
        params = dict(request.params)
        source = params[COMPOSITION_SOURCE]
        if not source.strip():
            raise ValueError("请先填写 SVG 动画源码。")
        images = dict(request.inputs)["images"]
        if sum(len(item.content) for item in images) > _IMAGE_LIMIT:
            raise ValueError("SVG 绑定图片合计不能超过 24 MiB。")
        width, height = DIMENSIONS[params["aspect_ratio"]]
        frames = math.ceil(params["duration"] * 30)
        job_id = uuid4().hex
        job = self._directory / job_id
        container = self._container(job_id)
        try:
            job.mkdir(mode=0o700, parents=True)
            inputs = job / "input"
            inputs.mkdir()
            output = job / "output"
            output.mkdir()
            output.chmod(0o777)
            (inputs / "animation.svg").write_text(source, encoding="utf8")
            (inputs / "job.json").write_text(
                json.dumps(
                    {
                        "width": width,
                        "height": height,
                        "frames": frames,
                        "images": [item.media_type for item in images],
                    }
                ),
                encoding="utf8",
            )
            for index, item in enumerate(images, start=1):
                (inputs / f"image-{index}").write_bytes(item.content)
            started = self._docker(
                "run",
                "-d",
                "--name",
                container,
                "--pull",
                "never",
                "--init",
                "--network",
                "none",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--cpus",
                "2",
                "--memory",
                "1536m",
                "--pids-limit",
                "192",
                "--log-driver",
                "none",
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size=256m",
                "--mount",
                f"type=bind,source={inputs},target=/input,readonly",
                "--mount",
                f"type=bind,source={output},target=/output",
                IMAGE,
            )
            if started.returncode:
                raise ModelProviderError(
                    "render_unavailable",
                    "无法启动 SVG 渲染容器。"
                    "请确认本机 Docker 已启动，并已构建 slatehand-svg-render:1。",
                    retryable=True,
                )
        except Exception:
            # Docker 调用失败时同时回收可能已经创建的容器。
            if job.is_dir():
                with suppress(ModelProviderError):
                    self._docker("rm", "-f", container)
                shutil.rmtree(job)
            raise
        return ProviderHandle(self.plugin_id, self.plugin_version, job_id)

    def observe(self, handle: ProviderHandle) -> GenerationObservation:
        with self._lock:
            job = self._job(handle)
            terminal = job / "result"
            if terminal.exists():
                return self._observation(job, terminal.read_text(encoding="utf8"))
            container = self._container(handle.external_id)
            result = self._docker("inspect", "--format", "{{json .State}}", container)
            if result.returncode:
                if "No such" in result.stderr:
                    status = (
                        "succeeded" if (job / "output" / "duration").is_file() else "render_failed"
                    )
                    return self._finish(job, container, status)
                raise ModelProviderError(
                    "render_unavailable", "无法查询本机 SVG 渲染任务。", retryable=True
                )
            state = json.loads(result.stdout)
            if state["Running"]:
                return GenerationObservation(GenerationPhase.RUNNING, 0.5, "正在渲染 SVG 动画。")
            output = job / "output"
            if state["ExitCode"] == 0 and (output / "duration").is_file():
                status = "succeeded"
            elif state["ExitCode"] in {124, 137} and not state.get("OOMKilled"):
                status = "render_timeout"
            else:
                error = output / "error"
                value = ""
                if error.is_file():
                    with open(error, "rb", opener=_secure_open) as stream:
                        value = stream.read(128).decode("utf8", errors="replace")
                status = value if value in _ERRORS else "render_failed"
            return self._finish(job, container, status)

    def cancel(self, handle: ProviderHandle) -> GenerationObservation:
        with self._lock:
            latest = self.observe(handle)
            if latest.phase is not GenerationPhase.RUNNING:
                return latest
            job = self._job(handle)
            container = self._container(handle.external_id)
            stopped = self._docker("kill", container)
            if stopped.returncode:
                latest = self.observe(handle)
                if latest.phase is not GenerationPhase.RUNNING:
                    return latest
                raise ModelProviderError(
                    "render_unavailable", "无法取消 SVG 渲染。", retryable=True
                )
            return self._finish(job, container, "cancelled")

    def read_artifact(self, handle: ProviderHandle, artifact_id: str) -> bytes:
        job = self._job(handle)
        if (
            artifact_id != ARTIFACT_ID
            or self.observe(handle).phase is not GenerationPhase.SUCCEEDED
        ):
            raise ValueError("SVG 渲染产物不存在。")
        with open(job / "output" / "video.mp4", "rb", opener=_secure_open) as stream:
            return stream.read()

    def _finish(self, job: Path, container: str, status: str) -> GenerationObservation:
        observation = self._observation(job, status)
        result = self._docker("rm", container)
        if result.returncode and "No such" not in result.stderr:
            raise ModelProviderError(
                "render_unavailable", "无法回收 SVG 渲染容器。", retryable=True
            )
        temporary = job / "result.tmp"
        temporary.write_text(status, encoding="utf8")
        temporary.replace(job / "result")
        shutil.rmtree(job / "input", ignore_errors=True)
        return observation

    def _observation(self, job: Path, status: str) -> GenerationObservation:
        if status == "succeeded":
            video = job / "output" / "video.mp4"
            with open(video, "rb", opener=_secure_open) as stream:
                sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
                size = os.fstat(stream.fileno()).st_size
            with open(job / "output" / "duration", "rb", opener=_secure_open) as stream:
                duration = float(stream.read(64))
            if not 0.2 <= duration <= 30.1:
                raise ValueError("SVG 视频产物时长不合法。")
            artifact = ArtifactDescriptor(ARTIFACT_ID, "video/mp4", size, sha256, duration)
            return GenerationObservation(
                GenerationPhase.SUCCEEDED, 1.0, "SVG 动画已渲染。", artifact
            )
        if status == "cancelled":
            return GenerationObservation(GenerationPhase.CANCELLED, 0.0, "已取消 SVG 渲染。")
        return GenerationObservation(
            GenerationPhase.FAILED, 0.0, _ERRORS[status], error_code=status, retryable=True
        )

    def _job(self, handle: ProviderHandle) -> Path:
        if (
            handle.plugin_id != self.plugin_id
            or handle.plugin_version not in (self.plugin_version, *self.legacy_plugin_versions)
            or not _JOB_ID.fullmatch(handle.external_id)
        ):
            raise ValueError("SVG 渲染任务句柄不合法。")
        path = self._directory / handle.external_id
        if not path.is_dir():
            raise ModelProviderError("render_job_missing", "SVG 渲染任务不存在。", retryable=True)
        return path

    @staticmethod
    def _container(job_id: str) -> str:
        return f"slatehand-svg-{job_id}"

    @staticmethod
    def _docker(*arguments: str) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                ["docker", *arguments], capture_output=True, text=True, timeout=15, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ModelProviderError(
                "render_unavailable", "无法连接本机 Docker 渲染环境。", retryable=True
            ) from exc


def _secure_open(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW)
