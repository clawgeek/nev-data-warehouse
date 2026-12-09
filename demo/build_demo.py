# -*- coding: utf-8 -*-
"""本地 Demo 版数仓构建脚本（DuckDB 实现，零集群依赖）。

作用：在没有 Hadoop/Spark 集群的机器上，用 DuckDB 复刻 Hive 版的五层建模链路
（ODS -> DIM -> DWD -> DWS -> ADS），产出的表结构与 sql/hive 下保持一致，
便于验证指标口径、做需求演示，也方便对照 Hive SQL 学习建模思路。

用法：
    python datagen/generate_dim.py
    python datagen/generate_log.py
    python demo/build_demo.py
"""
import json
import os

import duckdb

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIM_DIR = os.path.join(BASE, "datagen", "output", "dim")
LOG_DIR = os.path.join(BASE, "datagen", "output", "log")
OUT_DIR = os.path.join(BASE, "demo", "output")
DB_PATH = os.path.join(OUT_DIR, "nev_dw.duckdb")


def log(msg):
    print(f"[build] {msg}")


def load_ods(con):
    """ODS 层：日志落表，保留原始 JSON 字段（与 Hive ods 表一一对应）。"""
    con.execute(f"""
        CREATE OR REPLACE TABLE ods_drive_log AS
        SELECT * EXCLUDE (filename), regexp_extract(filename, 'dt=([0-9-]+)', 1) AS dt
        FROM read_json_auto('{LOG_DIR}/dt=*/drive.log',
                            format='newline_delimited', union_by_name=true, filename=true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE ods_charge_log AS
        SELECT * EXCLUDE (filename), regexp_extract(filename, 'dt=([0-9-]+)', 1) AS dt
        FROM read_json_auto('{LOG_DIR}/dt=*/charge.log',
                            format='newline_delimited', union_by_name=true, filename=true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE ods_fault_log AS
        SELECT * EXCLUDE (filename), regexp_extract(filename, 'dt=([0-9-]+)', 1) AS dt
        FROM read_json_auto('{LOG_DIR}/dt=*/fault.log',
                            format='newline_delimited', union_by_name=true, filename=true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE ods_motor_log AS
        SELECT * EXCLUDE (filename), regexp_extract(filename, 'dt=([0-9-]+)', 1) AS dt
        FROM read_json_auto('{LOG_DIR}/dt=*/motor.log',
                            format='newline_delimited', union_by_name=true, filename=true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE ods_battery_log AS
        SELECT * EXCLUDE (filename), regexp_extract(filename, 'dt=([0-9-]+)', 1) AS dt
        FROM read_json_auto('{LOG_DIR}/dt=*/battery.log',
                            format='newline_delimited', union_by_name=true, filename=true)
    """)
    for t in ("drive", "charge", "fault", "motor", "battery"):
        n = con.execute(f"SELECT count(*) FROM ods_{t}_log").fetchone()[0]
        log(f"ods_{t}_log  {n} 行")


def load_dim(con):
    """DIM 层：维度表（生产中由 DataX 从 MySQL 同步，这里直接读 CSV）。"""
    for t in ("car_model_info", "car_info", "region_info",
              "charge_station_info", "charger_info", "energy_price_info"):
        con.execute(f"""
            CREATE OR REPLACE TABLE dim_{t} AS
            SELECT * FROM read_csv_auto('{DIM_DIR}/{t}.csv', header=true)
        """)
    log("DIM 层 6 张维度表装载完成")


def build_dwd(con):
    """DWD 层：明细事实表，清洗 + 维度退化 + 派生指标。"""
    # 行驶明细：按行驶模式拆成三张，与课程 dwd 层划分一致
    con.execute("""
        CREATE OR REPLACE TABLE dwd_drive_log AS
        SELECT
            d.dt, d.log_id, d.car_id, d.vin, d.model_id,
            m.model_name, m.brand, m.energy_type, m.vehicle_type,
            d.trip_id, d.drive_mode,
            CAST(d.start_time AS TIMESTAMP) AS start_time,
            CAST(d.end_time   AS TIMESTAMP) AS end_time,
            d.distance_km,
            d.duration_sec,
            ROUND(d.distance_km / (d.duration_sec / 3600.0), 2) AS avg_speed_kmh,
            d.max_speed,
            d.start_soc, d.end_soc,
            d.energy_amount, d.energy_unit,
            d.start_region_id, d.end_region_id,
            sr.province AS start_province, sr.city AS start_city, sr.district AS start_district,
            er.province AS end_province,
            CASE WHEN d.energy_unit = 'kWh'
                 THEN ROUND(d.energy_amount / NULLIF(d.distance_km, 0) * 100, 2) END AS kwh_per_100km,
            CASE WHEN d.energy_unit = 'L'
                 THEN ROUND(d.energy_amount / NULLIF(d.distance_km, 0) * 100, 2) END AS l_per_100km
        FROM ods_drive_log d
        LEFT JOIN dim_car_model_info m ON d.model_id = m.model_id
        LEFT JOIN dim_region_info sr ON d.start_region_id = sr.region_id
        LEFT JOIN dim_region_info er ON d.end_region_id = er.region_id
    """)

    # 充电明细
    con.execute("""
        CREATE OR REPLACE TABLE dwd_charge_log AS
        SELECT
            c.dt, c.charge_id, c.car_id, c.vin, c.station_id, s.station_name, s.operator,
            c.charger_id, ch.charger_type, ch.power_kw, c.charge_type,
            CAST(c.start_time AS TIMESTAMP) AS start_time,
            CAST(c.end_time   AS TIMESTAMP) AS end_time,
            c.soc_start, c.soc_end, c.kwh, c.amount, c.period_type, c.region_id,
            ROUND((c.soc_end - c.soc_start) / NULLIF(c.kwh, 0) * 100, 2) AS kwh_per_100soc,
            ROUND(c.amount / NULLIF(c.kwh, 0), 3) AS unit_price
        FROM ods_charge_log c
        LEFT JOIN dim_charge_station_info s ON c.station_id = s.station_id
        LEFT JOIN dim_charger_info ch ON c.charger_id = ch.charger_id
    """)

    # 故障明细
    con.execute("""
        CREATE OR REPLACE TABLE dwd_fault_log AS
        SELECT
            f.dt, f.fault_id, f.car_id, f.vin, f.model_id,
            m.model_name, m.brand, m.energy_type,
            CAST(f.fault_time AS TIMESTAMP) AS fault_time,
            f.fault_code, f.fault_level, f.component, f.description, f.region_id,
            r.province, r.city
        FROM ods_fault_log f
        LEFT JOIN dim_car_model_info m ON f.model_id = m.model_id
        LEFT JOIN dim_region_info r ON f.region_id = r.region_id
    """)

    # 电机明细
    con.execute("""
        CREATE OR REPLACE TABLE dwd_motor_log AS
        SELECT
            o.dt, o.log_id, o.car_id, o.motor_id, o.model_id,
            m.brand, m.model_name,
            CAST(o.log_time AS TIMESTAMP) AS log_time,
            o.rpm, o.torque_nm, o.temperature, o.voltage
        FROM ods_motor_log o
        LEFT JOIN dim_car_model_info m ON o.model_id = m.model_id
    """)

    # 电池组明细
    con.execute("""
        CREATE OR REPLACE TABLE dwd_battery_log AS
        SELECT
            b.dt, b.log_id, b.car_id, b.battery_id, b.model_id,
            m.brand, m.model_name, m.battery_kwh,
            CAST(b.log_time AS TIMESTAMP) AS log_time,
            b.pack_temp, b.cell_temp_max, b.cell_temp_min, b.soc, b.soh, b.voltage,
            ROUND(b.cell_temp_max - b.cell_temp_min, 1) AS cell_temp_diff
        FROM ods_battery_log b
        LEFT JOIN dim_car_model_info m ON b.model_id = m.model_id
    """)
    log("DWD 层 5 张明细表装载完成")


def build_dws(con):
    """DWS 层：按主题做轻度聚合，粒度到「单次行程 / 单日 / 单次充电」。"""
    # 单次行程汇总（纯电模式口径：只统计 energy_unit=kWh 的行程）
    con.execute("""
        CREATE OR REPLACE TABLE dws_trip_summary AS
        SELECT
            car_id, trip_id, ANY_VALUE(dt) AS dt, ANY_VALUE(model_id) AS model_id,
            ANY_VALUE(brand) AS brand, ANY_VALUE(model_name) AS model_name,
            ANY_VALUE(energy_type) AS energy_type,
            MIN(start_time) AS start_time, MAX(end_time) AS end_time,
            SUM(distance_km) AS distance_km,
            SUM(duration_sec) AS duration_sec,
            SUM(CASE WHEN energy_unit = 'kWh' THEN energy_amount ELSE 0 END) AS kwh,
            SUM(CASE WHEN energy_unit = 'L' THEN energy_amount ELSE 0 END) AS fuel_l,
            ROUND(SUM(distance_km) / NULLIF(SUM(duration_sec) / 3600.0, 0), 2) AS avg_speed_kmh,
            ROUND(SUM(CASE WHEN energy_unit = 'kWh' THEN energy_amount ELSE 0 END)
                  / NULLIF(SUM(distance_km), 0) * 100, 2) AS kwh_per_100km
        FROM dwd_drive_log
        GROUP BY car_id, trip_id
    """)

    # 单日里程聚合（按车）
    con.execute("""
        CREATE OR REPLACE TABLE dws_daily_mileage AS
        SELECT
            dt, car_id, ANY_VALUE(brand) AS brand, ANY_VALUE(model_id) AS model_id,
            ANY_VALUE(energy_type) AS energy_type,
            COUNT(DISTINCT trip_id) AS trip_cnt,
            ROUND(SUM(distance_km), 2) AS mileage_km,
            ROUND(SUM(CASE WHEN energy_unit = 'kWh' THEN energy_amount ELSE 0 END), 2) AS kwh,
            ROUND(SUM(CASE WHEN energy_unit = 'L' THEN energy_amount ELSE 0 END), 2) AS fuel_l
        FROM dwd_drive_log
        GROUP BY dt, car_id
    """)

    # 单日充电聚合
    con.execute("""
        CREATE OR REPLACE TABLE dws_daily_charge AS
        SELECT
            dt, car_id, COUNT(*) AS charge_cnt,
            ROUND(SUM(kwh), 2) AS kwh, ROUND(SUM(amount), 2) AS amount,
            ROUND(AVG(unit_price), 3) AS avg_unit_price
        FROM dwd_charge_log
        GROUP BY dt, car_id
    """)

    # 单日告警汇总
    con.execute("""
        CREATE OR REPLACE TABLE dws_daily_fault AS
        SELECT
            dt, brand, model_name, fault_code, description,
            COUNT(*) AS fault_cnt,
            MAX(fault_level) AS max_level,
            COUNT(DISTINCT car_id) AS affected_cars
        FROM dwd_fault_log
        GROUP BY dt, brand, model_name, fault_code, description
    """)

    # 单日电机汇总
    con.execute("""
        CREATE OR REPLACE TABLE dws_daily_motor AS
        SELECT
            dt, car_id, brand, COUNT(*) AS sample_cnt,
            ROUND(AVG(rpm), 1) AS avg_rpm,
            ROUND(MAX(torque_nm), 1) AS max_torque,
            ROUND(AVG(temperature), 1) AS avg_temp,
            ROUND(MAX(temperature), 1) AS max_temp
        FROM dwd_motor_log
        GROUP BY dt, car_id, brand
    """)

    # 单日电池组汇总（温控主题的基础）
    con.execute("""
        CREATE OR REPLACE TABLE dws_daily_battery AS
        SELECT
            dt, car_id, brand, model_name, battery_kwh,
            COUNT(*) AS sample_cnt,
            ROUND(AVG(pack_temp), 2) AS avg_pack_temp,
            ROUND(MAX(cell_temp_max), 2) AS max_cell_temp,
            ROUND(MIN(cell_temp_min), 2) AS min_cell_temp,
            ROUND(AVG(soc), 2) AS avg_soc,
            ROUND(AVG(soh), 2) AS avg_soh,
            SUM(CASE WHEN cell_temp_max >= 45 THEN 1 ELSE 0 END) AS overheat_cnt
        FROM dwd_battery_log
        GROUP BY dt, car_id, brand, model_name, battery_kwh
    """)
    log("DWS 层 6 张汇总表装载完成")


def build_ads(con):
    """ADS 层：面向报表的指标表，口径与 docs/metrics.md 一致。"""
    # 1. 月度里程统计（品牌 × 能源类型）
    con.execute("""
        CREATE OR REPLACE TABLE ads_month_mileage AS
        SELECT
            strftime(CAST(dt AS DATE), '%Y-%m') AS month,
            brand, energy_type,
            COUNT(DISTINCT car_id) AS car_cnt,
            COUNT(DISTINCT trip_id) AS trip_cnt,
            ROUND(SUM(distance_km), 1) AS total_km,
            ROUND(AVG(distance_km), 2) AS avg_trip_km,
            ROUND(SUM(energy_amount) FILTER (WHERE energy_unit = 'kWh'), 2) AS total_kwh
        FROM dwd_drive_log
        GROUP BY 1, 2, 3
        ORDER BY 1, 2
    """)

    # 2. 最近 7 天里程汇总（按品牌）
    con.execute("""
        CREATE OR REPLACE TABLE ads_last7d_mileage AS
        SELECT
            brand,
            COUNT(DISTINCT car_id) AS car_cnt,
            COUNT(DISTINCT trip_id) AS trip_cnt,
            ROUND(SUM(distance_km), 1) AS total_km,
            ROUND(AVG(distance_km), 2) AS avg_trip_km
        FROM dwd_drive_log
        WHERE CAST(dt AS DATE) >= (SELECT MAX(CAST(dt AS DATE)) - INTERVAL 6 DAY FROM dwd_drive_log)
        GROUP BY brand
        ORDER BY total_km DESC
    """)

    # 3. 不同类型车辆月度行程统计
    con.execute("""
        CREATE OR REPLACE TABLE ads_month_trip_by_type AS
        SELECT
            strftime(CAST(dt AS DATE), '%Y-%m') AS month,
            vehicle_type, energy_type,
            COUNT(DISTINCT trip_id) AS trip_cnt,
            ROUND(AVG(distance_km), 2) AS avg_trip_km,
            ROUND(SUM(distance_km), 1) AS total_km,
            ROUND(AVG(avg_speed_kmh), 1) AS avg_speed
        FROM dwd_drive_log
        GROUP BY 1, 2, 3
        ORDER BY 1, 2
    """)

    # 4. 告警主题月度汇总
    con.execute("""
        CREATE OR REPLACE TABLE ads_month_fault AS
        SELECT
            strftime(CAST(fault_time AS DATE), '%Y-%m') AS month,
            fault_code, description, component,
            COUNT(*) AS fault_cnt,
            COUNT(DISTINCT car_id) AS affected_cars,
            COUNT(*) * 1.0 / COUNT(DISTINCT car_id) AS faults_per_car
        FROM dwd_fault_log
        GROUP BY 1, 2, 3, 4
        ORDER BY fault_cnt DESC
    """)

    # 5. 温控主题月度汇总
    con.execute("""
        CREATE OR REPLACE TABLE ads_month_battery_temp AS
        SELECT
            strftime(CAST(dt AS DATE), '%Y-%m') AS month,
            brand,
            ROUND(AVG(avg_pack_temp), 2) AS avg_pack_temp,
            ROUND(MAX(max_cell_temp), 2) AS max_cell_temp,
            ROUND(AVG(avg_soc), 1) AS avg_soc,
            SUM(overheat_cnt) AS overheat_samples,
            COUNT(DISTINCT car_id) AS car_cnt
        FROM dws_daily_battery
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)

    # 6. 能耗主题：充电指标
    con.execute("""
        CREATE OR REPLACE TABLE ads_energy_charge AS
        SELECT
            strftime(CAST(start_time AS DATE), '%Y-%m') AS month,
            charge_type,
            COUNT(*) AS charge_cnt,
            ROUND(SUM(kwh), 2) AS total_kwh,
            ROUND(SUM(amount), 2) AS total_amount,
            ROUND(AVG(unit_price), 3) AS avg_unit_price,
            ROUND(AVG(kwh), 2) AS avg_kwh_per_charge
        FROM dwd_charge_log
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)

    # 7. 能耗主题：旅次消耗（车型 × 能源类型 百公里电耗）
    con.execute("""
        CREATE OR REPLACE TABLE ads_trip_energy AS
        SELECT
            brand, model_name, energy_type,
            COUNT(*) AS trip_cnt,
            ROUND(AVG(distance_km), 2) AS avg_trip_km,
            ROUND(AVG(kwh_per_100km), 2) AS avg_kwh_per_100km,
            ROUND(SUM(kwh), 1) AS total_kwh,
            ROUND(SUM(distance_km), 1) AS total_km
        FROM dws_trip_summary
        WHERE kwh > 0
        GROUP BY 1, 2, 3
        ORDER BY avg_kwh_per_100km DESC
    """)

    # 8. 能耗主题：最近 100km 能耗（按车窗口累计）
    con.execute("""
        CREATE OR REPLACE TABLE ads_last100km_energy AS
        WITH ranked AS (
            SELECT
                car_id, brand, model_name, start_time, distance_km, kwh,
                SUM(distance_km) OVER (PARTITION BY car_id ORDER BY start_time DESC
                                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_km,
                SUM(kwh) OVER (PARTITION BY car_id ORDER BY start_time DESC
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_kwh
            FROM dws_trip_summary
            WHERE kwh > 0 AND distance_km > 0
        )
        SELECT
            car_id, brand, model_name,
            ROUND(MAX(cum_km), 1) AS window_km,
            ROUND(MAX(cum_kwh), 2) AS window_kwh,
            ROUND(MAX(cum_kwh) / NULLIF(MAX(cum_km), 0) * 100, 2) AS kwh_per_100km
        FROM ranked
        WHERE cum_km <= 120
        GROUP BY 1, 2, 3
        ORDER BY kwh_per_100km DESC
    """)

    # 9. 汽车类型平均能耗
    con.execute("""
        CREATE OR REPLACE TABLE ads_avg_energy_by_type AS
        SELECT
            energy_type, vehicle_type,
            ROUND(AVG(kwh_per_100km), 2) AS avg_kwh_per_100km,
            ROUND(AVG(l_per_100km), 2) AS avg_l_per_100km,
            COUNT(*) AS trip_cnt
        FROM dwd_drive_log
        WHERE kwh_per_100km IS NOT NULL OR l_per_100km IS NOT NULL
        GROUP BY 1, 2
        ORDER BY 1
    """)
    log("ADS 层 9 张指标表装载完成")


def export_and_summary(con):
    os.makedirs(os.path.join(OUT_DIR, "ads"), exist_ok=True)
    tables = [t for (t,) in con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'ads_%' ORDER BY 1"
    ).fetchall()]
    for t in tables:
        con.execute(f"COPY {t} TO '{OUT_DIR}/ads/{t}.csv' (HEADER, DELIMITER ',')")

    summary = {}
    summary["ods_rows"] = int(con.execute("SELECT count(*) FROM ods_drive_log").fetchone()[0])
    summary["trip_cnt"] = int(con.execute("SELECT count(*) FROM dws_trip_summary").fetchone()[0])
    summary["total_km"] = round(float(con.execute("SELECT sum(distance_km) FROM dwd_drive_log").fetchone()[0] or 0), 1)
    summary["total_kwh"] = round(float(con.execute(
        "SELECT sum(energy_amount) FROM dwd_drive_log WHERE energy_unit='kWh'").fetchone()[0] or 0), 1)
    summary["avg_kwh_per_100km"] = round(float(con.execute(
        "SELECT avg(kwh_per_100km) FROM dws_trip_summary WHERE kwh_per_100km IS NOT NULL").fetchone()[0] or 0), 2)
    summary["charge_amount"] = round(float(con.execute("SELECT sum(amount) FROM dwd_charge_log").fetchone()[0] or 0), 2)
    summary["fault_cnt"] = int(con.execute("SELECT count(*) FROM dwd_fault_log").fetchone()[0])
    summary["car_cnt"] = int(con.execute("SELECT count(DISTINCT car_id) FROM dwd_drive_log").fetchone()[0])
    summary["days"] = int(con.execute("SELECT count(DISTINCT dt) FROM dwd_drive_log").fetchone()[0])

    with open(os.path.join(OUT_DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("[build] 指标摘要:", json.dumps(summary, ensure_ascii=False))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = duckdb.connect(DB_PATH, config={"threads": 4})
    load_ods(con)
    load_dim(con)
    build_dwd(con)
    build_dws(con)
    build_ads(con)
    export_and_summary(con)
    con.close()
    print(f"[build] 完成，库文件 {DB_PATH}，指标 CSV 见 {OUT_DIR}/ads/")


if __name__ == "__main__":
    main()
