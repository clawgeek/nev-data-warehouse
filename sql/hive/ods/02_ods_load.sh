#!/usr/bin/env bash
# ODS 层分区挂载脚本：Flume 已把文件写到 /warehouse/nev/ods/<table>/dt=YYYY-MM-DD
# 用法：bash sql/hive/ods/02_ods_load.sh 2026-11-10
set -euo pipefail
DT=${1:?请传入日期，例如 2026-11-10}
TABLES=(ods_drive_log ods_charge_log ods_fault_log ods_motor_log ods_battery_log)

for T in "${TABLES[@]}"; do
  hive --silent -e "
    USE nev_dw;
    ALTER TABLE ${T} ADD IF NOT EXISTS PARTITION (dt='${DT}')
    LOCATION '/warehouse/nev/ods/${T}/dt=${DT}';
    SELECT '${T}', count(*) FROM ${T} WHERE dt='${DT}';
  "
done
