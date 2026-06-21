from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401

from a_share_risk_domain.models import InputBundle
from a_share_risk_llm.ai import (
    candidate_models_endpoints,
    enhance_with_configured_ai,
    extract_chat_content,
    fallback_model_catalog,
    normalize_models_endpoint,
    parse_model_list,
)
from a_share_risk_rules.engine import analyze_bundle


ROOT = Path(__file__).resolve().parents[1]


class AiEnrichmentTests(unittest.TestCase):
    def test_analysis_contains_skill_context_and_local_ai_summary(self) -> None:
        fixture = json.loads((ROOT / "harness" / "scenarios" / "rebound_outflow.json").read_text(encoding="utf-8"))

        snapshot = analyze_bundle(InputBundle.from_dict(fixture)).to_dict()

        self.assertEqual(snapshot["ai_status"], "local_skill_brief")
        self.assertIn("AI/Skill增强视角", snapshot["ai_summary"])
        self.assertIn("data_coverage", snapshot["skill_context"])
        self.assertIn("recent_days", snapshot["skill_context"])
        self.assertGreaterEqual(len(snapshot["skill_context"]["recent_days"]), 7)
        self.assertIn("MA5/10/20/60", "\n".join(snapshot["evidence"]))
        self.assertIn("成交额", "\n".join(snapshot["evidence"]))
        self.assertIn("缺少估值", snapshot["skill_context"]["data_coverage"])

    def test_ai_failure_keeps_local_summary_and_records_model(self) -> None:
        fixture = json.loads((ROOT / "harness" / "scenarios" / "rebound_outflow.json").read_text(encoding="utf-8"))
        bundle = InputBundle.from_dict(fixture)
        snapshot = analyze_bundle(bundle)

        with patch("a_share_risk_llm.ai.request_ai_summary", side_effect=RuntimeError("boom")):
            enhanced = enhance_with_configured_ai(
                snapshot,
                bundle,
                {
                    "api_key": "secret",
                    "default_model": "model-a",
                    "api_endpoint": "https://api.example.com/v1/chat/completions",
                },
            )

        self.assertEqual(enhanced.ai_status, "ai_failed_fallback")
        self.assertEqual(enhanced.ai_model, "model-a")
        self.assertIn("boom", enhanced.ai_error or "")

    def test_parse_model_list_supports_openai_compatible_shapes(self) -> None:
        models = parse_model_list(
            {
                "data": {
                    "records": [
                        {"id": "model-a", "display_name": "Model A"},
                        {"id": "model-a", "display_name": "Duplicate"},
                        {"model": "model-b"},
                        {"modelId": "model-c", "displayName": "Model C"},
                    ]
                }
            }
        )

        self.assertEqual(
            models,
            [
                {"id": "model-a", "name": "Model A"},
                {"id": "model-b", "name": "model-b"},
                {"id": "model-c", "name": "Model C"},
            ],
        )

    def test_normalize_models_endpoint_derives_provider_models_url(self) -> None:
        self.assertEqual(
            normalize_models_endpoint("https://api.example.com/v1/chat/completions"),
            "https://api.example.com/v1/models",
        )
        self.assertEqual(
            normalize_models_endpoint("https://one.example/api/llm/console/chat"),
            "https://one.example/api/llm/console/models",
        )

    def test_candidate_models_endpoints_prefers_explicit_endpoint_and_adds_fallbacks(self) -> None:
        self.assertEqual(
            candidate_models_endpoints(
                api_endpoint="https://one.example/api/llm/console/chat",
                models_endpoint="https://one.example/api/custom/models",
            ),
            ["https://one.example/api/custom/models"],
        )
        self.assertEqual(
            candidate_models_endpoints(api_endpoint="https://one.example/api/llm/console/chat")[:4],
            [
                "https://one.example/api/llm/console/v1/models",
                "https://one.example/api/llm/console/models",
            ],
        )
        self.assertEqual(
            candidate_models_endpoints(api_endpoint="https://api.deepseek.com/anthropic"),
            [
                "https://api.deepseek.com/anthropic/v1/models",
                "https://api.deepseek.com/v1/models",
                "https://api.deepseek.com/models",
            ],
        )
        self.assertEqual(
            candidate_models_endpoints(api_endpoint="https://open.bigmodel.cn/api/coding/paas/v4"),
            [
                "https://open.bigmodel.cn/api/coding/paas/v4/models",
                "https://open.bigmodel.cn/api/coding/paas/v4/v1/models",
            ],
        )

    def test_fallback_model_catalog_uses_claude_code_presets_for_one_iflytek(self) -> None:
        models = fallback_model_catalog(
            "https://one.iflytek.com/api/llm/console/chat",
            existing_models=[{"id": "claude-opus-4-8", "name": "用户已填模型"}],
            default_model="claude-opus-4-8",
        )

        self.assertEqual(models[0], {"id": "claude-opus-4-8", "name": "用户已填模型"})
        self.assertIn({"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6"}, models)
        self.assertNotIn({"id": "gpt-4.1-mini", "name": "GPT-4.1 mini"}, models)

    def test_extract_chat_content_supports_openai_and_anthropic_shapes(self) -> None:
        self.assertEqual(
            extract_chat_content({"choices": [{"message": {"content": " OK "}}]}),
            "OK",
        )
        self.assertEqual(
            extract_chat_content({"content": [{"type": "text", "text": "OK"}]}),
            "OK",
        )


if __name__ == "__main__":
    unittest.main()
