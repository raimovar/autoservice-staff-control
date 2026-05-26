#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
DOCKER_ENV = Path(os.environ.get("AUTOSERVICE_DOCKER_ENV", ROOT / "docker/.env"))

for raw_line in DOCKER_ENV.read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    os.environ.setdefault(key, value)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.live_probe_cleanup import LiveProbeCleanupPlan, cleanup_live_probe_entities_async


PLAN = LiveProbeCleanupPlan(
    master_ids=[
        "87a375f8-a38f-4503-94e1-f7b750501335",
        "7667408c-928a-457a-a3a4-bffac15e835d",
    ],
    customer_ids=[
        "e2847872-f658-4633-b53b-2d6b4131f043",
        "a07f8ec5-1664-4413-b053-8d9e6980bbc9",
    ],
    vehicle_ids=[
        "f88393ea-fc87-48dc-bbaa-0880c450f24e",
        "24f2259f-b30e-4fd9-8c36-122d627e36c8",
    ],
    task_ids=[
        "c97d88ef-8120-4c50-81f7-94fa9cb948a6",
        "128ac912-fe28-40cc-857f-0f5783c55df1",
    ],
)


async def main() -> None:
    summary = await cleanup_live_probe_entities_async(PLAN)
    print(json.dumps(summary.__dict__, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
