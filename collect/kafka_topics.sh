#!/usr/bin/env bash
# Kafka 主题初始化：日志主题按分区 3、副本 2 创建（生产环境按集群规模调整）
set -euo pipefail
BROKER=${BROKER:-hadoop102:9092}

for T in ods_drive_log ods_charge_log ods_fault_log ods_motor_log ods_battery_log; do
  kafka-topics.sh --bootstrap-server "${BROKER}" --create --if-not-exists \
    --topic "${T}" --partitions 3 --replication-factor 2 \
    --config retention.ms=604800000
done

kafka-topics.sh --bootstrap-server "${BROKER}" --list | grep '^ods_'
