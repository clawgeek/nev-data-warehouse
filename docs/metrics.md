# 指标体系与口径

ADS 层共 9 张指标表，覆盖里程、能耗、告警、温控、充电五个主题。所有指标均从 DWS/DWD 计算，BI 层不再二次加工。

## 1. 里程主题

### ads_month_mileage 月度里程

| 指标 | 口径 |
| --- | --- |
| car_cnt | 当月有行程的去重车辆数 |
| trip_cnt | 当月去重行程数（trip_id 唯一） |
| total_km | 当月行程 `distance_km` 求和 |
| avg_trip_km | 单次行程平均里程 = total_km / trip_cnt |
| total_kwh | 当月电耗合计，仅 `energy_unit='kWh'` 的行程参与 |

维度：月份 × 品牌 × 能源类型。

### ads_last7d_mileage 最近 7 天里程

统计窗口为 `dt-6 ~ dt` 共 7 天（含当天），按品牌聚合。用于「近一周运营简报」，口径与月度表一致，只是窗口不同。

### ads_month_trip_by_type 车身类型月度行程

维度为 **车身类型 × 能源类型**，关注 SUV 与轿车的行程结构差异，附加 `avg_speed`（行程平均速度的算术平均）。

## 2. 能耗主题

### ads_trip_energy 旅次消耗

- `avg_kwh_per_100km` = Σkwh / Σdistance × 100，**按行程先算后平均**，不是「总电量 / 总里程」的加权平均，避免长行程掩盖短行程高能耗。
- 只统计 `kwh > 0` 的行程（燃料模式行程不参与电耗）。
- 维度：品牌 × 车型 × 能源类型。

### ads_last100km_energy 最近 100km 能耗

按车取最近若干次行程，累计里程首次不超过 120km 的窗口，计算窗口内 kWh/100km。用窗口函数按 `start_time` 倒序累加实现；120km 上限用于容纳「最后一段行程跨过 100km」的情况。

### ads_avg_energy_by_type 类型平均能耗

维度为能源类型 × 车身类型，同时给出 `avg_kwh_per_100km` 与 `avg_l_per_100km`，用于横向对比 BEV / PHEV 的能耗水平。

## 3. 告警主题

### ads_month_fault 月度告警

| 指标 | 口径 |
| --- | --- |
| fault_cnt | 当月该故障码出现次数 |
| affected_cars | 涉及的去重车辆数 |
| faults_per_car | fault_cnt / affected_cars，衡量单车重复告警强度 |

`fault_level` 取最大值保留严重程度，便于排序时优先展示 3 级告警。

## 4. 温控主题

### ads_month_battery_temp 电池温度月度汇总

由 `dws_daily_battery` 二次聚合：

- `avg_pack_temp`：电池包日均温的平均值；
- `max_cell_temp`：当月单体最高温度；
- `overheat_samples`：单体温度 ≥ 45℃ 的采样点数（温控告警阈值）；
- `avg_soc`：日均 SOC 的平均，用于观察「低电量 + 高温」组合风险。

## 5. 充电主题

### ads_energy_charge 充电指标

| 指标 | 口径 |
| --- | --- |
| charge_cnt | 充电订单数 |
| total_kwh | 充电量合计 |
| total_amount | 充电金额合计（元） |
| avg_unit_price | 实付单价 = total_amount / total_kwh，与分时电价对比可发现「峰时充电占比过高」 |
| avg_kwh_per_charge | 单次平均充电量 |

维度：月份 × 充电类型（快充 / 慢充）。

## 6. 数据质量红线

下列情况视为脏数据，DWD 层直接过滤，不进入指标：

1. `distance_km <= 0` 或 `duration_sec <= 0`；
2. `energy_amount <= 0`；
3. `rpm` 超出 0~20000、电机温度超出 -40~150℃；
4. 电池包温度超出 -40~120℃、SOC 超出 0~100；
5. 故障码为空。

清洗后的过滤率建议控制在 0.5% 以内，超出说明上游埋点或传输链路有问题。
