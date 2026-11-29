from core.model_providers.http import HttpTransport
from core.model_providers.registry import PluginInstance

from .manifest import MANIFEST
from .provider import MossSoundEffectProvider


def plugin_instance(endpoint: str, transport: HttpTransport | None = None) -> PluginInstance:
    provider = MossSoundEffectProvider(endpoint, transport)
    return PluginInstance(
        MANIFEST, endpoint=endpoint, recipes={recipe.id: provider for recipe in MANIFEST.recipes}
    )
