-- ============================================================
-- DWD 层建表：清洗后的明细事实表，ORC + snappy，按 dt 分区
-- 划分原则：一行 = 一次业务事件（行程 / 充电 / 故障 / 采样）
-- ============================================================
USE nev_dw;

-- 1. 纯电模式行驶明细
CREATE TABLE IF NOT EXISTS dwd_drive_electric (
    log_id            STRING COMMENT '日志ID',
    car_id            STRING COMMENT '车辆ID',
    vin               STRING COMMENT '车架号',
    model_id          BIGINT COMMENT '车型ID',
    brand             STRING COMMENT '品牌',
    model_name        STRING COMMENT '车型',
    energy_type       STRING COMMENT '能源类型',
    vehicle_type      STRING COMMENT '车身类型',
    trip_id           STRING COMMENT '行程ID',
    start_time        STRING COMMENT '开始时间',
    end_time          STRING COMMENT '结束时间',
    distance_km       DOUBLE COMMENT '里程(km)',
    duration_sec      INT    COMMENT '时长(s)',
    avg_speed_kmh     DOUBLE COMMENT '平均速度',
    max_speed         DOUBLE COMMENT '最高速度',
    start_soc         DOUBLE COMMENT '出发电量',
    end_soc           DOUBLE COMMENT '结束电量',
    kwh               DOUBLE COMMENT '耗电量(kWh)',
    kwh_per_100km     DOUBLE COMMENT '百公里电耗',
    start_province    STRING COMMENT '出发省',
    start_city        STRING COMMENT '出发市',
    start_district    STRING COMMENT '出发区县',
    end_province      STRING COMMENT '到达省',
    end_city          STRING COMMENT '到达市'
)
COMMENT '纯电模式行驶明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 2. 混动模式行驶明细（电量口径）
CREATE TABLE IF NOT EXISTS dwd_drive_hybrid (
    log_id         STRING,
    car_id         STRING,
    vin            STRING,
    model_id       BIGINT,
    brand          STRING,
    model_name     STRING,
    energy_type    STRING,
    vehicle_type   STRING,
    trip_id        STRING,
    start_time     STRING,
    end_time       STRING,
    distance_km    DOUBLE,
    duration_sec   INT,
    avg_speed_kmh  DOUBLE,
    max_speed      DOUBLE,
    start_soc      DOUBLE,
    end_soc        DOUBLE,
    kwh            DOUBLE COMMENT '耗电量(kWh)',
    kwh_per_100km  DOUBLE,
    start_province STRING,
    start_city     STRING,
    end_province   STRING
)
COMMENT '混动模式行驶明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 3. 新能源燃料模式行驶明细（油耗口径）
CREATE TABLE IF NOT EXISTS dwd_drive_fuel (
    log_id         STRING,
    car_id         STRING,
    vin            STRING,
    model_id       BIGINT,
    brand          STRING,
    model_name     STRING,
    energy_type    STRING,
    vehicle_type   STRING,
    trip_id        STRING,
    start_time     STRING,
    end_time       STRING,
    distance_km    DOUBLE,
    duration_sec   INT,
    avg_speed_kmh  DOUBLE,
    max_speed      DOUBLE,
    fuel_l         DOUBLE COMMENT '燃料消耗(L)',
    l_per_100km    DOUBLE COMMENT '百公里油耗(L)',
    start_province STRING,
    start_city     STRING
)
COMMENT '新能源燃料模式行驶明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 4. 充电明细
CREATE TABLE IF NOT EXISTS dwd_charge_log (
    charge_id      STRING,
    car_id         STRING,
    vin            STRING,
    station_id     STRING,
    station_name   STRING,
    operator       STRING,
    charger_id     STRING,
    charger_type   STRING,
    power_kw       DOUBLE,
    start_time     STRING,
    end_time       STRING,
    soc_start      DOUBLE,
    soc_end        DOUBLE,
    kwh            DOUBLE,
    amount         DOUBLE,
    charge_type    STRING COMMENT '快充/慢充（来自订单）',
    period_type    STRING,
    region_id      BIGINT,
    kwh_per_100soc DOUBLE COMMENT '每提升1%SOC所需电量',
    unit_price     DOUBLE COMMENT '实际单价(元/kWh)'
)
COMMENT '充电明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 5. 故障明细
CREATE TABLE IF NOT EXISTS dwd_fault_log (
    fault_id     STRING,
    car_id       STRING,
    vin          STRING,
    model_id     BIGINT,
    brand        STRING,
    model_name   STRING,
    energy_type  STRING,
    fault_time   STRING,
    fault_code   STRING,
    fault_level  INT,
    component    STRING,
    description  STRING,
    province     STRING,
    city         STRING
)
COMMENT '故障告警明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 6. 电机明细
CREATE TABLE IF NOT EXISTS dwd_motor_log (
    log_id      STRING,
    car_id      STRING,
    motor_id    STRING,
    model_id    BIGINT,
    brand       STRING,
    model_name  STRING,
    log_time    STRING,
    rpm         INT,
    torque_nm   DOUBLE,
    temperature DOUBLE,
    voltage     DOUBLE
)
COMMENT '电机采样明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 7. 电池组明细
CREATE TABLE IF NOT EXISTS dwd_battery_log (
    log_id         STRING,
    car_id         STRING,
    battery_id     STRING,
    model_id       BIGINT,
    brand          STRING,
    model_name     STRING,
    battery_kwh    DOUBLE,
    log_time       STRING,
    pack_temp      DOUBLE,
    cell_temp_max  DOUBLE,
    cell_temp_min  DOUBLE,
    cell_temp_diff DOUBLE,
    soc            DOUBLE,
    soh            DOUBLE,
    voltage        DOUBLE
)
COMMENT '电池组采样明细'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

-- 统一行程视图：供 DWS 层跨模式聚合
CREATE OR REPLACE VIEW dwd_drive_log AS
SELECT dt, log_id, car_id, vin, model_id, brand, model_name, energy_type, vehicle_type,
       trip_id, '纯电' AS drive_mode, start_time, end_time, distance_km, duration_sec,
       avg_speed_kmh, max_speed, start_soc, end_soc, kwh, NULL AS fuel_l,
       kwh_per_100km, NULL AS l_per_100km, start_province, start_city, end_province, end_city
FROM dwd_drive_electric
UNION ALL
SELECT dt, log_id, car_id, vin, model_id, brand, model_name, energy_type, vehicle_type,
       trip_id, '混动' AS drive_mode, start_time, end_time, distance_km, duration_sec,
       avg_speed_kmh, max_speed, start_soc, end_soc, kwh, NULL AS fuel_l,
       kwh_per_100km, NULL AS l_per_100km, start_province, start_city, end_province, NULL
FROM dwd_drive_hybrid
UNION ALL
SELECT dt, log_id, car_id, vin, model_id, brand, model_name, energy_type, vehicle_type,
       trip_id, '新能源燃料' AS drive_mode, start_time, end_time, distance_km, duration_sec,
       avg_speed_kmh, max_speed, NULL, NULL, NULL AS kwh, fuel_l,
       NULL AS kwh_per_100km, l_per_100km, start_province, start_city, NULL, NULL
FROM dwd_drive_fuel;
