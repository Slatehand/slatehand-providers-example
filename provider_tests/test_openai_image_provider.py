"""用合成图片和截获的 HTTP 请求验证 OpenAI 插件，不向外部发请求。"""

import asyncio
import base64
import io
import json
import time
from dataclasses import replace
from email import policy
from email.parser import BytesParser
from threading import Event
from unittest.mock import Mock

import pytest
from core.model_providers.boundary import GenerationPhase, ModelProviderError
from core.model_providers.bundle import BundleContext
from core.model_providers.http import HttpResponse
from core.model_providers.manifest import IMAGE_ASPECT_RATIOS, Capability
from core.model_providers.recipe import build_recipe_request
from core.model_providers.registry import ProviderRegistry
from core.playground.models import RunPhase
from core.playground.service import PlaygroundService
from core.playground.store import PlaygroundStore
from media_samples import png_bytes

from slatehand_providers.bundle import create_bundle
from slatehand_providers.deployment import OPENAI_KEY_FILE, read_deployment
from slatehand_providers.plugins.openai_image.manifest import MANIFEST
from slatehand_providers.plugins.openai_image.provider import OpenAIImageProvider, _size

PNG = png_bytes("openai")
BODY = json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode()
PARAMS = {"prompt": "清晨的海边", "aspect_ratio": "9:16"}


def test_only_local_nonempty_key_enables_plugin(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "ignored")
    context = BundleContext(tmp_path, tmp_path / "runtime")
    path = tmp_path / OPENAI_KEY_FILE
    path.parent.mkdir(parents=True)
    for content in (None, b" \n"):
        if content is not None:
            path.write_bytes(content)
        assert not any(p.plugin_id == "openai_image" for p in create_bundle(context).plugins)
    path.write_bytes(b"invalid\nprivate-value")
    with pytest.raises(ValueError) as exc:
        read_deployment(tmp_path)
    assert "private-value" not in str(exc.value)


def test_playground_generate_reference_and_edit(tmp_path, monkeypatch):
    path = tmp_path / OPENAI_KEY_FILE
    path.parent.mkdir(parents=True)
    path.write_text("test-only-secret\n")
    assert "test-only-secret" not in repr(read_deployment(tmp_path))
    registry = ProviderRegistry()
    runtime = tmp_path / "runtime"
    for plugin in create_bundle(BundleContext(tmp_path, runtime)).plugins:
        registry.install(plugin)
    for capability in (Capability.IMAGE_GENERATE, Capability.IMAGE_EDIT):
        assert registry.prepare_recipe(capability).plugin.plugin_id == "codex_image"
        registry.bind(capability, "openai_image")
    calls = []

    def capture(request, timeout):
        calls.append(request)
        response = io.BytesIO(BODY)
        response.status = 200
        response.headers = {}
        return response

    monkeypatch.setattr("urllib.request.urlopen", capture)
    core = PlaygroundService(PlaygroundStore(tmp_path / "playground"), registry)
    reference = png_bytes("reference")

    async def submit(recipe, **params):
        run = await core.submit_run(recipe, {**PARAMS, **params}, note=None)
        deadline = time.monotonic() + 5
        while run.phase in (RunPhase.QUEUED, RunPhase.RUNNING):
            assert time.monotonic() < deadline
            run = await core.refresh_run(run.id)
            await asyncio.sleep(0.01)
        assert run.phase is RunPhase.SUCCEEDED, run
        assert core.read_asset(run.output_asset_id)[1] == PNG
        return run.output_asset_id

    async def exercise():
        source = await submit("openai_image.generate", reference_image_asset_ids=[])
        registry.update_plugin_settings("openai_image", {"model": "gpt-image-2", "quality": "high"})
        ref = await core.import_asset(
            media_type="image/png", content=reference, filename="原名.png"
        )
        await submit("openai_image.generate", reference_image_asset_ids=[ref.id])
        await submit(
            "openai_image.edit", source_image_asset_id=source, reference_image_asset_ids=[ref.id]
        )

    asyncio.run(exercise())
    assert [req.full_url for req in calls] == [
        "https://api.openai.com/v1/images/generations",
        "https://api.openai.com/v1/images/edits",
        "https://api.openai.com/v1/images/edits",
    ]
    for req in calls:
        assert req.get_method() == "POST"
        assert req.get_header("Authorization") == "Bearer test-only-secret"
        assert b"test-only-secret" not in req.data
    assert json.loads(calls[0].data) == {
        "model": "gpt-image-2.6-sunburst",
        "quality": "medium",
        "prompt": PARAMS["prompt"],
        "size": "864x1536",
        "output_format": "png",
    }
    for req, images in zip(calls[1:], [[reference], [PNG, reference]], strict=True):
        header = f"Content-Type: {req.get_header('Content-type')}\r\n\r\n".encode()
        message = BytesParser(policy=policy.default).parsebytes(header + req.data)
        parts = list(message.iter_parts())
        names = [p.get_param("name", header="content-disposition") for p in parts]
        assert names[-len(images) :] == ["image[]"] * len(images)
        assert [p.get_payload(decode=True) for p in parts if p.get_filename()] == images
        assert {
            k: p.get_payload(decode=True).decode()
            for k, p in zip(names, parts, strict=True)
            if not p.get_filename()
        } == {
            "model": "gpt-image-2",
            "quality": "high",
            "prompt": PARAMS["prompt"],
            "size": "864x1536",
            "output_format": "png",
        }
    for root in (runtime, tmp_path / "playground"):
        assert all(
            b"test-only-secret" not in p.read_bytes() for p in root.rglob("*") if p.is_file()
        )


def test_all_canvas_sizes_are_exact():
    for ratio in IMAGE_ASPECT_RATIOS:
        w, h = map(int, _size(ratio).split("x"))
        x, y = map(int, ratio.split(":"))
        assert w * y == h * x
        assert w % 16 == h % 16 == 0
        assert max(w, h) <= 3840 and 655360 <= w * h <= 8294400


def _request():
    return build_recipe_request(MANIFEST, "openai_image.generate", inputs={}, params=PARAMS)


def _wait(provider, handle):
    deadline = time.monotonic() + 5
    while True:
        observed = provider.observe(handle)
        if observed.phase not in (GenerationPhase.RUNNING, GenerationPhase.QUEUED):
            return observed
        assert time.monotonic() < deadline
        time.sleep(0.01)


@pytest.mark.parametrize(
    ("status", "body", "code"),
    [
        (401, b'{"error":{"message":"private-value"}}', "authentication_failed"),
        (429, b"", "rate_limit"),
        (503, b"", "service_error"),
        (200, b"not json", "invalid_response"),
        (200, b'{"data":[]}', "invalid_response"),
        (200, b'{"data":[{"b64_json":"!"}]}', "invalid_response"),
        (200, b'{"data":[{"b64_json":"YQ=="}]}', "invalid_response"),
    ],
)
def test_failure_is_sanitized_and_never_replayed(tmp_path, status, body, code):
    http = Mock()
    http.request.return_value = HttpResponse(status, {}, body)
    provider = OpenAIImageProvider(tmp_path, http)
    handle = provider.submit_recipe(_request())
    result = _wait(provider, handle)
    assert result.phase is GenerationPhase.FAILED and result.error_code == code
    assert "private-value" not in result.message
    assert (tmp_path / handle.external_id / "error").read_text() == code
    assert OpenAIImageProvider(tmp_path, http).observe(handle) == result
    http.request.assert_called_once()


def test_cancel_queued_and_running_and_recover_completed_output(tmp_path):
    release = Event()
    http = Mock()

    def blocked(*args, **kwargs):
        assert release.wait(5)
        return HttpResponse(200, {}, BODY)

    http.request.side_effect = blocked
    provider = OpenAIImageProvider(tmp_path, http)
    handles = [provider.submit_recipe(_request()) for _ in range(5)]
    try:
        deadline = time.monotonic() + 5
        while http.request.call_count < 4:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        assert provider.observe(handles[-1]).phase is GenerationPhase.QUEUED
        assert provider.cancel(handles[-1]).phase is GenerationPhase.CANCELLED
        assert provider.cancel(handles[0]).phase is GenerationPhase.CANCELLED
    finally:
        release.set()
    restarted = OpenAIImageProvider(tmp_path, http)
    for handle in handles[1:4]:
        result = _wait(provider, handle)
        assert result.phase is GenerationPhase.SUCCEEDED
        assert restarted.cancel(handle) == result
        assert restarted.read_artifact(handle, result.artifact.artifact_id) == PNG
    for handle in (handles[0], handles[-1]):
        assert restarted.observe(handle).phase is GenerationPhase.CANCELLED
        with pytest.raises(ModelProviderError):
            restarted.read_artifact(handle, "image")
    assert http.request.call_count == 4
    for changes in ({"plugin_id": "other"}, {"plugin_version": 2}, {"external_id": ".."}):
        with pytest.raises(ModelProviderError):
            restarted.observe(replace(handles[0], **changes))


def test_interrupted_job_is_not_resubmitted(tmp_path):
    release = Event()
    started = Event()
    http = Mock()

    def blocked(*args, **kwargs):
        started.set()
        assert release.wait(5)
        raise ModelProviderError("transport_error", "private-value")

    http.request.side_effect = blocked
    provider = OpenAIImageProvider(tmp_path, http)
    handle = provider.submit_recipe(_request())
    try:
        assert started.wait(5)
        restarted = OpenAIImageProvider(tmp_path, http)
        assert restarted.observe(handle).error_code == "interrupted"
    finally:
        release.set()
    result = _wait(provider, handle)
    assert result.error_code == "transport_error"
    assert "private-value" not in result.message
    http.request.assert_called_once()
