# 数仓建模设计

## 1. 维度模型

采用**星型模型**：以「行程」「充电」「告警」「采样」四类事实为中心，关联车型、车辆、区域、充电站/桩、电价五组维度。

```
                 dim_car_model_info
                        │
dim_car_info ──── dwd_drive_* ──── dim_region_info
                        │
                 dim_charge_station_info ── dim_charger_info
                        │
                 dim_energy_price_info
```

## 2. 事实表粒度

| 事实表 | 粒度 | 主键 | 更新方式 |
| --- | --- | --- | --- |
| dwd_drive_electric | 一次纯电行程 | log_id / trip_id | 按 dt 分区覆盖 |
| dwd_drive_hybrid | 一次混动行程 | log_id / trip_id | 按 dt 分区覆盖 |
| dwd_drive_fuel | 一次燃料模式行程 | log_id / trip_id | 按 dt 分区覆盖 |
| dwd_charge_log | 一次充电订单 | charge_id | 按 dt 分区覆盖 |
| dwd_fault_log | 一次故障告警 | fault_id | 按 dt 分区覆盖 |
| dwd_motor_log | 一次电机采样 | log_id | 按 dt 分区覆盖 |
| dwd_battery_log | 一次电池采样 | log_id | 按 dt 分区覆盖 |

## 3. 维度表字段

### dim_car_model_info（车型）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| model_id | bigint | 主键 |
| model_name | string | 车型名称 |
| brand | string | 品牌 |
| vehicle_type | string | 轿车 / SUV / MPV |
| energy_type | string | BEV 纯电 / PHEV 插混 / FCEV 燃料电池 |
| battery_kwh | double | 电池容量 |
| motor_kw | double | 电机功率 |
| range_km | double | 标称续航 |
| launch_date | string | 上市日期 |

### dim_car_info（车辆）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| car_id | string | 主键，业务侧车辆编号 |
| vin | string | 车架号，全局唯一 |
| model_id | bigint | 关联车型 |
| region_id | bigint | 归属区域 |
| plate_no | string | 车牌 |
| purchase_date | string | 购买日期 |
| owner_type | string | 个人 / 网约车 / 租赁 |

### dim_region_info（区域）

`region_id`（行政区划码）、`province`、`city`、`district`。

### dim_charge_station_info（充电站）

`station_id`、`station_name`、`region_id`、`charger_count`、`total_power_kw`、`operator`。

### dim_charger_info（充电桩）

`charger_id`、`station_id`、`charger_type`（快充/慢充）、`power_kw`。

### dim_energy_price_info（分时电价）

`price_id`、`region_id`、`period_type`（峰/平/谷）、`price_per_kwh`。

## 4. 日志数据字典（ODS 原始字段）

### 行驶日志 ods_drive_log

| 字段 | 说明 |
| --- | --- |
| log_id / trip_id | 日志 ID / 行程 ID |
| car_id / vin / model_id | 车辆标识与车型 |
| drive_mode | 纯电 / 混动 / 新能源燃料 |
| start_time / end_time | 行程起止时间 |
| distance_km / duration_sec | 里程 / 时长 |
| avg_speed / max_speed | 平均 / 最高速度 |
| start_soc / end_soc | 起止 SOC |
| energy_amount / energy_unit | 能耗值与单位（kWh / L） |
| start_region_id / end_region_id | 起止区域 |

### 充电日志 ods_charge_log

`charge_id`、`car_id`、`charger_id`、`station_id`、`start_time`、`end_time`、`soc_start`、`soc_end`、`kwh`、`amount`、`charge_type`、`period_type`、`region_id`。

### 故障日志 ods_fault_log

`fault_id`、`car_id`、`fault_time`、`fault_code`、`fault_level`（1 提示 / 2 一般 / 3 严重）、`component`、`description`、`region_id`。

### 电机日志 ods_motor_log

`log_id`、`car_id`、`motor_id`、`log_time`、`rpm`、`torque_nm`、`temperature`、`voltage`。

### 电池组日志 ods_battery_log

`log_id`、`car_id`、`battery_id`、`log_time`、`pack_temp`、`cell_temp_max`、`cell_temp_min`、`soc`、`soh`、`voltage`。

## 5. 命名规范

- 库：`nev_dw`（ODS/DIM/DWD/DWS/ADS 同库，用表名前缀分层）。
- 表：`分层_主题_描述`，例：`dws_daily_battery`。
- 分区：统一 `dt=yyyy-MM-dd`，分区字段放最后；ODS 保留原始 `hour` 时可扩展。
- 字段：小写下划线，金额类 `_amount`，比率类 `_rate`，百分数类 `_pct`。
