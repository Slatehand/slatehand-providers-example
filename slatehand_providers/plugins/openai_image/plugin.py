from pathlib import Path

from core.model_providers.http import UrllibTransport
from core.model_providers.registry import PluginInstance

from .manifest import MANIFEST
from .provider import ENDPOINT, OpenAIImageProvider


def plugin_instance(directory: Path, key: str) -> PluginInstance:
    provider = OpenAIImageProvider(directory, UrllibTransport({"Authorization": "Bearer " + key}))
    return PluginInstance(
        MANIFEST, endpoint=ENDPOINT, recipes={recipe.id: provider for recipe in MANIFEST.recipes}
    )
