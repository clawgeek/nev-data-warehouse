# 架构设计

## 1. 整体链路

```
车端/App 日志 ──► Flume(Taildir) ──► Kafka(5 topic) ──► Flume(KafkaSource) ──► HDFS
                                                                              │
业务库 MySQL ──► DataX ──► HDFS(维度) ──────────────────────────────────────┤
                                                                              ▼
                                                              Hive ODS → DWD → DWS → ADS
                                                                              │
                                                                     DataX 导出 MySQL
                                                                              ▼
                                                                    FineBI / 看板
```

## 2. 各层职责

| 层 | 职责 | 存储 | 分区 | 典型表 |
| --- | --- | --- | --- | --- |
| ODS | 原样落地日志，只做格式统一，不做业务清洗 | TEXT + JsonSerDe | dt | ods_drive_log 等 5 张 |
| DIM | 维度一致性，主键唯一，供事实表退化 | TEXT（DataX 写入） | 无 | dim_car_model_info 等 6 张 |
| DWD | 清洗、去重、维度关联、派生指标，一行一个业务事件 | ORC + Snappy | dt | dwd_drive_electric / hybrid / fuel、dwd_charge_log 等 7 张 |
| DWS | 按主题轻度聚合，粒度到单次行程 / 单日 / 单次充电 | ORC + Snappy | dt | dws_trip_summary 等 6 张 |
| ADS | 面向报表的指标结果，指标口径唯一 | ORC + Snappy | dt | ads_month_mileage 等 9 张 |

## 3. 关键设计决策

**为什么 ODS 用 JSON 而不是直接解析成列？**
车端日志字段随车型迭代会变（新增电机编号、热管理字段等），ODS 保持半结构化可以避免上游改字段就重建表；解析逻辑集中在 DWD，改口径不动原始数据。

**为什么维度走 DataX 而不是打进日志？**
车型、区域、充电站属于低频变更的主数据，放在 MySQL 由业务维护；DataX 全量同步 + Hive 外部表映射，保证事实表 join 时能拿到最新维度，避免日志里冗余大量重复字符串。

**为什么 DWD 要按行驶模式拆三张表？**
纯电、混动、新能源燃料三种模式的能耗单位不同（kWh / L），混在一张表里会让「百公里能耗」出现单位歧义。拆表后各自口径干净，再通过 `dwd_drive_log` 视图统一给 DWS 使用。

**为什么 ADS 单独存一份而不是让 BI 直接查 DWS？**
ADS 是「指标唯一口径」的落地层：同一指标只在一处计算，DataX 导出到 MySQL 后 BI 只做展示，避免每个报表各写一套 SQL 导致口径漂移。

## 4. 调度与容错

- DolphinScheduler 串行编排：`dim_sync → ods_load → dwd_etl → dws_etl → ads_etl → ads_export → quality_check`。
- 每个 Hive 任务负责一天分区，失败可单独重跑，`INSERT OVERWRITE` 保证幂等。
- `quality_check.sh` 校验行数阈值与负里程，失败即告警并阻断下游。
- Flume Taildir 断点续传 + Kafka 副本 2，采集侧不丢数据；Kafka 保留 7 天，可回放补数。

## 5. 资源规划（参考）

| 组件 | 节点 | 规格 |
| --- | --- | --- |
| Hadoop（NN×2 + DN×3） | hadoop102/103/104 | 8C 16G，数据盘 500G |
| Kafka + ZooKeeper | hadoop102/103/104 | 4C 8G |
| Hive Metastore + MySQL | hadoop102 | 4C 8G |
| Flume（采集 + 消费） | hadoop102 / 日志机 | 2C 4G |
| DolphinScheduler | hadoop102 | 4C 8G |

日增量约 300 万条日志、原始 2~3 GB，ODS 保留 90 天，DWD 保留 180 天。
