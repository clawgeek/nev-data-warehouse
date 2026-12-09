#!/usr/bin/env bash
# 轻量调度：无 DolphinScheduler 时用 crontab 兜底
# crontab: 30 1 * * * /opt/nev/scheduler/run_daily.sh >> /var/log/nev_dw.log 2>&1
set -euo pipefail
DT=${1:-$(date -d "yesterday" +%F)}
BASE=$(cd "$(dirname "$0")/.." && pwd)

echo "[$(date '+%F %T')] 开始跑批 dt=${DT}"
bash "${BASE}/sql/hive/03_run_all.sh" "${DT}"
bash "${BASE}/scheduler/quality_check.sh" "${DT}"
echo "[$(date '+%F %T')] 跑批结束 dt=${DT}"
