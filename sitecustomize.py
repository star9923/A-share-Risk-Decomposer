from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
SRC_DIRS = [
    ROOT / "apps" / "api" / "src",
    ROOT / "packages" / "domain" / "src",
    ROOT / "packages" / "adapters" / "src",
    ROOT / "packages" / "cli" / "src",
    ROOT / "packages" / "rules" / "src",
    ROOT / "packages" / "llm" / "src",
    ROOT / "packages" / "reports" / "src",
]

for src_dir in SRC_DIRS:
    src = str(src_dir)
    if src_dir.exists() and src not in sys.path:
        sys.path.insert(0, src)
