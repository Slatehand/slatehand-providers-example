"""Windows H3 seam generation recipe and narrow fixed-window HTTP request."""

from __future__ import annotations

import base64

from core.model_providers.boundary import ModelProviderError, ProviderHandle
from core.model_providers.http import require_keys, require_success
from core.model_providers.manifest import (
    Capability,
    PluginManifest,
    Recipe,
    Role,
    Slot,
    aspect_ratio_field,
    seed_field,
)
from core.model_providers.registry import PluginInstance

from .fl2va import MiniMaxH3FL2VAProvider

_RECIPE = "minimax_h3_seam.repair"
_MANIFEST = PluginManifest(
    plugin_id="minimax_h3_seam",
    plugin_version=1,
    label="MiniMax H3 接缝修复",
    recipes=(
        Recipe(
            _RECIPE,
            Capability.VIDEO_SEAM_REPAIR,
            "接缝修复",
            slots=(
                Slot(
                    "window", Role.SOURCE_VIDEO, "接缝窗口", minimum=1, media_types=("video/mp4",)
                ),
            ),
            params=(seed_field(), aspect_ratio_field()),
        ),
    ),
)


class MiniMaxH3SeamProvider(MiniMaxH3FL2VAProvider):
    plugin_id = "minimax.h3.seam"
    plugin_version = 1
    clips_path = "/minimax-h3/seam/repairs"

    def submit(self, request) -> ProviderHandle:
        window = request.slot("window")[0]
        data = require_success(
            self._http.request(
                "POST",
                f"{self._endpoint}{self.clips_path}",
                json_body={
                    "window": {
                        "mime": window.media_type,
                        "base64": base64.b64encode(window.content).decode("ascii"),
                    },
                    "aspect_ratio": request.param("aspect_ratio"),
                    "seed": request.param("seed"),
                },
            ),
            {202},
        )
        require_keys(data, required={"job_token", "queue_position"})
        token = data["job_token"]
        if not isinstance(token, str) or not token:
            raise ModelProviderError("invalid_response", "H3 接缝修复任务 ID 不合法。")
        return ProviderHandle(self.plugin_id, self.plugin_version, token)


def plugin_instance(endpoint, transport) -> PluginInstance:
    return PluginInstance(
        _MANIFEST, endpoint=endpoint, recipes={_RECIPE: MiniMaxH3SeamProvider(endpoint, transport)}
    )
