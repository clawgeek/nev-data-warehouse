-- ============================================================
-- ADS 层建表：面向报表的指标结果，按 dt 分区存放当日快照
-- 生产上由 DataX 导出到 MySQL 的 ads_* 表，再由 FineBI / 看板消费
-- ============================================================
USE nev_dw;

CREATE TABLE IF NOT EXISTS ads_month_mileage (
    month        STRING COMMENT '月份 yyyy-MM',
    brand        STRING,
    energy_type  STRING,
    car_cnt      INT,
    trip_cnt     INT,
    total_km     DOUBLE,
    avg_trip_km  DOUBLE,
    total_kwh    DOUBLE
)
COMMENT '月度里程统计'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_last7d_mileage (
    brand       STRING,
    car_cnt     INT,
    trip_cnt    INT,
    total_km    DOUBLE,
    avg_trip_km DOUBLE
)
COMMENT '最近7天里程汇总'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_month_trip_by_type (
    month         STRING,
    vehicle_type  STRING,
    energy_type   STRING,
    trip_cnt      INT,
    avg_trip_km   DOUBLE,
    total_km      DOUBLE,
    avg_speed     DOUBLE
)
COMMENT '不同类型车辆月度行程统计'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_month_fault (
    month          STRING,
    fault_code     STRING,
    description    STRING,
    component      STRING,
    fault_cnt      INT,
    affected_cars  INT,
    faults_per_car DOUBLE
)
COMMENT '告警主题月度汇总'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_month_battery_temp (
    month             STRING,
    brand             STRING,
    avg_pack_temp     DOUBLE,
    max_cell_temp     DOUBLE,
    avg_soc           DOUBLE,
    overheat_samples  INT,
    car_cnt           INT
)
COMMENT '温控主题月度汇总'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_energy_charge (
    month              STRING,
    charge_type        STRING,
    charge_cnt         INT,
    total_kwh          DOUBLE,
    total_amount       DOUBLE,
    avg_unit_price     DOUBLE,
    avg_kwh_per_charge DOUBLE
)
COMMENT '能耗主题-充电指标'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_trip_energy (
    brand             STRING,
    model_name        STRING,
    energy_type       STRING,
    trip_cnt          INT,
    avg_trip_km       DOUBLE,
    avg_kwh_per_100km DOUBLE,
    total_kwh         DOUBLE,
    total_km          DOUBLE
)
COMMENT '能耗主题-旅次消耗'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_last100km_energy (
    car_id             STRING,
    brand              STRING,
    model_name         STRING,
    window_km          DOUBLE,
    window_kwh         DOUBLE,
    kwh_per_100km      DOUBLE
)
COMMENT '能耗主题-最近100km能耗'
PARTITIONED BY (dt STRING) STORED AS ORC;

CREATE TABLE IF NOT EXISTS ads_avg_energy_by_type (
    energy_type         STRING,
    vehicle_type        STRING,
    avg_kwh_per_100km   DOUBLE,
    avg_l_per_100km     DOUBLE,
    trip_cnt            INT
)
COMMENT '汽车类型平均能耗'
PARTITIONED BY (dt STRING) STORED AS ORC;
