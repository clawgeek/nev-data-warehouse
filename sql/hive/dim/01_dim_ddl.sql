-- ============================================================
-- DIM 层：维度表
-- 数据来源：业务库 MySQL，使用 DataX 全量同步到 HDFS，再建外部表映射
-- 同步配置见 sync/datax/json/*.json（由 sync/datax/gen_datax_job.py 生成）
-- ============================================================
USE nev_dw;

CREATE EXTERNAL TABLE IF NOT EXISTS dim_car_model_info (
    model_id      BIGINT COMMENT '车型ID',
    model_name    STRING COMMENT '车型名称',
    brand         STRING COMMENT '品牌',
    vehicle_type  STRING COMMENT '车身类型：轿车/SUV/MPV',
    energy_type   STRING COMMENT '能源类型：BEV/PHEV/FCEV',
    battery_kwh   DOUBLE COMMENT '电池容量(kWh)',
    motor_kw      DOUBLE COMMENT '电机功率(kW)',
    range_km      DOUBLE COMMENT '标称续航(km)',
    launch_date   STRING COMMENT '上市日期'
)
COMMENT '车型维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_car_model_info';

CREATE EXTERNAL TABLE IF NOT EXISTS dim_car_info (
    car_id        STRING COMMENT '车辆ID',
    vin           STRING COMMENT '车架号',
    model_id      BIGINT COMMENT '车型ID',
    region_id     BIGINT COMMENT '归属区域ID',
    plate_no      STRING COMMENT '车牌号',
    purchase_date STRING COMMENT '购买日期',
    owner_type    STRING COMMENT '归属类型：个人/网约车/租赁'
)
COMMENT '车辆维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_car_info';

CREATE EXTERNAL TABLE IF NOT EXISTS dim_region_info (
    region_id BIGINT COMMENT '区域ID',
    province  STRING COMMENT '省份',
    city      STRING COMMENT '城市',
    district  STRING COMMENT '区县'
)
COMMENT '区域维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_region_info';

CREATE EXTERNAL TABLE IF NOT EXISTS dim_charge_station_info (
    station_id      STRING COMMENT '充电站ID',
    station_name    STRING COMMENT '充电站名称',
    region_id       BIGINT COMMENT '区域ID',
    charger_count   INT    COMMENT '充电桩数量',
    total_power_kw  DOUBLE COMMENT '总功率(kW)',
    operator        STRING COMMENT '运营商'
)
COMMENT '充电站维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_charge_station_info';

CREATE EXTERNAL TABLE IF NOT EXISTS dim_charger_info (
    charger_id    STRING COMMENT '充电桩ID',
    station_id    STRING COMMENT '所属充电站ID',
    charger_type  STRING COMMENT '桩类型：快充/慢充',
    power_kw      DOUBLE COMMENT '单桩功率(kW)'
)
COMMENT '充电桩维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_charger_info';

CREATE EXTERNAL TABLE IF NOT EXISTS dim_energy_price_info (
    price_id       STRING COMMENT '电价ID',
    region_id      BIGINT COMMENT '区域ID',
    period_type    STRING COMMENT '时段：峰/平/谷',
    price_per_kwh  DOUBLE COMMENT '电价(元/kWh)'
)
COMMENT '分时电价维度表'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/nev/dim/dim_energy_price_info';

-- 维表健康检查：主键唯一 + 空值检查（调度中作为前置校验节点）
-- SELECT model_id, count(*) c FROM dim_car_model_info GROUP BY model_id HAVING c > 1;
