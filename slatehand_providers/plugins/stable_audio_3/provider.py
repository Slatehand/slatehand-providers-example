from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from core.model_providers.boundary import ProviderHandle
from core.model_providers.recipe import RecipeRequest

from ..sound_effect_http import SoundEffectHttpProvider


@dataclass(frozen=True, slots=True)
class StableAudio3Request:
    prompt: str
    duration_seconds: float
    seed: int

    def __post_init__(self) -> None:
        if not isinstance(self.prompt, str) or not self.prompt.strip() or len(self.prompt) > 1000:
            raise ValueError("文生音频提示词必须是 1 到 1000 个字符。")
        if (
            isinstance(self.duration_seconds, bool)
            or not isinstance(self.duration_seconds, (int, float))
            or not isfinite(self.duration_seconds)
            or not 1 <= self.duration_seconds <= 380
        ):
            raise ValueError("文生音频时长必须在 1 到 380 秒之间。")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError("文生音频 seed 不合法。")


def to_request(contract: RecipeRequest) -> StableAudio3Request:
    return StableAudio3Request(
        str(contract.param("prompt")),
        float(contract.param("duration_seconds")),
        int(contract.param("seed")),
    )


class StableAudio3Provider(SoundEffectHttpProvider):
    plugin_id = "stable-audio-3.medium"
    plugin_version = 1
    _service = "stable-audio-3"
    _label = "Stable Audio 3"

    def submit_recipe(self, request: RecipeRequest) -> ProviderHandle:
        return self.submit(to_request(request))

    def submit(self, request: RecipeRequest | StableAudio3Request) -> ProviderHandle:
        if not isinstance(request, StableAudio3Request):
            request = to_request(request)
        return self._submit_audio(request.prompt, request.duration_seconds, request.seed)
