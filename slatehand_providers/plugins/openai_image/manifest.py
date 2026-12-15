from core.model_providers.manifest import (
    IMAGE_MEDIA_TYPES,
    Capability,
    Field,
    ImagePromptConvention,
    Option,
    PluginManifest,
    Recipe,
    Role,
    Slot,
    Widget,
    image_aspect_ratio_field,
    prompt_field,
)

PARAMS = (prompt_field(20_000), image_aspect_ratio_field())
LABELS = (("image", "<Picture{n}>"),)


def _references(maximum: int) -> Slot:
    return Slot(
        "reference_image",
        Role.REFERENCE_IMAGE,
        "参考图",
        maximum=maximum,
        media_types=IMAGE_MEDIA_TYPES,
        namespace="image",
    )


MANIFEST = PluginManifest(
    plugin_id="openai_image",
    plugin_version=1,
    label="OpenAI 图片 API",
    settings=(
        Field(
            "model",
            Widget.ENUM,
            "模型",
            default="gpt-image-2.6-sunburst",
            options=(
                Option("gpt-image-2.6-sunburst", "GPT Image 2.6 Sunburst"),
                Option("gpt-image-2.6-flare", "GPT Image 2.6 Flare"),
                Option("gpt-image-2", "GPT Image 2"),
            ),
            summary=True,
        ),
        Field(
            "quality",
            Widget.ENUM,
            "画质",
            default="medium",
            options=(
                Option("auto", "自动"),
                Option("low", "低"),
                Option("medium", "中"),
                Option("high", "高"),
            ),
            summary=True,
        ),
    ),
    recipes=(
        Recipe(
            "openai_image.generate",
            Capability.IMAGE_GENERATE,
            "生图",
            slots=(_references(5),),
            params=PARAMS,
            label_namespaces=LABELS,
        ),
        Recipe(
            "openai_image.edit",
            Capability.IMAGE_EDIT,
            "改图",
            slots=(
                Slot(
                    "source_image",
                    Role.EDIT_SOURCE,
                    "底图",
                    minimum=1,
                    media_types=IMAGE_MEDIA_TYPES,
                    namespace="image",
                ),
                _references(4),
            ),
            params=PARAMS,
            label_namespaces=LABELS,
            distinct_slots=("source_image", "reference_image"),
        ),
    ),
    image_prompt=ImagePromptConvention("image", aspect_ratio_in_prompt=False),
)
