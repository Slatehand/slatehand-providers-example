import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from core.model_providers.boundary import SpeechSegment
from core.model_providers.http import UrllibTransport
from core.model_providers.manifest import Capability, Role
from core.model_providers.recipe import MediaInput
from core.model_providers.registry import ProviderRegistry
from structured_director_fixtures import wav_bytes

from default_model_providers_implement import whisper_runner
from default_model_providers_implement.server import ModelApiServer
from slatehand_providers.plugins.nodes import route_plugin
from slatehand_providers.plugins.whisper_asr import (
    WhisperASRProvider,
    WhisperASRRequest,
)
from slatehand_providers.plugins.whisper_asr.plugin import plugin_instance


class _WhisperStub(BaseHTTPRequestHandler):
    requests: list[bytes] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        self.__class__.requests.append(self.rfile.read(length))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if b"verbose_json" in self.__class__.requests[-1]:
            payload = {"segments": [{"start": 0.2, "end": 1.35, "text": " 你好。 "}]}
        else:
            payload = {"text": " 你好，Slatehand. "}
        self.wfile.write(json.dumps(payload).encode())

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture()
def whisper_stub():
    _WhisperStub.requests = []
    server = HTTPServer(("127.0.0.1", 0), _WhisperStub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_whisper_provider_posts_wav_and_returns_trimmed_text(whisper_stub: str) -> None:
    provider = WhisperASRProvider(whisper_stub)
    result = provider.transcribe(WhisperASRRequest(wav_bytes(), "audio/wav"))
    assert result.text == "你好，Slatehand."
    request = _WhisperStub.requests[0]
    assert b'name="file"; filename="reference.wav"' in request
    assert b'name="language"' in request and b"auto" in request
    assert b'name="translate"' in request and b"false" in request


@pytest.mark.parametrize("routed", [False, True])
def test_whisper_provider_returns_scene_relative_timestamps(
    whisper_stub: str, routed: bool
) -> None:
    registry = ProviderRegistry()
    local = plugin_instance(whisper_stub)
    registry.install(
        route_plugin(
            {"mac": local, "colab": plugin_instance("http://127.0.0.1:0")}, legacy_node="mac"
        )
        if routed
        else local
    )
    prepared = registry.prepare_recipe(Capability.SPEECH_RECOGNIZE)
    request, _ = prepared.request(
        roles={Role.LANGUAGE: "zh"},
        media={Role.SOURCE_AUDIO: (MediaInput("audio/wav", wav_bytes()),)},
    )
    assert prepared.timed_transcriber()(request) == (SpeechSegment(0.2, 1.35, "你好。"),)
    wire = _WhisperStub.requests[0]
    assert b"verbose_json" in wire
    assert b'name="no_timestamps"\r\n\r\nfalse' in wire


def test_colab_whisper_uses_authenticated_model_service(tmp_path: Path, monkeypatch) -> None:
    audio = wav_bytes()
    binary = tmp_path / "whisper-cli"
    model = tmp_path / "model.bin"
    binary.touch(mode=0o755)
    model.touch()
    monkeypatch.setenv("SLATEHAND_WHISPER_CLI", str(binary))
    monkeypatch.setenv("SLATEHAND_WHISPER_MODEL", str(model))

    def run(command, **kwargs):
        if command[0] == "ffmpeg":
            assert Path(command[command.index("-i") + 1]).read_bytes() == audio
            Path(command[-1]).write_bytes(audio)
        else:
            assert command[0] == str(binary)
            assert command[command.index("-l") + 1] == "zh"
            output = Path(command[-1])
            if "-oj" in command:
                output.with_suffix(".json").write_text(
                    json.dumps(
                        {
                            "transcription": [
                                {"offsets": {"from": 300, "to": 1200}, "text": " 你好。 "}
                            ]
                        }
                    ),
                    encoding="utf-8",
                )
            else:
                output.with_suffix(".txt").write_text(" 你好，Colab。 ", encoding="utf-8")
        assert kwargs["check"] is True
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(whisper_runner.subprocess, "run", run)
    token = "test-token-with-at-least-thirty-two-characters"
    with ModelApiServer(
        ("127.0.0.1", 0), tmp_path, enabled_services={"mock"}, auth_token=token, whisper_asr=True
    ) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_port}"
        try:
            denied = UrllibTransport().request(
                "POST", f"{endpoint}/whisper/transcriptions", json_body={}
            )
            assert denied.status == 401
            registry = ProviderRegistry()
            colab = plugin_instance(endpoint, UrllibTransport({"Authorization": f"Bearer {token}"}))
            registry.install(
                route_plugin(
                    {"mac": plugin_instance("http://127.0.0.1:0"), "colab": colab},
                    legacy_node="mac",
                )
            )
            registry.update_plugin_settings("whisper_asr", {"node": "colab"})
            prepared = registry.prepare_recipe(Capability.SPEECH_RECOGNIZE)
            request, _ = prepared.request(
                roles={Role.LANGUAGE: "zh"},
                media={Role.SOURCE_AUDIO: (MediaInput("audio/wav", audio),)},
            )
            assert prepared.execute(request).text == "你好，Colab。"
            assert prepared.timed_transcriber()(request) == (SpeechSegment(0.3, 1.2, "你好。"),)
        finally:
            server.shutdown()
            thread.join(timeout=2)
