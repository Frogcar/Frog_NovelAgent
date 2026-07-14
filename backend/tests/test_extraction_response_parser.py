import json
import unittest

from backend.app.services.extraction_response_parser import parse_extraction_response


class ExtractionResponseParserTests(unittest.TestCase):
    def test_repairs_missing_project_plan_field_without_dropping_other_candidates(self) -> None:
        result = parse_extraction_response(
            json.dumps(
                {
                    "candidates": [
                        {
                            "targetType": "project_plan",
                            "title": "计划中的小说",
                            "summary": "整本书的总体方向。",
                            "content": "围绕身份与记忆展开。",
                        },
                        {
                            "targetType": "stage",
                            "title": "第一阶段",
                            "structuredPayload": {"stageNumber": 1, "expectedChapterCount": "约8-12章"},
                        },
                    ]
                },
                ensure_ascii=False,
            )
        )

        self.assertEqual(len(result.candidates), 2)
        self.assertEqual(result.candidates[0].structuredPayload["field"], "extraNotes")
        self.assertEqual(result.candidates[1].structuredPayload["stageNumber"], "1")
        self.assertEqual(result.candidates[1].structuredPayload["expectedChapterCount"], "8")

    def test_recovers_project_plan_field_when_model_uses_it_as_payload_key(self) -> None:
        result = parse_extraction_response(
            json.dumps(
                {
                    "candidates": [
                        {
                            "targetType": "project_plan",
                            "title": "主冲突",
                            "content": "真相与安全无法兼得。",
                            "structuredPayload": {"mainConflict": "真相与安全无法兼得。"},
                        }
                    ]
                },
                ensure_ascii=False,
            )
        )

        self.assertEqual(result.candidates[0].structuredPayload["field"], "mainConflict")

    def test_accepts_fenced_or_explained_json(self) -> None:
        fenced = '```json\n{"candidates": []}\n```'
        explained = '提炼结果如下：\n{"candidates": []}\n请确认。'

        self.assertEqual(parse_extraction_response(fenced).candidates, [])
        self.assertEqual(parse_extraction_response(explained).candidates, [])

    def test_rejects_non_candidate_payload(self) -> None:
        with self.assertRaisesRegex(ValueError, "candidates"):
            parse_extraction_response('{"items": []}')


if __name__ == "__main__":
    unittest.main()
