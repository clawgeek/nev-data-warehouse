-- ============================================================
-- DWS 层建表：按主题轻度汇总，粒度为「单次行程 / 单日 / 单次充电」
-- ============================================================
USE nev_dw;

CREATE TABLE IF NOT EXISTS dws_trip_summary (
    car_id         STRING COMMENT '车辆ID',
    trip_id        STRING COMMENT '行程ID',
    brand          STRING,
    model_id       BIGINT,
    model_name     STRING,
    energy_type    STRING,
    drive_mode     STRING,
    start_time     STRING,
    end_time       STRING,
    distance_km    DOUBLE,
    duration_sec   INT,
    avg_speed_kmh  DOUBLE,
    kwh            DOUBLE,
    fuel_l         DOUBLE,
    kwh_per_100km  DOUBLE,
    l_per_100km    DOUBLE
)
COMMENT '单次行程汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

CREATE TABLE IF NOT EXISTS dws_daily_mileage (
    car_id       STRING,
    brand        STRING,
    model_id     BIGINT,
    energy_type  STRING,
    trip_cnt     INT,
    mileage_km   DOUBLE,
    kwh          DOUBLE,
    fuel_l       DOUBLE
)
COMMENT '车辆单日里程汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

CREATE TABLE IF NOT EXISTS dws_daily_charge (
    car_id          STRING,
    charge_cnt      INT,
    kwh             DOUBLE,
    amount          DOUBLE,
    avg_unit_price  DOUBLE
)
COMMENT '车辆单日充电汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

CREATE TABLE IF NOT EXISTS dws_daily_fault (
    brand          STRING,
    model_name     STRING,
    fault_code     STRING,
    description    STRING,
    fault_cnt      INT,
    max_level      INT,
    affected_cars  INT
)
COMMENT '单日告警汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

CREATE TABLE IF NOT EXISTS dws_daily_motor (
    car_id      STRING,
    brand       STRING,
    sample_cnt  INT,
    avg_rpm     DOUBLE,
    max_torque  DOUBLE,
    avg_temp    DOUBLE,
    max_temp    DOUBLE
)
COMMENT '单日电机汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');

CREATE TABLE IF NOT EXISTS dws_daily_battery (
    car_id          STRING,
    brand           STRING,
    model_name      STRING,
    battery_kwh     DOUBLE,
    sample_cnt      INT,
    avg_pack_temp   DOUBLE,
    max_cell_temp   DOUBLE,
    min_cell_temp   DOUBLE,
    avg_soc         DOUBLE,
    avg_soh         DOUBLE,
    overheat_cnt    INT
)
COMMENT '单日电池组汇总'
PARTITIONED BY (dt STRING)
STORED AS ORC
TBLPROPERTIES ('orc.compress' = 'SNAPPY');
