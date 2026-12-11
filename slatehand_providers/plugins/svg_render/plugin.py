from pathlib import Path

from core.model_providers.manifest import (
    COMPOSITION_SOURCE,
    Capability,
    Field,
    Option,
    PluginManifest,
    Recipe,
    Role,
    Slot,
    Widget,
)
from core.model_providers.registry import PluginInstance

from .provider import DIMENSIONS, PLUGIN_ID, SvgRenderProvider

RECIPE_ID = "svg_render.svg"
RECIPE = Recipe(
    id=RECIPE_ID,
    label="程序化渲染（SVG）",
    capability=Capability.VIDEO_RENDER,
    slots=(
        Slot(
            "images",
            Role.REFERENCE_IMAGE,
            "SVG 图片素材",
            maximum=6,
            media_types=("image/png", "image/jpeg", "image/webp"),
            namespace="image",
        ),
    ),
    params=(
        Field(
            COMPOSITION_SOURCE,
            Widget.PROMPT,
            "SVG 动画源码",
            default="",
            max_length=16000,
            help="粘贴含 xmlns 与 viewBox 的 SVG。支持 SMIL 和 CSS 动画。",
        ),
        Field("duration", Widget.NUMBER, "时长", minimum=0.2, maximum=30, role=Role.DURATION),
        Field(
            "aspect_ratio",
            Widget.ENUM,
            "画幅",
            options=tuple(Option(ratio, ratio) for ratio in DIMENSIONS),
            role=Role.ASPECT_RATIO,
        ),
    ),
    label_namespaces=(("image", "https://slatehand-materials.invalid/image-{n}"),),
    skills=("svg-animation",),
)


def _skills():
    relative_path = Path(__file__).with_name("skills") / "svg-animation" / "SKILL.md"
    return [
        {
            "name": "svg-animation",
            "resources": [{"name": "SKILL.md", "text": relative_path.read_text(encoding="utf8")}],
        }
    ]


def plugin_instance(directory: Path) -> PluginInstance:
    return PluginInstance(
        PluginManifest(PLUGIN_ID, SvgRenderProvider.plugin_version, "SVG 动画渲染", (RECIPE,)),
        recipes={RECIPE_ID: SvgRenderProvider(directory)},
        prompt_skills=_skills,
    )
