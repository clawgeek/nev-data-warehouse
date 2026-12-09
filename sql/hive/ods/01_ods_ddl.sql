-- ============================================================
-- ODS 层：原始日志落地，JsonSerDe 直接解析 Flume 写入的 JSON 行
-- 分区：dt（按天）；Flume 落盘目录 /warehouse/nev/ods/<table>/dt=YYYY-MM-DD
-- ============================================================
USE nev_dw;

-- 1. 行驶日志（含纯电/混动/新能源燃料三种行驶模式）
CREATE EXTERNAL TABLE IF NOT EXISTS ods_drive_log (
    log_id          STRING COMMENT '日志唯一ID',
    car_id          STRING COMMENT '车辆ID',
    vin             STRING COMMENT '车架号',
    model_id        BIGINT COMMENT '车型ID',
    trip_id         STRING COMMENT '单次行程ID',
    drive_mode      STRING COMMENT '行驶模式：纯电/混动/新能源燃料',
    start_time      STRING COMMENT '行程开始时间',
    end_time        STRING COMMENT '行程结束时间',
    distance_km     DOUBLE COMMENT '行驶里程(km)',
    duration_sec    INT    COMMENT '行驶时长(s)',
    avg_speed       DOUBLE COMMENT '平均速度(km/h)',
    max_speed       DOUBLE COMMENT '最高速度(km/h)',
    start_soc       DOUBLE COMMENT '出发电量(%)',
    end_soc         DOUBLE COMMENT '结束电量(%)',
    energy_amount   DOUBLE COMMENT '能耗量（电为kWh，燃料为L）',
    energy_unit     STRING COMMENT '能耗单位：kWh/L',
    start_region_id BIGINT COMMENT '出发区域ID',
    end_region_id   BIGINT COMMENT '到达区域ID'
)
COMMENT '行驶日志原始表'
PARTITIONED BY (dt STRING COMMENT '日期分区')
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/warehouse/nev/ods/ods_drive_log';

-- 2. 充电日志
CREATE EXTERNAL TABLE IF NOT EXISTS ods_charge_log (
    charge_id    STRING COMMENT '充电订单ID',
    car_id       STRING COMMENT '车辆ID',
    vin          STRING COMMENT '车架号',
    charger_id   STRING COMMENT '充电桩ID',
    station_id   STRING COMMENT '充电站ID',
    start_time   STRING COMMENT '开始充电时间',
    end_time     STRING COMMENT '结束充电时间',
    soc_start    DOUBLE COMMENT '起始电量(%)',
    soc_end      DOUBLE COMMENT '结束电量(%)',
    kwh          DOUBLE COMMENT '充电量(kWh)',
    amount       DOUBLE COMMENT '充电金额(元)',
    charge_type  STRING COMMENT '充电类型：快充/慢充',
    period_type  STRING COMMENT '电价时段：峰/平/谷',
    region_id    BIGINT COMMENT '区域ID'
)
COMMENT '充电日志原始表'
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/warehouse/nev/ods/ods_charge_log';

-- 3. 故障告警日志
CREATE EXTERNAL TABLE IF NOT EXISTS ods_fault_log (
    fault_id     STRING COMMENT '故障ID',
    car_id       STRING COMMENT '车辆ID',
    vin          STRING COMMENT '车架号',
    model_id     BIGINT COMMENT '车型ID',
    fault_time   STRING COMMENT '故障发生时间',
    fault_code   STRING COMMENT '故障码',
    fault_level  INT    COMMENT '故障等级 1-提示 2-一般 3-严重',
    component    STRING COMMENT '故障部件',
    description  STRING COMMENT '故障描述',
    region_id    BIGINT COMMENT '区域ID'
)
COMMENT '故障日志原始表'
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/warehouse/nev/ods/ods_fault_log';

-- 4. 电机日志
CREATE EXTERNAL TABLE IF NOT EXISTS ods_motor_log (
    log_id      STRING COMMENT '日志ID',
    car_id      STRING COMMENT '车辆ID',
    motor_id    STRING COMMENT '电机ID',
    model_id    BIGINT COMMENT '车型ID',
    log_time    STRING COMMENT '采集时间',
    rpm         INT    COMMENT '转速',
    torque_nm   DOUBLE COMMENT '扭矩(N·m)',
    temperature DOUBLE COMMENT '电机温度(℃)',
    voltage     DOUBLE COMMENT '母线电压(V)'
)
COMMENT '电机日志原始表'
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/warehouse/nev/ods/ods_motor_log';

-- 5. 电池组日志（温控主题的数据来源）
CREATE EXTERNAL TABLE IF NOT EXISTS ods_battery_log (
    log_id        STRING COMMENT '日志ID',
    car_id        STRING COMMENT '车辆ID',
    battery_id    STRING COMMENT '电池包ID',
    model_id      BIGINT COMMENT '车型ID',
    log_time      STRING COMMENT '采集时间',
    pack_temp     DOUBLE COMMENT '电池包温度(℃)',
    cell_temp_max DOUBLE COMMENT '单体最高温度(℃)',
    cell_temp_min DOUBLE COMMENT '单体最低温度(℃)',
    soc           DOUBLE COMMENT '剩余电量(%)',
    soh           DOUBLE COMMENT '健康度(%)',
    voltage       DOUBLE COMMENT '电池电压(V)'
)
COMMENT '电池组日志原始表'
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/warehouse/nev/ods/ods_battery_log';
