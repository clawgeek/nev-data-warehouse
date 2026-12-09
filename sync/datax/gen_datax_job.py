# -*- coding: utf-8 -*-
"""DataX 配置生成器：一键产出「MySQL -> HDFS 维度同步」与「Hive -> MySQL 指标导出」任务。

用法：
    python sync/datax/gen_datax_job.py --mode dim --out sync/datax/json
    python sync/datax/gen_datax_job.py --mode ads --out sync/datax/json
"""
import argparse
import json
import os

MYSQL = {
    "username": "nev_rw",
    "password": "Nev@2026",
    "writer_host": "hadoop102",
    "writer_db": "nev_report",
}

DIM_TABLES = {
    "car_model_info": ["model_id", "model_name", "brand", "vehicle_type", "energy_type",
                       "battery_kwh", "motor_kw", "range_km", "launch_date"],
    "car_info": ["car_id", "vin", "model_id", "region_id", "plate_no", "purchase_date", "owner_type"],
    "region_info": ["region_id", "province", "city", "district"],
    "charge_station_info": ["station_id", "station_name", "region_id", "charger_count",
                            "total_power_kw", "operator"],
    "charger_info": ["charger_id", "station_id", "charger_type", "power_kw"],
    "energy_price_info": ["price_id", "region_id", "period_type", "price_per_kwh"],
}

ADS_TABLES = {
    "ads_month_mileage": ["month", "brand", "energy_type", "car_cnt", "trip_cnt",
                          "total_km", "avg_trip_km", "total_kwh"],
    "ads_last7d_mileage": ["brand", "car_cnt", "trip_cnt", "total_km", "avg_trip_km"],
    "ads_month_trip_by_type": ["month", "vehicle_type", "energy_type", "trip_cnt",
                               "avg_trip_km", "total_km", "avg_speed"],
    "ads_month_fault": ["month", "fault_code", "description", "component", "fault_cnt",
                        "affected_cars", "faults_per_car"],
    "ads_month_battery_temp": ["month", "brand", "avg_pack_temp", "max_cell_temp",
                               "avg_soc", "overheat_samples", "car_cnt"],
    "ads_energy_charge": ["month", "charge_type", "charge_cnt", "total_kwh",
                          "total_amount", "avg_unit_price", "avg_kwh_per_charge"],
    "ads_trip_energy": ["brand", "model_name", "energy_type", "trip_cnt", "avg_trip_km",
                        "avg_kwh_per_100km", "total_kwh", "total_km"],
    "ads_last100km_energy": ["car_id", "brand", "model_name", "window_km", "window_kwh", "kwh_per_100km"],
    "ads_avg_energy_by_type": ["energy_type", "vehicle_type", "avg_kwh_per_100km",
                               "avg_l_per_100km", "trip_cnt"],
}


def dim_job(table, cols):
    """业务库 -> HDFS（textfile，逗号分隔），供 Hive 外部表直接映射。"""
    return {
        "job": {
            "setting": {"speed": {"channel": 3}, "errorLimit": {"record": 0, "percentage": 0.02}},
            "content": [{
                "reader": {
                    "name": "mysqlreader",
                    "parameter": {
                        "username": MYSQL["username"], "password": MYSQL["password"],
                        "column": cols,
                        "connection": [{"table": [table],
                                        "jdbcUrl": ["jdbc:mysql://hadoop102:3306/nev_business?useSSL=false"]}],
                    },
                },
                "writer": {
                    "name": "hdfswriter",
                    "parameter": {
                        "defaultFS": "hdfs://hadoop102:8020",
                        "fileType": "text",
                        "path": f"/warehouse/nev/dim/dim_{table}",
                        "fileName": f"dim_{table}",
                        "fieldDelimiter": ",",
                        "writeMode": "append",
                        "column": [{"name": c, "type": "string"} for c in cols],
                    },
                },
            }],
        }
    }


def ads_job(table, cols):
    """Hive(ORC) -> MySQL 报表库，采用 replace 覆盖写入保证幂等。"""
    return {
        "job": {
            "setting": {"speed": {"channel": 2}, "errorLimit": {"record": 0, "percentage": 0.02}},
            "content": [{
                "reader": {
                    "name": "hdfsreader",
                    "parameter": {
                        "path": f"/warehouse/nev/ads/{table}/dt=${{dt}}",
                        "defaultFS": "hdfs://hadoop102:8020",
                        "fileType": "orc",
                        "column": [f"*"],
                        "fieldDelimiter": "\t",
                    },
                },
                "writer": {
                    "name": "mysqlwriter",
                    "parameter": {
                        "username": MYSQL["username"], "password": MYSQL["password"],
                        "writeMode": "replace",
                        "column": cols,
                        "connection": [{"table": [table],
                                        "jdbcUrl": f"jdbc:mysql://{MYSQL['writer_host']}:3306/"
                                                   f"{MYSQL['writer_db']}?useSSL=false"}],
                    },
                },
            }],
        }
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["dim", "ads"], required=True)
    ap.add_argument("--out", default="sync/datax/json")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    tables = DIM_TABLES if args.mode == "dim" else ADS_TABLES

    for t, cols in tables.items():
        job = dim_job(t, cols) if args.mode == "dim" else ads_job(t, cols)
        path = os.path.join(args.out, f"{args.mode}_{t}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False, indent=2)
        print(f"生成 {path}")

    # 顺序执行脚本，DolphinScheduler 直接调用
    sh = os.path.join(args.out, f"run_{args.mode}.sh")
    with open(sh, "w", encoding="utf-8") as f:
        f.write("#!/usr/bin/env bash\nset -euo pipefail\n")
        f.write(f'cd "$(dirname "$0")"\n')
        for t in tables:
            f.write(f'python /opt/module/datax/bin/datax.py {args.mode}_{t}.json\n')
    os.chmod(sh, 0o755)
    print(f"生成执行脚本 {sh}")


if __name__ == "__main__":
    main()
