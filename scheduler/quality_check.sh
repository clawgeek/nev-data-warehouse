#!/usr/bin/env bash
# 数据质量校验：跑批最后一道关卡，任一校验失败即以非 0 退出，触发调度告警
# 用法：bash scheduler/quality_check.sh 2026-11-10
set -euo pipefail
DT=${1:?请传入日期}
FAIL=0

check() {
  local name=$1 sql=$2 min_rows=$3
  local rows
  rows=$(hive --silent -e "USE nev_dw; ${sql}" | tail -1 | tr -d '[:space:]')
  if [ -z "${rows}" ] || [ "${rows}" -lt "${min_rows}" ]; then
    echo "[FAIL] ${name}: 行数=${rows}，期望>=${min_rows}"
    FAIL=1
  else
    echo "[PASS] ${name}: ${rows} 行"
  fi
}

check "dwd_drive_electric" \
  "SELECT count(*) FROM dwd_drive_electric WHERE dt='${DT}'" 1
check "dwd_charge_log" \
  "SELECT count(*) FROM dwd_charge_log WHERE dt='${DT}'" 1
check "dws_daily_battery" \
  "SELECT count(*) FROM dws_daily_battery WHERE dt='${DT}'" 50
check "ads_month_mileage" \
  "SELECT count(*) FROM ads_month_mileage WHERE dt='${DT}'" 1

echo "[CHECK] 里程为负的记录数："
hive --silent -e "USE nev_dw; SELECT count(*) FROM dwd_drive_log WHERE dt='${DT}' AND distance_km < 0;"

if [ ${FAIL} -ne 0 ]; then
  echo "数据质量校验未通过，终止流程"
  exit 1
fi
echo "数据质量校验全部通过"
