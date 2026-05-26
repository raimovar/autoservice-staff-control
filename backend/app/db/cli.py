from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from app.db.migrations import current_revision, project_root, upgrade


REQUIRED_ENV_NAMES = (
    "ADMIN_LOGIN",
    "ADMIN_PASSWORD",
    "AUTH_SECRET_KEY",
    "MASTER_TELEGRAM_BOT_SECRET",
)


def _load_backend_env_defaults() -> None:
    if all(os.environ.get(name) for name in REQUIRED_ENV_NAMES):
        return

    env_candidates = (
        Path.cwd() / ".env",
        Path.cwd().parent / "docker/.env",
        project_root() / "docker/.env",
    )
    for env_path in env_candidates:
        if not env_path.exists():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
        if all(os.environ.get(name) for name in REQUIRED_ENV_NAMES):
            return


def main() -> int:
    _load_backend_env_defaults()

    parser = argparse.ArgumentParser(description="Database migration helper")
    parser.add_argument("command", choices=["upgrade", "current"], help="Migration command")
    args = parser.parse_args()

    try:
        if args.command == "upgrade":
            payload = {"applied": upgrade()}
        else:
            payload = {"current_revision": current_revision()}
    except Exception as exc:  # pragma: no cover
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
