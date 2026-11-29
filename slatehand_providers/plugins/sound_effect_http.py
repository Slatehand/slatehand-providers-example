"""两个文字生成音效模型共用的异步 HTTP 协议。"""

from __future__ import annotations

from urllib.parse import quote

from core.model_providers.boundary import (
    ArtifactDescriptor,
    GenerationObservation,
    GenerationPhase,
    ModelProviderError,
    ProviderHandle,
)
from core.model_providers.http import HttpTransport, UrllibTransport, require_keys, require_success


class SoundEffectHttpProvider:
    plugin_id: str
    plugin_version: int
    _service: str
    _label: str

    def __init__(self, endpoint: str, transport: HttpTransport | None = None) -> None:
        self._generations = f"{endpoint.rstrip('/')}/{self._service}/generations"
        self._http = transport or UrllibTransport()

    def _submit_audio(self, prompt: str, duration: float, seed: int) -> ProviderHandle:
        data = require_success(
            self._http.request(
                "POST",
                f"{self._generations}",
                json_body={
                    "prompt": prompt,
                    "duration_seconds": duration,
                    "seed": seed,
                },
            ),
            {202},
        )
        require_keys(data, required={"generation_id"})
        task_id = data["generation_id"]
        if not isinstance(task_id, str) or not task_id:
            raise ModelProviderError("invalid_response", f"{self._label} generation_id 不合法。")
        return ProviderHandle(self.plugin_id, self.plugin_version, task_id)

    def observe(self, handle) -> GenerationObservation:
        task_id = self._id(handle)
        data = require_success(
            self._http.request("GET", f"{self._generations}/{quote(task_id)}"),
            {200},
        )
        require_keys(
            data,
            required={"stage", "progress", "message"},
            optional={"audio", "error_code", "retryable"},
        )
        phase = {
            "queued": GenerationPhase.QUEUED,
            "generating": GenerationPhase.RUNNING,
            "done": GenerationPhase.SUCCEEDED,
            "failed": GenerationPhase.FAILED,
            "cancelled": GenerationPhase.CANCELLED,
        }.get(data["stage"])
        if phase is None:
            raise ModelProviderError("invalid_response", f"{self._label} stage 不合法。")
        artifact = (
            _audio(data.get("audio"), self._label) if phase is GenerationPhase.SUCCEEDED else None
        )
        return GenerationObservation(
            phase,
            float(data["progress"]),
            str(data["message"]),
            artifact,
            str(data.get("error_code") or "text_to_audio_failed")
            if phase is GenerationPhase.FAILED
            else None,
            bool(data.get("retryable", False)),
        )

    def cancel(self, handle) -> GenerationObservation:
        task_id = self._id(handle)
        require_success(
            self._http.request(
                "PUT",
                f"{self._generations}/{quote(task_id)}/abort",
            ),
            {202, 409},
        )
        return self.observe(handle)

    def read_artifact(self, handle, artifact_id: str) -> bytes:
        task_id = self._id(handle)
        response = self._http.request(
            "GET",
            f"{self._generations}/{quote(task_id)}/audio/{quote(artifact_id, safe='')}",
        )
        if response.status != 200:
            raise ModelProviderError("artifact_unavailable", "文生音频产物不可用。")
        return response.body

    def _id(self, handle) -> str:
        if (handle.plugin_id, handle.plugin_version) != (self.plugin_id, self.plugin_version):
            raise ModelProviderError("invalid_handle", f"调用句柄不属于 {self._label} 插件。")
        return handle.external_id


def _audio(value: object, label: str) -> ArtifactDescriptor:
    if not isinstance(value, dict):
        raise ModelProviderError("invalid_response", f"{label} 完成响应缺少 audio。")
    require_keys(
        value,
        required={"id", "mime", "bytes", "sha256"},
        optional={"duration_seconds"},
    )
    return ArtifactDescriptor(
        str(value["id"]),
        str(value["mime"]),
        int(value["bytes"]),
        str(value["sha256"]),
        None if value.get("duration_seconds") is None else float(value["duration_seconds"]),
    )
