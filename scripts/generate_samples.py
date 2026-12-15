"""Generate procedural sample artwork for storefront template previews (no stock photos).

Usage: apps/api/.venv/Scripts/python scripts/generate_samples.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from common.sample_images import landscape  # noqa: E402

OUT = ROOT / "apps" / "web" / "public" / "samples"
OUT.mkdir(parents=True, exist_ok=True)
for i in range(12):
    w, h = (1200, 900) if i % 3 else (900, 1200)
    landscape(w, h, i).save(OUT / f"sample-{i + 1}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
print(f"Wrote 12 samples to {OUT}")
