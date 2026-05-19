#!/usr/bin/env bash
set -euo pipefail
cp -n docker/.env.example docker/.env || true
echo "Bootstrap completed"
