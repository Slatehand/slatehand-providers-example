from __future__ import annotations

import json
import unittest

import pytest
from core.director_proposals.schema_gen import ProposalError

from slatehand_providers.plugins.minimax_h3.prompt_codec import parse_h3_prompt_proposal
from slatehand_providers.plugins.minimax_h3.prompt_context import skill_resources


class H3PromptWriterTests(unittest.IsolatedAsyncioTestCase):
    def test_mode_guides_use_english_by_default_and_honor_user_language(self) -> None:
        resources = {resource["name"]: resource["text"] for resource in skill_resources()}
        for name in ("SKILL.md", "references/base-en.txt", "references/ref-en.txt"):
            with self.subTest(resource=name):
                instructions = resources[name]
                self.assertIn("in English by default", instructions)
                self.assertIn("Follow the user's language preference when specified.", instructions)
                self.assertIn(
                    "Preserve dialogue, lyrics, and visible scene text verbatim", instructions
                )
                for conflict in (
                    "Write rewrite sections in English",
                    "Write all six rewrite sections in English",
                    "Write the body in English",
                    "natural English",
                    "1–4 English sentences",
                    "1–3 English sentences",
                    "choose from context",
                ):
                    self.assertNotIn(conflict, instructions)

    def test_positive_constraints_in_all_modes_and_shot_guide(self) -> None:
        resources = {r["name"]: r["text"] for r in skill_resources()}
        skill = resources["SKILL.md"]
        guide = resources["references/cinematic-video-prompting.md"]
        for text in (skill, guide):
            self.assertIn("正面描述", text)
            self.assertIn("语义污染", text)
            self.assertNotIn("正文尾部写与已确认设定一致的排除句", text)
        self.assertIn("少用负面提示词", skill)
        self.assertIn("保留一次简短否定", skill)
        self.assertIn("对白、歌词和画面文字中的否定照录", skill)
        self.assertNotIn("ignoring the sheet background", skill)
        self.assertNotIn("写明忽略设定图", guide)

    def test_narration_and_voice_declaration_rules(self) -> None:
        # 旁白不能写进视频提示词；人声声明按 Scene driver 与 Segment 对白区分。
        instructions = "\n".join(r["text"] for r in skill_resources())
        for required in (
            "独立 TTS 音频资产承载",
            "绝不把剧本旁白、解说词或 narrator 文本写入",
            "双唇保持闭合",
            "用正面描述限定实际声源",
            "预留后期主旁白音频叠加通道",
            "`dialogue` 非空：不写任何人声声明",
            "每句台词在全文只出现一次",
            "`retention_analysis` 写 `<Audio N>: partially_copy",
            "没有台词的角色不分配 `(Sx)`",
            "只有 `scene.driver` 为 `narration` 时再加“预留后期主旁白音频叠加通道”",
            "drama Scene 不写这句",
            "逐字照抄 `dialogue[].text`",
            "`null` 是引用库外的临时说话者",
            "`on_screen` 是 Segment 覆盖的全部 Shot 的并集",
        ):
            self.assertIn(required, instructions)
        self.assertNotIn("全片无人类语音", instructions)
        self.assertNotIn("全片无开口、无对白、无画外音配音", instructions)
        # 有对白时的“除上述对白外无其它人类语音”会被 H3 当台词念出（英文正文尤甚），不再要求。
        self.assertNotIn("声明“除上述对白外无其它人类语音”", instructions)

    def test_sound_policy_requires_effects_and_disables_bgm_by_default(self) -> None:
        instructions = "\n".join(r["text"] for r in skill_resources())
        for required in (
            "默认禁止生成非画内背景音乐",
            "non_diegetic_music` 必须为 `N/A`",
            "只有 `user_direction` 或 Shot `audio_direction` 明确写出配乐或音乐入点时",
            "必须根据画面动作和环境写出具体音效",
            "只有画内角色演奏、收音机、电视或手机播放的音乐",
        ):
            self.assertIn(required, instructions)

    def test_slatehand_timestamp_grammar_is_in_the_contract(self) -> None:
        instructions = "\n".join(r["text"] for r in skill_resources())
        self.assertIn("不新增字段、不新增时间戳语法", instructions)

    def test_multi_shot_segment_contract_is_soft_and_bounded(self) -> None:
        # 单 Shot 不虚构切镜；多 Shot 按官方语法顺序写，切点是软约束，段内上限 3 个。
        instructions = "\n".join(r["text"] for r in skill_resources())
        for required in (
            "`context.shots` 只有一项时不要写切镜",
            "[Shot 1]",
            "[Shot 2] At MM:SS.mmm",
            "软约束",
            "切点漂移仍是合格候选",
            "不超过 3 个",
            "<scenetrans>",
            "首尾 Picture 只锚定第一个 Shot 的开头与最后一个 Shot 的结尾",
        ):
            self.assertIn(required, instructions)
        # 旧的“Segment 永远是连续单镜”说法不能与新规则并存。
        self.assertNotIn("Slatehand 的 Segment 是连续镜头", instructions)


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize(
    "text",
    [
        "scene_description: sea ice",
        "scene_description: 冰海，保持对白原文。",
        "完整动作与声音。" * 1500,
    ],
)
def test_pure_h3_preserves_language_and_detailed_prompt(text):
    assert parse_h3_prompt_proposal(json.dumps({"prompt_text": text})).prompt_text == text


@pytest.mark.parametrize(
    "value",
    [
        {"prompt_text": "正文", "model": "forbidden"},
        {"prompt_text": ""},
        {"prompt_text": 1},
        {"prompt_text": "x" * 20001},
    ],
)
def test_pure_h3_rejects_unknown_fields_and_invalid_body(value):
    with pytest.raises(ProposalError):
        parse_h3_prompt_proposal(json.dumps(value))
