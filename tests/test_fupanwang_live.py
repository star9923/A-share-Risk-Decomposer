from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from a_share_risk_adapters.contracts import parse_contract
from a_share_risk_adapters.fupanwang_live import fetch_fupanwang_contracts, parse_fupanwang_document


ROOT = Path(__file__).resolve().parents[1]


class FupanwangLiveTests(unittest.TestCase):
    def test_parse_json_document_outputs_contracts(self) -> None:
        document = json.dumps(
            {
                "data": {
                    "symbol": "600001",
                    "as_of_date": "2026-06-19",
                    "capital_flow": {"主力净额": "-6800万", "大单净额": "-2300万"},
                    "theme_event": {"热点题材": "低空经济、军工信息化", "板块涨停数": "6"},
                }
            },
            ensure_ascii=False,
        )

        snapshot = parse_fupanwang_document(document, source_url="https://600001.fupanwang.com/")
        contracts = [parse_contract(item) for item in fetchless_contracts(snapshot)]

        self.assertEqual(snapshot["symbol"], "600001")
        self.assertEqual(snapshot["as_of_date"], "2026-06-19")
        self.assertEqual(contracts[0].capital.main_net_inflow_wan if contracts[0].capital else None, -6800.0)
        self.assertEqual(contracts[1].logic.sector_resonance if contracts[1].logic else None, "strong")

    def test_parse_html_visible_labels(self) -> None:
        html = """
        <html><body>
          <h1>600001 复盘 2026-06-19</h1>
          <section>主力净额：-6800万 大单净额：-2300万 买卖比：0.82 连续流向天数：-4</section>
          <section>热点题材：低空经济、军工信息化、国产替代 异动原因：板块异动带动 新催化：政策催化扩散 板块涨停数：6 龙头数量：3 题材热度：91 基本面提醒：收入增速尚未验证</section>
        </body></html>
        """

        snapshot = parse_fupanwang_document(html, source_url="https://600001.fupanwang.com/")
        contracts = [parse_contract(item) for item in fetchless_contracts(snapshot)]

        self.assertEqual(snapshot["symbol"], "600001")
        self.assertEqual(snapshot["as_of_date"], "2026-06-19")
        self.assertEqual(contracts[0].capital.flow_streak_days if contracts[0].capital else None, -4)
        self.assertIn("低空经济", contracts[1].research_note)

    def test_parse_embedded_json_script(self) -> None:
        html = """
        <html><body>
          <script type="application/json" id="__NEXT_DATA__">
            {"props":{"pageProps":{"snapshot":{"symbol":"600001","as_of_date":"2026-06-19","capital_flow":{"主力净额":"-6800万"},"theme_event":{"热点题材":"低空经济"}}}}}
          </script>
        </body></html>
        """

        snapshot = parse_fupanwang_document(html, source_url="https://600001.fupanwang.com/")

        self.assertEqual(snapshot["symbol"], "600001")
        self.assertEqual(snapshot["capital_flow"]["主力净额"], "-6800万")

    def test_parse_html_requires_date_when_page_has_none(self) -> None:
        html = "<html><body>600001 主力净额：-6800万</body></html>"

        with self.assertRaisesRegex(ValueError, "as_of_date"):
            parse_fupanwang_document(html, source_url="https://600001.fupanwang.com/")

    def test_fetch_uses_urlopen_compatible_fetcher(self) -> None:
        class Response:
            url = "https://600001.fupanwang.com/"
            headers = {}

            def read(self) -> bytes:
                return b'{"symbol":"600001","as_of_date":"2026-06-19","capital_flow":{"main_net_amount_wan":-1},"theme_event":{"hot_topics":["x"]}}'

        def fake_fetch(request, timeout: float):
            self.assertIn("600001.fupanwang.com", request.full_url)
            self.assertEqual(timeout, 3.0)
            return Response()

        fetched = fetch_fupanwang_contracts(symbol="600001", timeout=3.0, fetch_url=fake_fetch)

        self.assertEqual(fetched.snapshot["symbol"], "600001")
        self.assertEqual([item["kind"] for item in fetched.contracts], ["capital_flow", "theme_event"])

    def test_cli_fetches_file_url_and_ingests_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            page = root / "600001.html"
            db_path = root / "fupanwang.db"
            page.write_text(
                "<html><body>600001 2026-06-19 主力净额：-6800万 热点题材：低空经济 板块涨停数：6</body></html>",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "fetch_fupanwang.py"),
                    page.as_uri(),
                    "--db",
                    str(db_path),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )

        payload = json.loads(result.stdout)
        self.assertEqual(payload["snapshot"]["symbol"], "600001")
        self.assertEqual(len(payload["contracts"]), 2)
        self.assertEqual(len(payload["ingest"]["applied"]), 2)


def fetchless_contracts(snapshot: dict) -> list[dict]:
    from a_share_risk_adapters.fupanwang import snapshot_to_contracts

    return snapshot_to_contracts(snapshot)


if __name__ == "__main__":
    unittest.main()
