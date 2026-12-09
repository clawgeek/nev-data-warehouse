# -*- coding: utf-8 -*-
"""业务日志生成器：模拟车联网上报的五类日志，按天落地为 JSON 行文本。

对应课程「采集数据模拟生成」环节：真实场景下 App 端埋点日志写入磁盘文件，
由 Flume Taildir Source 实时采集进 Kafka。本脚本产出同样格式的文件，可直接喂给 Flume。

产出目录结构：
    datagen/output/log/dt=2026-11-10/drive.log
    datagen/output/log/dt=2026-11-10/charge.log
    datagen/output/log/dt=2026-11-10/fault.log
    datagen/output/log/dt=2026-11-10/motor.log
    datagen/output/log/dt=2026-11-10/battery.log

用法：
    python datagen/generate_log.py --days 30 --cars 60 --start 2026-11-10
"""
import argparse
import json
import os
import random
import uuid
from datetime import datetime, timedelta

random.seed(20260810)

MODEL_SPEC = {
    "秦PLUS": ("PHEV", 18.3, 145, 120, 12.5),
    "汉EV": ("BEV", 85.4, 380, 610, 15.6),
    "宋PLUS": ("PHEV", 18.3, 145, 110, 13.2),
    "海豹": ("BEV", 82.5, 390, 700, 14.8),
    "唐DM-i": ("PHEV", 45.8, 452, 215, 14.0),
    "Model 3": ("BEV", 60.0, 194, 556, 12.8),
    "Model Y": ("BEV", 78.4, 357, 688, 14.2),
    "ES6": ("BEV", 75.0, 360, 490, 17.5),
    "ET5": ("BEV", 75.0, 360, 560, 15.9),
    "ET7": ("BEV", 100.0, 480, 675, 16.2),
    "P7": ("BEV", 82.7, 203, 706, 13.9),
    "G9": ("BEV", 98.0, 405, 702, 15.4),
    "G6": ("BEV", 66.0, 218, 580, 13.6),
    "L7": ("PHEV", 42.8, 330, 210, 15.1),
    "L8": ("PHEV", 42.8, 330, 210, 15.4),
    "L9": ("PHEV", 44.5, 330, 215, 16.0),
    "AION S": ("BEV", 58.8, 150, 510, 12.9),
    "AION Y": ("BEV", 61.5, 150, 610, 13.3),
}

REGIONS = [110000, 110100, 310000, 310100, 440300, 440100, 320100, 330100, 510100, 210200]
STATIONS = ["CS001", "CS002", "CS003", "CS004", "CS005", "CS006", "CS007", "CS008", "CS009", "CS010"]
STATION_CHARGERS = {
    "CS001": ["CS001-001", "CS001-002", "CS001-004"],
    "CS002": ["CS002-001", "CS002-005", "CS002-008"],
    "CS003": ["CS003-002", "CS003-003", "CS003-006"],
    "CS004": ["CS004-001", "CS004-002", "CS004-004"],
    "CS005": ["CS005-001", "CS005-004", "CS005-009"],
    "CS006": ["CS006-001", "CS006-002", "CS006-006"],
    "CS007": ["CS007-001", "CS007-003"],
    "CS008": ["CS008-001", "CS008-002"],
    "CS009": ["CS009-002", "CS009-005"],
    "CS010": ["CS010-001", "CS010-003"],
}
FAULT_CODES = [
    ("BMS_001", "电池温度过高", "动力电池", 3),
    ("MCU_002", "电机控制器过温", "电机系统", 2),
    ("VCU_003", "整车控制器通讯故障", "整车控制", 3),
    ("CHG_004", "充电枪连接异常", "充电系统", 1),
    ("TM_005", "胎压异常", "底盘", 1),
    ("BMS_006", "单体压差过大", "动力电池", 2),
]


def load_cars(path):
    """读取维度车辆表，让日志中的 car_id/model_id/vin 与 DIM 层保持一致。"""
    cars, models = [], {}
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        for line in f:
            row = dict(zip(header, line.strip().split(",")))
            cars.append(row)
    return cars


def load_models(path):
    models = {}
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        for line in f:
            row = dict(zip(header, line.strip().split(",")))
            name = row["model_name"]
            models[row["model_id"]] = (name,) + MODEL_SPEC.get(name, ("BEV", 60, 200, 500, 14))
    return models


def rand_ts(day, hour_start=6, hour_end=23):
    return datetime(day.year, day.month, day.day,
                    random.randint(hour_start, hour_end), random.randint(0, 59), random.randint(0, 59))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--cars", type=int, default=60, help="参与上报的车辆数，0 表示全部")
    ap.add_argument("--start", default="2026-11-10")
    ap.add_argument("--dim", default="datagen/output/dim")
    ap.add_argument("--out", default="datagen/output/log")
    args = ap.parse_args()

    all_cars = load_cars(os.path.join(args.dim, "car_info.csv"))
    models = load_models(os.path.join(args.dim, "car_model_info.csv"))
    cars = all_cars[: args.cars] if args.cars else all_cars
    start = datetime.strptime(args.start, "%Y-%m-%d")

    total = {"drive": 0, "charge": 0, "fault": 0, "motor": 0, "battery": 0}
    for d in range(args.days):
        day = start + timedelta(days=d)
        out_dir = os.path.join(args.out, f"dt={day:%Y-%m-%d}")
        os.makedirs(out_dir, exist_ok=True)
        buckets = {k: [] for k in total}

        for car in cars:
            name, energy_type, battery, motor_kw, range_km, base = models[car["model_id"]]
            car_id, vin = car["car_id"], car["vin"]
            region = int(car["region_id"])
            soc = random.uniform(45, 95)
            trips = random.choices([0, 1, 2, 3], weights=[8, 32, 42, 18])[0]
            day_km = 0.0

            for t in range(trips):
                trip_id = f"T{day:%Y%m%d}{car_id[-3:]}{t + 1}"
                st = rand_ts(day)
                km = round(max(2.0, random.gauss(28, 14)), 1)
                dur = int(km / random.uniform(18, 42) * 3600)
                et = st + timedelta(seconds=dur)
                # 纯电 / 混动 / 新能源燃料 三种行驶模式
                if energy_type == "BEV":
                    mode = "纯电"
                else:
                    mode = random.choices(["纯电", "混动", "新能源燃料"], weights=[55, 30, 15])[0]
                if mode == "纯电":
                    energy = round(km * base / 100 * random.uniform(0.88, 1.2), 3)
                    unit = "kWh"
                    soc_drop = min(energy / battery * 100, soc - 5)
                elif mode == "混动":
                    energy = round(km * base / 100 * 0.42 * random.uniform(0.85, 1.15), 3)
                    unit = "kWh"
                    soc_drop = min(energy / battery * 100, soc - 5)
                else:
                    energy = round(km * random.uniform(5.2, 7.6), 3)
                    unit = "L"
                    soc_drop = 0.5
                soc_drop = max(soc_drop, 0.5)
                start_soc = round(soc, 1)
                soc = max(5.0, soc - soc_drop)
                buckets["drive"].append({
                    "log_id": str(uuid.uuid4()),
                    "car_id": car_id, "vin": vin, "model_id": car["model_id"],
                    "trip_id": trip_id, "drive_mode": mode,
                    "start_time": st.strftime("%Y-%m-%d %H:%M:%S"),
                    "end_time": et.strftime("%Y-%m-%d %H:%M:%S"),
                    "distance_km": km, "duration_sec": dur,
                    "avg_speed": round(km / max(dur, 1) * 3600, 1),
                    "max_speed": round(random.uniform(70, 125), 1),
                    "start_soc": start_soc, "end_soc": round(soc, 1),
                    "energy_amount": energy, "energy_unit": unit,
                    "start_region_id": region,
                    "end_region_id": random.choice(REGIONS),
                })
                day_km += km
                # 电机日志：行程内每小时一条
                for h in range(max(1, dur // 3600)):
                    buckets["motor"].append({
                        "log_id": str(uuid.uuid4()), "car_id": car_id,
                        "motor_id": f"M{car_id[-3:]}", "model_id": car["model_id"],
                        "log_time": (st + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S"),
                        "rpm": random.randint(1200, 9500),
                        "torque_nm": round(random.uniform(60, 320), 1),
                        "temperature": round(random.uniform(42, 78), 1),
                        "voltage": round(random.uniform(320, 402), 1),
                    })

            # 电池组日志：每天 6 个采样点，温度与 SOC 联动
            for h in range(6):
                temp = random.gauss(31, 5) + (3 if 13 <= h <= 16 else 0)
                buckets["battery"].append({
                    "log_id": str(uuid.uuid4()), "car_id": car_id,
                    "battery_id": f"B{car_id[-3:]}", "model_id": car["model_id"],
                    "log_time": (day + timedelta(hours=h * 4 + 2)).strftime("%Y-%m-%d %H:%M:%S"),
                    "pack_temp": round(temp, 1),
                    "cell_temp_max": round(temp + random.uniform(1, 4), 1),
                    "cell_temp_min": round(temp - random.uniform(1, 4), 1),
                    "soc": round(soc, 1), "soh": round(random.uniform(94, 100), 1),
                    "voltage": round(random.uniform(330, 400), 1),
                })

            # 充电日志：低电量且非极低概率充电
            if soc < 45 and random.random() < 0.75:
                station = random.choice(STATIONS)
                charger = random.choice(STATION_CHARGERS[station])
                period = "峰" if random.random() < 0.35 else ("平" if random.random() < 0.6 else "谷")
                price = {"峰": 1.28, "平": 0.86, "谷": 0.42}[period]
                c_st = rand_ts(day, 18, 23) if period == "峰" else rand_ts(day, 0, 8)
                soc_end = random.uniform(80, 100)
                kwh = round((soc_end - soc) / 100 * battery, 2)
                c_dur = int(kwh / random.uniform(30, 90) * 60)
                buckets["charge"].append({
                    "charge_id": f"CG{day:%Y%m%d}{car_id[-3:]}{random.randint(1, 9)}",
                    "car_id": car_id, "vin": vin,
                    "charger_id": charger, "station_id": station,
                    "start_time": c_st.strftime("%Y-%m-%d %H:%M:%S"),
                    "end_time": (c_st + timedelta(minutes=c_dur)).strftime("%Y-%m-%d %H:%M:%S"),
                    "soc_start": round(soc, 1), "soc_end": round(soc_end, 1),
                    "kwh": kwh, "amount": round(kwh * price + random.uniform(0, 2), 2),
                    "charge_type": "快充" if charger.split("-")[-1] in ("001", "002", "005") else "慢充",
                    "period_type": period, "region_id": region,
                })

            # 故障日志：整体约 2% 车辆/天
            if random.random() < 0.02:
                code, desc, comp, level = random.choice(FAULT_CODES)
                f_t = rand_ts(day)
                buckets["fault"].append({
                    "fault_id": str(uuid.uuid4()), "car_id": car_id, "vin": vin,
                    "model_id": car["model_id"],
                    "fault_time": f_t.strftime("%Y-%m-%d %H:%M:%S"),
                    "fault_code": code, "fault_level": level,
                    "component": comp, "description": desc,
                    "region_id": region,
                })

        files = {"drive": "drive.log", "charge": "charge.log", "fault": "fault.log",
                 "motor": "motor.log", "battery": "battery.log"}
        for k, fname in files.items():
            with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
                for row in buckets[k]:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            total[k] += len(buckets[k])

    print(f"日志数据已生成 -> {args.out}（{args.days} 天，{len(cars)} 辆车）")
    for k, v in total.items():
        print(f"  {k:<8}{v:>10} 条")


if __name__ == "__main__":
    main()
