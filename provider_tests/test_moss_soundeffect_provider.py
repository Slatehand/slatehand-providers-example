from __future__ import annotations

import threading
import time
import wave
from pathlib import Path

import pytest
from core.model_providers.boundary import GenerationPhase, ModelProviderError, ProviderHandle

from default_model_providers_implement import server as server_module
from default_model_providers_implement.moss_soundeffect_worker import load_request
from default_model_providers_implement.request_builders import prepare_moss_soundeffect
from default_model_providers_implement.resource_manager import RunResult
from default_model_providers_implement.strict_json import RequestError
from slatehand_providers.plugins.moss_soundeffect.provider import (
    MossSoundEffectProvider,
    MossSoundEffectRequest,
)


@pytest.mark.parametrize("seconds", [0, 30.01, float("nan"), True])
def test_duration_range_is_enforced_by_both_boundaries(seconds):
    with pytest.raises(ValueError, match="时长"):
        MossSoundEffectRequest("风声", seconds, 2)
    with pytest.raises(RequestError, match="duration_seconds"):
        prepare_moss_soundeffect({"prompt": "风声", "duration_seconds": seconds, "seed": 2})


def test_moss_service_route_round_trips_wav_and_task_handle(tmp_path, monkeypatch):
    def worker(record, cancel, progress):
        assert not cancel.is_set()
        task = Path(record.task_dir)
        assert load_request(task / "request.json") == ("雨声", 0.1, 42)
        progress(0.5, "正在生成音效。")
        output = task / "output.wav"
        with wave.open(str(output), "wb") as wav:
            wav.setparams((1, 2, 48_000, 0, "NONE", ""))
            wav.writeframes(b"\x01\x00" * 4800)
        return RunResult(output, "audio/wav", "音效已写好。")

    monkeypatch.setattr(server_module, "moss_soundeffect_runner", worker)
    server = server_module.ModelApiServer(
        ("127.0.0.1", 0), tmp_path / "state", enabled_services={"moss_soundeffect"}
    )
    server.manager.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        provider = MossSoundEffectProvider(f"http://{host}:{port}")
        handle = provider.submit(MossSoundEffectRequest("雨声", 0.14, 42))
        assert handle.plugin_id == "moss_soundeffect"
        deadline = time.monotonic() + 10
        observation = provider.observe(handle)
        while observation.phase in {GenerationPhase.QUEUED, GenerationPhase.RUNNING}:
            assert time.monotonic() < deadline
            time.sleep(0.05)
            observation = provider.observe(handle)
        assert observation.phase is GenerationPhase.SUCCEEDED
        assert observation.artifact.duration_seconds == pytest.approx(0.1)
        assert provider.read_artifact(handle, observation.artifact.artifact_id).startswith(b"RIFF")
        with pytest.raises(ModelProviderError, match="产物不可用"):
            provider.read_artifact(handle, "ff" * 16)
        with pytest.raises(ModelProviderError, match="调用句柄"):
            provider.observe(ProviderHandle("stable-audio-3.medium", 1, handle.external_id))
    finally:
        server.shutdown()
        server.manager.shutdown()
        server.server_close()
        thread.join(5)
