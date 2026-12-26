import base64
from types import SimpleNamespace

import pytest

from default_model_providers_implement.comfy_core.graph import H3GraphInputs, build_h3_workflow
from default_model_providers_implement.h3_request import parse_request
from default_model_providers_implement.request_builders import prepare_h3_seam


def test_seam_request_builds_two_video_guides_leaving_twelve_frame_gap(tmp_path):
    prepare_h3_seam(
        {
            "window": {
                "mime": "video/mp4",
                "base64": base64.b64encode(b"\0\0\0\x18ftypisom").decode(),
            },
            "aspect_ratio": "16:9",
            "seed": 64201,
        }
    )(SimpleNamespace(task_dir=str(tmp_path)))
    request = parse_request(tmp_path / "request.json")
    assert request.frame_count == 124
    assert (request.width, request.height, request.steps, request.sage_attention) == (
        864,
        480,
        8,
        False,
    )
    graph = build_h3_workflow(
        H3GraphInputs(
            mode=request.mode,
            prompt=request.prompt,
            width=request.width,
            height=request.height,
            frame_count=request.frame_count,
            seed=request.seed,
            steps=request.steps,
            sage_attention=request.sage_attention,
            selflift=request.selflift,
            first_image=None,
            last_image=None,
            filename_prefix="seam",
            base_model=request.base_model,
            reference_videos=("window.mp4",),
            include_audio=False,
        )
    )
    assert graph["73"]["inputs"] == {"image": ["72", 0], "batch_index": 0, "length": 56}
    assert graph["75"]["inputs"] == {"image": ["72", 0], "batch_index": 68, "length": 56}
    assert graph["76"]["inputs"]["positive"] == ["74", 0]
    assert graph["8"]["inputs"]["conditioning"] == ["76", 0]
    assert all(node["class_type"] != "VAEDecodeAudio" for node in graph.values())


def test_seam_endpoint_rejects_graph_and_non_mp4():
    with pytest.raises(ValueError):
        prepare_h3_seam({"window": None, "aspect_ratio": "16:9", "seed": 1, "graph": {}})
    with pytest.raises(ValueError, match="MP4"):
        prepare_h3_seam(
            {
                "window": {"mime": "video/mp4", "base64": "dGV4dA=="},
                "aspect_ratio": "16:9",
                "seed": 1,
            }
        )
