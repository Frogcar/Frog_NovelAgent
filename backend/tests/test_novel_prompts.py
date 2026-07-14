import unittest

from backend.app.prompts.chapter_draft import build_chapter_draft_prompt
from backend.app.prompts.chapter_planning import build_chapter_planning_prompt
from backend.app.prompts.conversation_extraction import build_extraction_request
from backend.app.prompts.conversation_reply import build_conversation_request
from backend.app.prompts.stage_planning import build_stage_planning_prompt
from backend.app.schemas.extraction import ExtractionResult, ExtractionType


class NovelPromptTests(unittest.TestCase):
    def test_project_conversation_defines_scope_and_fact_boundaries(self) -> None:
        request = build_conversation_request(
            [{"role": "user", "content": "我想写一个失忆侦探。"}],
            temperature=0.6,
            formal_context="主角不能说谎。",
            skills=[{"name": "悬疑节奏", "content": "延迟揭示答案。"}],
        )

        system = request.messages[0]["content"]
        self.assertIn("中文长篇小说创作协作 Agent", system)
        self.assertIn("当前工作范围：项目对话", system)
        self.assertIn("粗粒度阶段", system)
        self.assertIn("已确认创作内容", system)
        self.assertIn("主角不能说谎", system)
        self.assertIn("Skill 只提供创作方法和风格偏好", system)

    def test_stage_conversation_forbids_planning_and_writing(self) -> None:
        request = build_conversation_request(
            [{"role": "user", "content": "讨论这一阶段。"}],
            temperature=0.6,
            stage_name="迷城",
        )

        system = request.messages[0]["content"]
        self.assertIn("阶段名称为“迷城”", system)
        self.assertIn("世界观、规则、伏笔、人物、风格和笔记", system)
        self.assertIn("不在对话中直接生成阶段规划、章节规划或正文", system)

    def test_extraction_prompt_requires_atomic_evidence_based_candidates(self) -> None:
        messages, _ = build_extraction_request(
            ExtractionType.PROJECT_WORKSPACE,
            [{"role": "user", "content": "全书分为三个阶段。"}],
            ExtractionResult.model_json_schema(),
            temperature=0.2,
        )

        system = messages[0]["content"]
        self.assertIn("结构化提炼 Agent", system)
        self.assertIn("每个候选保持单一、可独立确认", system)
        self.assertIn("不要自行选择其一", system)
        self.assertIn("建议生成 2 至 5 个阶段", system)
        self.assertIn("严格匹配此 JSON Schema", system)

    def test_stage_planning_prompt_requires_causality_and_character_change(self) -> None:
        prompt = build_stage_planning_prompt(
            {"name": "上部", "transitionFrom": "平静生活", "transitionTo": "被迫离城"},
            {"confirmedBackgrounds": [{"name": "禁令"}]},
            [{"name": "节奏", "content": "转折处短句。"}],
            "加强代价",
            {"type": "object"},
        )

        self.assertIn("起始局面 → 压力升级 → 关键选择/转折 → 阶段高潮 → 结束状态", prompt)
        self.assertIn("目标、选择、代价或变化", prompt)
        self.assertIn("区分埋设、推进和回收", prompt)
        self.assertIn("待作者确认", prompt)

    def test_chapter_planning_prompt_requires_exact_count_and_progression(self) -> None:
        prompt = build_chapter_planning_prompt(
            {"sections": [{"kind": "stage_plan"}]},
            {"type": "object"},
            {"chapterCount": 3, "instruction": "中段放缓"},
        )

        self.assertIn("恰好生成 3 个章节对象", prompt)
        self.assertIn("相邻章节必须有因果或人物选择上的承接", prompt)
        self.assertIn("埋设、推进、误导还是回收", prompt)
        self.assertIn("无推进的填充章", prompt)

    def test_chapter_draft_prompt_allows_safe_local_creation(self) -> None:
        prompt = build_chapter_draft_prompt(
            {"chapterNumber": 2, "title": "雨夜来客"},
            [{"kind": "chapter_plan", "title": "本章规划", "content": "主角发现空信封。"}],
        )

        self.assertIn("专业的中文长篇小说正文写作 Agent", prompt)
        self.assertIn("不要把规划改写成剧情摘要", prompt)
        self.assertIn("人物知识边界", prompt)
        self.assertIn("可以创造不改变正式设定的局部动作", prompt)
        self.assertIn("只输出章节正文", prompt)
        self.assertIn("雨夜来客", prompt)


if __name__ == "__main__":
    unittest.main()
