#!/usr/bin/env bash
# 本地一键生成示例数据（维度 + 30 天日志），不需要集群
set -euo pipefail
BASE=$(cd "$(dirname "$0")/.." && pwd)
PY=${PYTHON:-python3}

"${PY}" "${BASE}/datagen/generate_dim.py" --out "${BASE}/datagen/output/dim" --cars 200
"${PY}" "${BASE}/datagen/generate_log.py" --days "${DAYS:-30}" --cars "${CARS:-80}" \
  --start "${START:-2026-11-10}" --dim "${BASE}/datagen/output/dim" --out "${BASE}/datagen/output/log"

echo "示例数据生成完成：${BASE}/datagen/output"
