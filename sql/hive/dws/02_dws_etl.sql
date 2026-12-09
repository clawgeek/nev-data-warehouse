-- ============================================================
-- DWS 层 ETL：DWD -> DWS
-- 执行：hive --hivevar dt=2026-11-10 -f sql/hive/dws/02_dws_etl.sql
-- ============================================================
USE nev_dw;

-- 1. 单次行程汇总（三种模式统一口径）
INSERT OVERWRITE TABLE dws_trip_summary PARTITION (dt='${hivevar:dt}')
SELECT
    car_id, trip_id,
    MAX(brand) AS brand, MAX(model_id) AS model_id, MAX(model_name) AS model_name,
    MAX(energy_type) AS energy_type, MAX(drive_mode) AS drive_mode,
    MIN(start_time) AS start_time, MAX(end_time) AS end_time,
    SUM(distance_km) AS distance_km,
    SUM(duration_sec) AS duration_sec,
    ROUND(SUM(distance_km) / NULLIF(SUM(duration_sec) / 3600.0, 0), 2) AS avg_speed_kmh,
    ROUND(SUM(COALESCE(kwh, 0)), 2) AS kwh,
    ROUND(SUM(COALESCE(fuel_l, 0)), 2) AS fuel_l,
    ROUND(SUM(COALESCE(kwh, 0)) / NULLIF(SUM(distance_km), 0) * 100, 2) AS kwh_per_100km,
    ROUND(SUM(COALESCE(fuel_l, 0)) / NULLIF(SUM(distance_km), 0) * 100, 2) AS l_per_100km
FROM dwd_drive_log
WHERE dt = '${hivevar:dt}'
GROUP BY car_id, trip_id;

-- 2. 车辆单日里程
INSERT OVERWRITE TABLE dws_daily_mileage PARTITION (dt='${hivevar:dt}')
SELECT
    car_id,
    MAX(brand) AS brand, MAX(model_id) AS model_id, MAX(energy_type) AS energy_type,
    COUNT(DISTINCT trip_id) AS trip_cnt,
    ROUND(SUM(distance_km), 2) AS mileage_km,
    ROUND(SUM(COALESCE(kwh, 0)), 2) AS kwh,
    ROUND(SUM(COALESCE(fuel_l, 0)), 2) AS fuel_l
FROM dwd_drive_log
WHERE dt = '${hivevar:dt}'
GROUP BY car_id;

-- 3. 车辆单日充电
INSERT OVERWRITE TABLE dws_daily_charge PARTITION (dt='${hivevar:dt}')
SELECT
    car_id,
    COUNT(*) AS charge_cnt,
    ROUND(SUM(kwh), 2) AS kwh,
    ROUND(SUM(amount), 2) AS amount,
    ROUND(AVG(unit_price), 3) AS avg_unit_price
FROM dwd_charge_log
WHERE dt = '${hivevar:dt}'
GROUP BY car_id;

-- 4. 单日告警汇总
INSERT OVERWRITE TABLE dws_daily_fault PARTITION (dt='${hivevar:dt}')
SELECT
    brand, model_name, fault_code, description,
    COUNT(*) AS fault_cnt,
    MAX(fault_level) AS max_level,
    COUNT(DISTINCT car_id) AS affected_cars
FROM dwd_fault_log
WHERE dt = '${hivevar:dt}'
GROUP BY brand, model_name, fault_code, description;

-- 5. 单日电机汇总
INSERT OVERWRITE TABLE dws_daily_motor PARTITION (dt='${hivevar:dt}')
SELECT
    car_id, MAX(brand) AS brand,
    COUNT(*) AS sample_cnt,
    ROUND(AVG(rpm), 1) AS avg_rpm,
    ROUND(MAX(torque_nm), 1) AS max_torque,
    ROUND(AVG(temperature), 1) AS avg_temp,
    ROUND(MAX(temperature), 1) AS max_temp
FROM dwd_motor_log
WHERE dt = '${hivevar:dt}'
GROUP BY car_id;

-- 6. 单日电池组汇总
INSERT OVERWRITE TABLE dws_daily_battery PARTITION (dt='${hivevar:dt}')
SELECT
    car_id, MAX(brand) AS brand, MAX(model_name) AS model_name, MAX(battery_kwh) AS battery_kwh,
    COUNT(*) AS sample_cnt,
    ROUND(AVG(pack_temp), 2) AS avg_pack_temp,
    ROUND(MAX(cell_temp_max), 2) AS max_cell_temp,
    ROUND(MIN(cell_temp_min), 2) AS min_cell_temp,
    ROUND(AVG(soc), 2) AS avg_soc,
    ROUND(AVG(soh), 2) AS avg_soh,
    SUM(IF(cell_temp_max >= 45, 1, 0)) AS overheat_cnt
FROM dwd_battery_log
WHERE dt = '${hivevar:dt}'
GROUP BY car_id;
