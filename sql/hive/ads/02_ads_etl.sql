-- ============================================================
-- ADS 层 ETL：DWD/DWS -> ADS
-- 执行：hive --hivevar dt=2026-11-10 -f sql/hive/ads/02_ads_etl.sql
-- 口径说明见 docs/metrics.md
-- ============================================================
USE nev_dw;

-- 1. 月度里程统计（品牌 × 能源类型，月累计）
INSERT OVERWRITE TABLE ads_month_mileage PARTITION (dt='${hivevar:dt}')
SELECT
    substr(dt, 1, 7) AS month,
    brand, energy_type,
    COUNT(DISTINCT car_id) AS car_cnt,
    COUNT(DISTINCT trip_id) AS trip_cnt,
    ROUND(SUM(distance_km), 1) AS total_km,
    ROUND(AVG(distance_km), 2) AS avg_trip_km,
    ROUND(SUM(COALESCE(kwh, 0)), 2) AS total_kwh
FROM dwd_drive_log
WHERE substr(dt, 1, 7) = substr('${hivevar:dt}', 1, 7)
GROUP BY substr(dt, 1, 7), brand, energy_type;

-- 2. 最近 7 天里程（按品牌）
INSERT OVERWRITE TABLE ads_last7d_mileage PARTITION (dt='${hivevar:dt}')
SELECT
    brand,
    COUNT(DISTINCT car_id) AS car_cnt,
    COUNT(DISTINCT trip_id) AS trip_cnt,
    ROUND(SUM(distance_km), 1) AS total_km,
    ROUND(AVG(distance_km), 2) AS avg_trip_km
FROM dwd_drive_log
WHERE dt >= date_format(date_sub(to_date('${hivevar:dt}', 'yyyy-MM-dd'), 6), 'yyyy-MM-dd')
  AND dt <= '${hivevar:dt}'
GROUP BY brand;

-- 3. 不同车身类型月度行程
INSERT OVERWRITE TABLE ads_month_trip_by_type PARTITION (dt='${hivevar:dt}')
SELECT
    substr(dt, 1, 7) AS month,
    vehicle_type, energy_type,
    COUNT(DISTINCT trip_id) AS trip_cnt,
    ROUND(AVG(distance_km), 2) AS avg_trip_km,
    ROUND(SUM(distance_km), 1) AS total_km,
    ROUND(AVG(avg_speed_kmh), 1) AS avg_speed
FROM dwd_drive_log
WHERE substr(dt, 1, 7) = substr('${hivevar:dt}', 1, 7)
GROUP BY substr(dt, 1, 7), vehicle_type, energy_type;

-- 4. 告警月度汇总
INSERT OVERWRITE TABLE ads_month_fault PARTITION (dt='${hivevar:dt}')
SELECT
    substr(dt, 1, 7) AS month,
    fault_code, description, component,
    COUNT(*) AS fault_cnt,
    COUNT(DISTINCT car_id) AS affected_cars,
    ROUND(COUNT(*) / COUNT(DISTINCT car_id), 2) AS faults_per_car
FROM dwd_fault_log
WHERE substr(dt, 1, 7) = substr('${hivevar:dt}', 1, 7)
GROUP BY substr(dt, 1, 7), fault_code, description, component;

-- 5. 温控月度汇总（基于 DWS 单日电池汇总再聚合）
INSERT OVERWRITE TABLE ads_month_battery_temp PARTITION (dt='${hivevar:dt}')
SELECT
    substr(dt, 1, 7) AS month,
    brand,
    ROUND(AVG(avg_pack_temp), 2) AS avg_pack_temp,
    ROUND(MAX(max_cell_temp), 2) AS max_cell_temp,
    ROUND(AVG(avg_soc), 1) AS avg_soc,
    SUM(overheat_cnt) AS overheat_samples,
    COUNT(DISTINCT car_id) AS car_cnt
FROM dws_daily_battery
WHERE substr(dt, 1, 7) = substr('${hivevar:dt}', 1, 7)
GROUP BY substr(dt, 1, 7), brand;

-- 6. 充电指标（快充 / 慢充）
INSERT OVERWRITE TABLE ads_energy_charge PARTITION (dt='${hivevar:dt}')
SELECT
    substr(dt, 1, 7) AS month,
    charge_type,
    COUNT(*) AS charge_cnt,
    ROUND(SUM(kwh), 2) AS total_kwh,
    ROUND(SUM(amount), 2) AS total_amount,
    ROUND(AVG(unit_price), 3) AS avg_unit_price,
    ROUND(AVG(kwh), 2) AS avg_kwh_per_charge
FROM dwd_charge_log
WHERE substr(dt, 1, 7) = substr('${hivevar:dt}', 1, 7)
GROUP BY substr(dt, 1, 7), charge_type;

-- 7. 旅次消耗（车型口径：只统计产生电耗的行程）
INSERT OVERWRITE TABLE ads_trip_energy PARTITION (dt='${hivevar:dt}')
SELECT
    brand, model_name, energy_type,
    COUNT(*) AS trip_cnt,
    ROUND(AVG(distance_km), 2) AS avg_trip_km,
    ROUND(AVG(kwh_per_100km), 2) AS avg_kwh_per_100km,
    ROUND(SUM(kwh), 1) AS total_kwh,
    ROUND(SUM(distance_km), 1) AS total_km
FROM dws_trip_summary
WHERE dt <= '${hivevar:dt}' AND kwh > 0
GROUP BY brand, model_name, energy_type;

-- 8. 最近 100km 能耗（按车，取累计里程首次超过 100km 的窗口）
INSERT OVERWRITE TABLE ads_last100km_energy PARTITION (dt='${hivevar:dt}')
SELECT
    car_id, brand, model_name,
    ROUND(MAX(cum_km), 1) AS window_km,
    ROUND(MAX(cum_kwh), 2) AS window_kwh,
    ROUND(MAX(cum_kwh) / NULLIF(MAX(cum_km), 0) * 100, 2) AS kwh_per_100km
FROM (
    SELECT
        car_id, brand, model_name, start_time, distance_km, kwh,
        SUM(distance_km) OVER (PARTITION BY car_id ORDER BY start_time DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_km,
        SUM(kwh) OVER (PARTITION BY car_id ORDER BY start_time DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_kwh
    FROM dws_trip_summary
    WHERE dt <= '${hivevar:dt}' AND kwh > 0 AND distance_km > 0
) t
WHERE cum_km <= 120
GROUP BY car_id, brand, model_name;

-- 9. 汽车类型平均能耗
INSERT OVERWRITE TABLE ads_avg_energy_by_type PARTITION (dt='${hivevar:dt}')
SELECT
    energy_type, vehicle_type,
    ROUND(AVG(kwh_per_100km), 2) AS avg_kwh_per_100km,
    ROUND(AVG(l_per_100km), 2) AS avg_l_per_100km,
    COUNT(*) AS trip_cnt
FROM dws_trip_summary
WHERE dt <= '${hivevar:dt}'
  AND (kwh_per_100km IS NOT NULL OR l_per_100km IS NOT NULL)
GROUP BY energy_type, vehicle_type;
