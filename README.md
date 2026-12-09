<div align="center">
  <img src="assets/banner.png" alt="新能源汽车数仓" width="100%" />
</div>

<div align="center">

![layer](https://img.shields.io/badge/数仓分层-ODS·DIM·DWD·DWS·ADS-1677ff?style=flat-square)
![stack](https://img.shields.io/badge/技术栈-Hadoop·Hive·Kafka·Flume·DataX·DolphinScheduler-3b82f6?style=flat-square)
![demo](https://img.shields.io/badge/本地Demo-DuckDB·Streamlit-22c55e?style=flat-square)
![license](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)

</div>

# 新能源汽车数仓（NEV Offline Data Warehouse）

面向新能源车企的**离线数据仓库**完整实现：车联网日志经 Flume → Kafka → HDFS 落 ODS，业务库维表经 DataX 同步进 DIM，再逐层建设 DWD / DWS / ADS，最终产出里程、能耗、告警、温控、充电五大主题共 9 张指标表，供 BI 看板消费。

业务模型与分层思路复刻自「新能源汽车数仓」课程案例，代码、建表、ETL、调度与本地可运行 Demo 为本仓库重新实现；所有数据均由脚本模拟生成，不含任何真实车辆或用户数据。

## 项目亮点

- **五层建模可落地**：26 张表（ODS 5 / DIM 6 / DWD 7 / DWS 6 / ADS 9），建表语句、ETL、分区、压缩格式齐全。
- **采集链路完整**：Taildir 断点续传、Kafka 五主题、时间戳拦截器修正零点漂移、自定义 ETL 拦截器丢弃非法 JSON。
- **指标口径成文**：9 张 ADS 表每个指标的口径与红线写在 `docs/metrics.md`，避免「同名不同义」。
- **零集群也能跑**：`demo/` 用 DuckDB 复刻同样的五层链路和指标，两条命令产出 CSV，Streamlit 直接出看板。
- **调度与质量校验**：DolphinScheduler 工作流 JSON + 行数阈值/负值校验脚本，失败即阻断下游。

## 架构

```mermaid
flowchart LR
    A[车端 / App 日志] -->|Taildir| B[Flume]
    B -->|5 topics| C[Kafka]
    C -->|KafkaSource| D[Flume]
    D --> E[(HDFS<br/>ODS)]
    M[(MySQL 业务库)] -->|DataX 全量| N[(HDFS<br/>DIM)]
    E --> F[Hive DWD<br/>清洗 · 维度退化]
    N --> F
    F --> G[DWS<br/>单次行程 / 单日 / 单次充电]
    G --> H[ADS<br/>9 张指标表]
    H -->|DataX 导出| R[(MySQL 报表库)]
    R --> S[FineBI / Streamlit 看板]
```

| 层 | 表数 | 存储 | 说明 |
| --- | --- | --- | --- |
| ODS | 5 | TEXT + JsonSerDe | 原始日志，按天分区 |
| DIM | 6 | TEXT（DataX 写入） | 车型 / 车辆 / 区域 / 充电站 / 充电桩 / 电价 |
| DWD | 7 | ORC + Snappy | 三种行驶模式拆表，充电/故障/电机/电池明细 |
| DWS | 6 | ORC + Snappy | 单次行程、单日里程/充电/告警/电机/电池 |
| ADS | 9 | ORC + Snappy | 里程 3 张、能耗 3 张、告警 1 张、温控 1 张、充电 1 张 |

## 快速开始（本地 Demo，无需集群）

```bash
# 1) 生成模拟数据：6 张维表 + 30 天五类日志
bash datagen/run_all.sh

# 2) 用 DuckDB 跑完 ODS → DIM → DWD → DWS → ADS 全链路
python -m venv .venv && source .venv/bin/activate
pip install -r demo/requirements.txt
python demo/build_demo.py

# 3) 打开指标看板
streamlit run demo/dashboard.py
```

第 2 步结束后，`demo/output/ads/` 下会生成 9 张指标 CSV，`summary.json` 是本次跑批的汇总指标：

```json
{
  "car_cnt": 80,
  "days": 30,
  "total_km": 114835.5,
  "total_kwh": 15479.4,
  "avg_kwh_per_100km": 13.52,
  "charge_amount": 11488.49,
  "fault_cnt": 48
}
```

## 生产部署

**集群规模（3 节点，参考）**：Hadoop 3.3.4、Hive 3.1.3（Spark 3.2.1 引擎）、Kafka 3.0.0、Flume 1.9.0、DataX 3.0、DolphinScheduler 3.1.3、MySQL 8.0、FineBI 6.0。

1. **建库建表**：`hive -f sql/hive/00_env.sql`，依次执行 `ods/`、`dim/`、`dwd/`、`dws/`、`ads/` 下的 DDL。
2. **维度同步**：`python sync/datax/gen_datax_job.py --mode dim` 生成 6 个任务，`bash sync/datax/json/run_dim.sh` 执行。
3. **采集链路**：`bash collect/kafka_topics.sh` 建 5 个主题；编译 `collect/interceptor/ETLInterceptor.java` 放入 Flume `lib/`；先起 `file_to_kafka.conf`，再起 `kafka_to_hdfs.conf`。
4. **日志上报**：车端按 `dt=yyyy-MM-dd` 目录写 JSON 行文件，Flume Taildir 自动采集（格式见 `docs/model-design.md`）。
5. **每日跑批**：`bash sql/hive/03_run_all.sh 2026-11-10`，或导入 `scheduler/nev_dw_workflow.json` 交给 DolphinScheduler 定时执行。
6. **指标导出**：`python sync/datax/gen_datax_job.py --mode ads` 生成 9 个导出任务，DataX 写入 MySQL 报表库，BI 连接出图。

> DolphinScheduler 的 `dt` 参数取 `$[yyyy-MM-dd-1]`，即默认跑昨天分区；补数时手动传入日期重跑即可，`INSERT OVERWRITE` 保证幂等。

## 目录结构

```
nev-data-warehouse/
├── assets/banner.png              # README 横幅
├── datagen/                       # 模拟数据生成（维表 + 五类日志）
│   ├── generate_dim.py
│   ├── generate_log.py
│   └── run_all.sh
├── collect/                       # 采集侧
│   ├── kafka_topics.sh
│   ├── flume/file_to_kafka.conf
│   ├── flume/kafka_to_hdfs.conf
│   └── interceptor/ETLInterceptor.java
├── sync/datax/                    # 维度同步 & 指标导出
│   ├── gen_datax_job.py
│   └── json/
├── sql/hive/                      # 五层建表与 ETL
│   ├── 00_env.sql
│   ├── 03_run_all.sh
│   ├── ods/ dim/ dwd/ dws/ ads/
├── scheduler/                     # 调度与数据质量
│   ├── nev_dw_workflow.json
│   ├── run_daily.sh
│   └── quality_check.sh
├── demo/                          # DuckDB 本地复刻 + Streamlit 看板
│   ├── build_demo.py
│   ├── dashboard.py
│   └── requirements.txt
└── docs/                          # 架构、建模、指标口径
```

## 指标体系

| 主题 | 表 | 核心指标 |
| --- | --- | --- |
| 里程 | ads_month_mileage / ads_last7d_mileage / ads_month_trip_by_type | 总里程、单次均里程、行程数、活跃车辆 |
| 能耗 | ads_trip_energy / ads_last100km_energy / ads_avg_energy_by_type | 百公里电耗、最近 100km 能耗、分类型平均能耗 |
| 告警 | ads_month_fault | 故障次数、影响车辆、单车告警强度 |
| 温控 | ads_month_battery_temp | 电池包均温、单体最高温、过温采样数 |
| 充电 | ads_energy_charge | 充电量、充电费用、实付单价、单次均充电量 |

指标定义与脏数据红线见 [`docs/metrics.md`](docs/metrics.md)。

## 与课程原版的差异

| 项 | 原版 | 本仓库 |
| --- | --- | --- |
| 数据源 | 教学用固定样例数据 | 脚本可配置生成（车辆数、天数、故障率） |
| BI 展示 | FineBI | 本地 Demo 用 Streamlit 复刻同类图表，生产仍接 FineBI |
| 计算引擎 | Hive on Spark | 一致，另提供 DuckDB 单机版用于验证口径 |
| 调度 | DolphinScheduler 手工配置 | 提供可导入的 workflow JSON + crontab 兜底脚本 |

## 作者

**桑杰逊 (ClawGeek)** — 复刻实现、数据模拟与文档整理。

## License

[MIT](LICENSE)
