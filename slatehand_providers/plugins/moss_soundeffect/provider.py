from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from core.model_providers.boundary import ProviderHandle
from core.model_providers.manifest import SEED_MAXIMUM
from core.model_providers.recipe import RecipeRequest

from ..sound_effect_http import SoundEffectHttpProvider


@dataclass(frozen=True, slots=True)
class MossSoundEffectRequest:
    prompt: str
    duration_seconds: float
    seed: int

    def __post_init__(self) -> None:
        if not isinstance(self.prompt, str) or not self.prompt.strip() or len(self.prompt) > 1000:
            raise ValueError("音效描述必须是 1 到 1000 个字符。")
        if (
            isinstance(self.duration_seconds, bool)
            or not isinstance(self.duration_seconds, (int, float))
            or not isfinite(self.duration_seconds)
            or not 0.1 <= self.duration_seconds <= 30
        ):
            raise ValueError("音效时长必须在 0.1 到 30 秒之间。")
        if (
            isinstance(self.seed, bool)
            or not isinstance(self.seed, int)
            or not 0 <= self.seed <= SEED_MAXIMUM
        ):
            raise ValueError("音效 seed 不合法。")


class MossSoundEffectProvider(SoundEffectHttpProvider):
    plugin_id = "moss_soundeffect"
    plugin_version = 1
    _service = "moss-soundeffect"
    _label = "MOSS-SoundEffect"

    def submit_recipe(self, request: RecipeRequest) -> ProviderHandle:
        return self.submit(
            MossSoundEffectRequest(
                str(request.param("prompt")),
                float(request.param("duration_seconds")),
                int(request.param("seed")),
            )
        )

    def submit(self, request: MossSoundEffectRequest) -> ProviderHandle:
        return self._submit_audio(request.prompt, request.duration_seconds, request.seed)
