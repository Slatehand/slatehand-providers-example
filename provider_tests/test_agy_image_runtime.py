from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image

from default_model_providers_implement import agy_worker


def test_prompt_preserves_operation_ratio_and_ordered_inputs(tmp_path: Path) -> None:
    images = [tmp_path / "base.png", tmp_path / "reference.png"]
    prompt = agy_worker._prompt("edit", "改为雨夜", "9:16", images)
    assert "编辑第一张底图" in prompt
    assert "目标画幅：9:16" in prompt
    assert prompt.index(str(images[0])) < prompt.index(str(images[1]))
    assert prompt.endswith("只返回生成图片的绝对路径，不要附加说明。")


def test_result_path_rejects_outside_controlled_roots(tmp_path: Path) -> None:
    task_dir = tmp_path / "task"
    output_root = tmp_path / "agy-output"
    outside = tmp_path / "outside.png"
    task_dir.mkdir()
    output_root.mkdir()
    outside.write_bytes(b"image")
    with (
        patch.dict("os.environ", {"SLATEHAND_AGY_OUTPUT_ROOT": str(output_root)}),
        pytest.raises(RuntimeError, match="受控输出目录"),
    ):
        agy_worker._result_path({"response": str(outside)}, task_dir=task_dir, started_ns=0)


def test_generate_accepts_fresh_image_even_if_later_cli_step_fails(tmp_path: Path) -> None:
    task_dir = tmp_path / "task"
    output_root = tmp_path / "agy-output"
    task_dir.mkdir()
    output_root.mkdir()
    generated = output_root / "generated.jpg"

    def run(*_args: object, **_kwargs: object) -> SimpleNamespace:
        Image.new("RGB", (160, 100), "red").save(generated, format="JPEG")
        return SimpleNamespace(
            returncode=1,
            stdout=json.dumps({"status": "ERROR", "response": str(generated)}),
            stderr="model capacity unavailable after image generation",
        )

    with (
        patch.dict("os.environ", {"SLATEHAND_AGY_OUTPUT_ROOT": str(output_root)}),
        patch("default_model_providers_implement.agy_worker.subprocess.run", side_effect=run),
    ):
        agy_worker.generate(task_dir, "generate", "红色圆形", "16:9", [])

    with Image.open(task_dir / "output.png") as output:
        assert output.size[0] * 9 == output.size[1] * 16
    agent = (task_dir / ".agents/agents/slatehand-image/agent.md").read_text()
    assert "excludeDefaultComponents: true" in agent
    assert "generate_image" in agent
    assert "run_shell_command" not in agent


@pytest.mark.parametrize(
    "response",
    [
        "{}\n{path}",
        "  {}\r\n\r\n`{path}`\r\n",
        "{}\n```\n{path}\n```",
    ],
)
def test_edit_recovers_path_after_empty_object(tmp_path: Path, response: str, monkeypatch) -> None:
    task = tmp_path / "task"
    root = tmp_path / "agy output"
    task.mkdir()
    root.mkdir()
    monkeypatch.setenv("SLATEHAND_AGY_OUTPUT_ROOT", str(root))
    source = task / "input-1.png"
    Image.new("RGB", (160, 90), "blue").save(source)
    generated = root / "本次改图.jpg"
    Image.new("RGB", (160, 90), "red").save(generated)
    payload = {"response": response.replace("{path}", str(generated))}
    result = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
    with patch.object(agy_worker.subprocess, "run", return_value=result) as run:
        agy_worker.generate(task, "edit", "换成红色", "16:9", [source])
    run.assert_called_once()
    with Image.open(task / "output.png") as image:
        assert image.format == "PNG" and image.size == (160, 90)
        assert image.getpixel((0, 0))[0] > 240


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ("{}\n", "绝对路径"),
        ("{}\n生成图片失败：服务暂时不可用", "未返回"),
        ("{}\n图片生成失败：`generate_image` 返回服务端 503 错误", "503"),
        ("{}\nrelative.jpg", "绝对路径"),
        ("{}\n/one.jpg\n/two.jpg", "绝对路径"),
    ],
)
def test_non_path_response_is_not_used_as_a_filename(tmp_path: Path, response, error) -> None:
    with pytest.raises(RuntimeError, match=error):
        agy_worker._result_path({"response": response}, task_dir=tmp_path, started_ns=0)


def test_prefixed_path_still_requires_fresh_controlled_file(tmp_path: Path, monkeypatch) -> None:
    task = tmp_path / "task"
    root = tmp_path / "output"
    task.mkdir()
    root.mkdir()
    monkeypatch.setenv("SLATEHAND_AGY_OUTPUT_ROOT", str(root))
    outside = tmp_path / "outside.jpg"
    outside.touch()
    link = root / "link.jpg"
    link.symlink_to(outside)
    old = root / "old.jpg"
    old.touch()
    started = old.stat().st_mtime_ns + 3_000_000_000
    for path, error in [
        (link, "受控输出目录"),
        (old, "新产物"),
        (root, "图片文件"),
        (root / "missing.jpg", "图片文件"),
    ]:
        with pytest.raises(RuntimeError, match=error):
            agy_worker._result_path(
                {"response": f"{{}}\n{path}"}, task_dir=task, started_ns=started
            )
