"""真实 Docker 渲染与重启后观察。"""

import base64
import hashlib
import subprocess
import time
from pathlib import Path

import pytest
from core.model_providers.boundary import GenerationPhase
from core.model_providers.manifest import Capability, Role
from core.model_providers.recipe import MediaInput
from core.model_providers.registry import ProviderRegistry

from slatehand_providers.plugins.svg_render.plugin import RECIPE_ID, plugin_instance

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">
<rect width="1280" height="720" fill="#123456"/>
<image x="4" y="4" width="10" height="10" href="https://slatehand-materials.invalid/image-1"/>
<circle cx="160" cy="350" r="100" fill="#ffa000">
<animate attributeName="cx" from="160" to="1100" dur=".3s" fill="freeze"/>
</circle></svg>"""
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a1ioAAAAASUVORK5CYII="
)


@pytest.mark.slow
def test_svg_render_animates_bound_image_and_recovers_after_restart(tmp_path: Path):
    try:
        image = subprocess.run(
            ["docker", "image", "inspect", "slatehand-svg-render:1"],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("本机 Docker 不可用。")
    if image.returncode != 0:
        pytest.skip("未构建 SVG 渲染镜像。")

    registry = ProviderRegistry()
    registry.install(plugin_instance(tmp_path))
    prepared = registry.prepare_recipe(Capability.VIDEO_RENDER)
    request, _ = prepared.request(
        roles={Role.ASPECT_RATIO: "16:9", Role.DURATION: 0.5},
        mechanism={"composition_source": SVG},
        slot_inputs={"images": (MediaInput("image/png", PNG),)},
    )
    handle = prepared.submit(request)
    assert handle.plugin_version == 3
    reopened_registry = ProviderRegistry()
    instance = plugin_instance(tmp_path)
    reopened_registry.install(instance)
    reopened = instance.recipes[RECIPE_ID]
    assert reopened_registry.resolve_plugin(handle.plugin_id, 1) is reopened
    assert reopened_registry.resolve_plugin(handle.plugin_id, 2) is reopened
    assert reopened_registry.resolve_plugin(handle.plugin_id, 3) is reopened
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            result = reopened.observe(handle)
            if result.phase is not GenerationPhase.RUNNING:
                break
            time.sleep(0.2)
        assert result.phase is GenerationPhase.SUCCEEDED, result
        assert result.artifact.duration_seconds == 0.5
        content = reopened.read_artifact(handle, "video")
        assert result.artifact.sha256 == hashlib.sha256(content).hexdigest()
        # 将帧解码为像素再比对，确保容器实际采样了动画。
        verification = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--entrypoint",
                "ffmpeg",
                "slatehand-svg-render:1",
                "-v",
                "error",
                "-i",
                "pipe:0",
                "-f",
                "framemd5",
                "-",
            ],
            input=content,
            capture_output=True,
            timeout=20,
            check=True,
        )
        assert b"#dimensions 0: 1280x720" in verification.stdout
        frames = [
            line.rsplit(b",", 1)[-1]
            for line in verification.stdout.splitlines()
            if not line.startswith(b"#")
        ]
        assert len(frames) == 15
        assert frames[0] != frames[-1]
    finally:
        reopened.cancel(handle)
