#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
for src in (
    ROOT / "apps" / "api" / "src",
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "adapters" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
):
    src_text = str(src)
    if src.exists() and src_text not in sys.path:
        sys.path.insert(0, src_text)

from a_share_risk_api.stdlib_server import create_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the zero-dependency local A-share risk API.")
    parser.add_argument("--db", default=str(ROOT / "data" / "a_share_risk.db"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    server = create_server(db_path=Path(args.db), host=args.host, port=args.port)
    host, port = server.server_address
    print(f"Serving A-share Risk Dev API on http://{host}:{port} using {args.db}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.", file=sys.stderr)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
