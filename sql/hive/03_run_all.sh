#!/usr/bin/env bash
# 数仓一键跑批（ODS 装载 -> DWD -> DWS -> ADS），供 DolphinScheduler Shell 任务调用
# 用法：bash sql/hive/03_run_all.sh 2026-11-10
set -euo pipefail
DT=${1:?请传入日期，例如 2026-11-10}
HIVEVAR="--hivevar dt=${DT}"

echo "===== [1/5] ODS 分区装载 ${DT} ====="
bash "$(dirname "$0")/ods/02_ods_load.sh" "${DT}"

echo "===== [2/5] DWD 清洗 ====="
hive ${HIVEVAR} -f "$(dirname "$0")/dwd/02_dwd_etl.sql"

echo "===== [3/5] DWS 汇总 ====="
hive ${HIVEVAR} -f "$(dirname "$0")/dws/02_dws_etl.sql"

echo "===== [4/5] ADS 指标 ====="
hive ${HIVEVAR} -f "$(dirname "$0")/ads/02_ads_etl.sql"

echo "===== [5/5] 指标行数校验 ====="
hive -e "
USE nev_dw;
SELECT 'ads_month_mileage', count(*) FROM ads_month_mileage WHERE dt='${DT}'
UNION ALL SELECT 'ads_energy_charge', count(*) FROM ads_energy_charge WHERE dt='${DT}'
UNION ALL SELECT 'ads_month_fault', count(*) FROM ads_month_fault WHERE dt='${DT}'
UNION ALL SELECT 'ads_month_battery_temp', count(*) FROM ads_month_battery_temp WHERE dt='${DT}';
"
echo "===== 跑批完成 ${DT} ====="
