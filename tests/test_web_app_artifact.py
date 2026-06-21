from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WebAppArtifactTests(unittest.TestCase):
    def test_next_page_contains_expected_workbench_views(self) -> None:
        page = (ROOT / "apps" / "web" / "app" / "page.tsx").read_text(encoding="utf-8")
        settings_panel = (ROOT / "apps" / "web" / "app" / "ModelSettingsPanel.tsx").read_text(encoding="utf-8")
        settings_route = (ROOT / "apps" / "web" / "app" / "api" / "llm-settings" / "route.ts").read_text(encoding="utf-8")
        models_route = (
            ROOT / "apps" / "web" / "app" / "api" / "llm-settings" / "models" / "route.ts"
        ).read_text(encoding="utf-8")
        test_route = (
            ROOT / "apps" / "web" / "app" / "api" / "llm-settings" / "test" / "route.ts"
        ).read_text(encoding="utf-8")
        styles = (ROOT / "apps" / "web" / "app" / "globals.css").read_text(encoding="utf-8")
        layout = (ROOT / "apps" / "web" / "app" / "layout.tsx").read_text(encoding="utf-8")
        api = (ROOT / "apps" / "web" / "lib" / "api.ts").read_text(encoding="utf-8")
        sample = (ROOT / "apps" / "web" / "lib" / "sample-data.ts").read_text(encoding="utf-8")

        self.assertIn("loadWorkbenchData", page)
        self.assertIn("searchParams", page)
        self.assertIn("scan-search", page)
        self.assertIn('name="symbol"', page)
        self.assertIn("代码/名称", page)
        self.assertIn("单票拆解", page)
        self.assertIn("扫描榜单", page)
        self.assertIn("回测摘要", page)
        self.assertIn("模型设置", page)
        self.assertIn("AI增强与数据覆盖", page)
        self.assertIn("近7日K线", page)
        self.assertIn("扩展证据", page)
        self.assertIn("API 协议", settings_panel)
        self.assertIn("API 端点", settings_panel)
        self.assertIn("模型列表端点（可选）", settings_panel)
        self.assertIn("models_endpoint", settings_panel)
        self.assertIn("API Key", settings_panel)
        self.assertIn("模型列表", settings_panel)
        self.assertIn("fetchModels", settings_panel)
        self.assertIn("testConnection", settings_panel)
        self.assertIn("测试连接", settings_panel)
        self.assertIn("已获取", settings_panel)
        self.assertIn("本地预设兜底", settings_panel)
        self.assertNotIn("模型列表自动获取暂未接入", settings_panel)
        self.assertIn("/settings/llm", settings_route)
        self.assertIn("/settings/llm/models", models_route)
        self.assertIn("/settings/llm/test", test_route)
        self.assertIn(".scan-search", styles)
        self.assertIn(".ai-panel", styles)
        self.assertIn(".model-settings", styles)
        self.assertIn("background: var(--panel)", styles)
        self.assertNotIn("#29292d", styles)
        self.assertIn(".evidence-list", styles)
        self.assertIn(".bucket-grid", styles)
        self.assertIn(".notice-panel", styles)
        self.assertIn("@media", styles)
        self.assertIn("ReactNode", layout)
        self.assertIn("/analysis/run-from-db", api)
        self.assertIn("/scans/run-from-db", api)
        self.assertIn("/backtests/run-from-db", api)
        self.assertIn('cache: "no-store"', api)
        self.assertIn("withSampleFallback", api)
        self.assertIn("ApiRequestError", api)
        self.assertIn("本地 SQLite 没有找到", api)
        self.assertIn("自动尝试入库", api)
        self.assertIn("A_SHARE_API_BASE_URL", api)
        self.assertIn("价格反弹 + 主力净流出", sample)
        self.assertIn("AI/Skill增强视角", sample)
        self.assertIn("题材很热 + 基本面变差", sample)


if __name__ == "__main__":
    unittest.main()
