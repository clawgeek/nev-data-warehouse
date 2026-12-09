-- ============================================================
-- DWD 层 ETL：ODS -> DWD
-- 执行：hive --hivevar dt=2026-11-10 -f sql/hive/dwd/02_dwd_etl.sql
-- 清洗规则：里程/时长异常剔除、维度关联补全、派生百公里能耗
-- ============================================================
USE nev_dw;

-- 1. 纯电模式
INSERT OVERWRITE TABLE dwd_drive_electric PARTITION (dt='${hivevar:dt}')
SELECT
    o.log_id, o.car_id, o.vin, o.model_id,
    m.brand, m.model_name, m.energy_type, m.vehicle_type,
    o.trip_id, o.start_time, o.end_time,
    o.distance_km, o.duration_sec,
    ROUND(o.distance_km / NULLIF(o.duration_sec / 3600.0, 0), 2) AS avg_speed_kmh,
    o.max_speed, o.start_soc, o.end_soc,
    o.energy_amount AS kwh,
    ROUND(o.energy_amount / NULLIF(o.distance_km, 0) * 100, 2) AS kwh_per_100km,
    sr.province, sr.city, sr.district,
    er.province, er.city
FROM ods_drive_log o
LEFT JOIN dim_car_model_info m ON o.model_id = m.model_id
LEFT JOIN dim_region_info sr ON o.start_region_id = sr.region_id
LEFT JOIN dim_region_info er ON o.end_region_id  = er.region_id
WHERE o.dt = '${hivevar:dt}'
  AND o.drive_mode = '纯电'
  AND o.distance_km > 0
  AND o.duration_sec > 0
  AND o.energy_amount > 0;

-- 2. 混动模式
INSERT OVERWRITE TABLE dwd_drive_hybrid PARTITION (dt='${hivevar:dt}')
SELECT
    o.log_id, o.car_id, o.vin, o.model_id,
    m.brand, m.model_name, m.energy_type, m.vehicle_type,
    o.trip_id, o.start_time, o.end_time,
    o.distance_km, o.duration_sec,
    ROUND(o.distance_km / NULLIF(o.duration_sec / 3600.0, 0), 2),
    o.max_speed, o.start_soc, o.end_soc,
    o.energy_amount AS kwh,
    ROUND(o.energy_amount / NULLIF(o.distance_km, 0) * 100, 2) AS kwh_per_100km,
    sr.province, sr.city, er.province
FROM ods_drive_log o
LEFT JOIN dim_car_model_info m ON o.model_id = m.model_id
LEFT JOIN dim_region_info sr ON o.start_region_id = sr.region_id
LEFT JOIN dim_region_info er ON o.end_region_id  = er.region_id
WHERE o.dt = '${hivevar:dt}'
  AND o.drive_mode = '混动'
  AND o.distance_km > 0 AND o.duration_sec > 0 AND o.energy_amount > 0;

-- 3. 新能源燃料模式
INSERT OVERWRITE TABLE dwd_drive_fuel PARTITION (dt='${hivevar:dt}')
SELECT
    o.log_id, o.car_id, o.vin, o.model_id,
    m.brand, m.model_name, m.energy_type, m.vehicle_type,
    o.trip_id, o.start_time, o.end_time,
    o.distance_km, o.duration_sec,
    ROUND(o.distance_km / NULLIF(o.duration_sec / 3600.0, 0), 2),
    o.max_speed,
    o.energy_amount AS fuel_l,
    ROUND(o.energy_amount / NULLIF(o.distance_km, 0) * 100, 2) AS l_per_100km,
    sr.province, sr.city
FROM ods_drive_log o
LEFT JOIN dim_car_model_info m ON o.model_id = m.model_id
LEFT JOIN dim_region_info sr ON o.start_region_id = sr.region_id
WHERE o.dt = '${hivevar:dt}'
  AND o.drive_mode = '新能源燃料'
  AND o.distance_km > 0 AND o.duration_sec > 0 AND o.energy_amount > 0;

-- 4. 充电明细
INSERT OVERWRITE TABLE dwd_charge_log PARTITION (dt='${hivevar:dt}')
SELECT
    c.charge_id, c.car_id, c.vin, c.station_id,
    s.station_name, s.operator,
    c.charger_id, ch.charger_type, ch.power_kw,
    c.start_time, c.end_time, c.soc_start, c.soc_end,
    c.kwh, c.amount, c.charge_type, c.period_type, c.region_id,
    ROUND((c.soc_end - c.soc_start) / NULLIF(c.kwh, 0) * 100, 2) AS kwh_per_100soc,
    ROUND(c.amount / NULLIF(c.kwh, 0), 3) AS unit_price
FROM ods_charge_log c
LEFT JOIN dim_charge_station_info s ON c.station_id = s.station_id
LEFT JOIN dim_charger_info ch ON c.charger_id = ch.charger_id
WHERE c.dt = '${hivevar:dt}'
  AND c.kwh > 0 AND c.amount >= 0;

-- 5. 故障明细
INSERT OVERWRITE TABLE dwd_fault_log PARTITION (dt='${hivevar:dt}')
SELECT
    f.fault_id, f.car_id, f.vin, f.model_id,
    m.brand, m.model_name, m.energy_type,
    f.fault_time, f.fault_code, f.fault_level, f.component, f.description,
    r.province, r.city
FROM ods_fault_log f
LEFT JOIN dim_car_model_info m ON f.model_id = m.model_id
LEFT JOIN dim_region_info r ON f.region_id = r.region_id
WHERE f.dt = '${hivevar:dt}'
  AND f.fault_code IS NOT NULL;

-- 6. 电机明细
INSERT OVERWRITE TABLE dwd_motor_log PARTITION (dt='${hivevar:dt}')
SELECT
    o.log_id, o.car_id, o.motor_id, o.model_id, m.brand, m.model_name,
    o.log_time, o.rpm, o.torque_nm, o.temperature, o.voltage
FROM ods_motor_log o
LEFT JOIN dim_car_model_info m ON o.model_id = m.model_id
WHERE o.dt = '${hivevar:dt}'
  AND o.rpm BETWEEN 0 AND 20000
  AND o.temperature BETWEEN -40 AND 150;

-- 7. 电池组明细
INSERT OVERWRITE TABLE dwd_battery_log PARTITION (dt='${hivevar:dt}')
SELECT
    b.log_id, b.car_id, b.battery_id, b.model_id, m.brand, m.model_name, m.battery_kwh,
    b.log_time, b.pack_temp, b.cell_temp_max, b.cell_temp_min,
    ROUND(b.cell_temp_max - b.cell_temp_min, 1) AS cell_temp_diff,
    b.soc, b.soh, b.voltage
FROM ods_battery_log b
LEFT JOIN dim_car_model_info m ON b.model_id = m.model_id
WHERE b.dt = '${hivevar:dt}'
  AND b.pack_temp BETWEEN -40 AND 120
  AND b.soc BETWEEN 0 AND 100;
