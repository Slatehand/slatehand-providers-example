"""MOSS-SoundEffect v2.0 的文字生成音效声明。"""

from core.model_providers.manifest import (
    Capability,
    Field,
    PluginManifest,
    Recipe,
    Role,
    Widget,
    prompt_field,
    seed_field,
)

MANIFEST = PluginManifest(
    plugin_id="moss_soundeffect",
    plugin_version=1,
    label="MOSS-SoundEffect v2.0",
    recipes=(
        Recipe(
            "moss_soundeffect.generate",
            Capability.AUDIO_GENERATE,
            "文字生成音效",
            params=(
                prompt_field(1000, "音效描述"),
                Field(
                    "duration_seconds",
                    Widget.NUMBER,
                    "时长（秒）",
                    default=10,
                    minimum=0.1,
                    maximum=30,
                    role=Role.DURATION,
                    help="时长按 0.1 秒取整。",
                ),
                seed_field(),
            ),
        ),
    ),
)
