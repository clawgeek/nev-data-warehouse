# -*- coding: utf-8 -*-
"""维度数据生成器：模拟车企业务库（MySQL）中的维度表快照。

对应课程「维度数据同步」环节：维度表存放在业务库 MySQL，通过 DataX 全量/增量同步到 Hive DIM 层。
本脚本把同样的数据结构落到本地 CSV，既可用于 DataX 导入，也可用于 demo 环境直接建 DIM 层。

用法：
    python datagen/generate_dim.py --out datagen/output/dim
"""
import argparse
import csv
import os
import random
from datetime import date, timedelta

random.seed(20240810)

BRANDS = {
    "比亚迪": ["秦PLUS", "汉EV", "宋PLUS", "海豹", "唐DM-i"],
    "特斯拉": ["Model 3", "Model Y"],
    "蔚来": ["ES6", "ET5", "ET7"],
    "小鹏": ["P7", "G9", "G6"],
    "理想": ["L7", "L8", "L9"],
    "埃安": ["AION S", "AION Y"],
}

# 车型 -> (能源类型, 电池容量 kWh, 电机功率 kW, 续航 km, 百公里电耗基线 kWh)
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

REGIONS = [
    (110000, "北京市", "北京市", "朝阳区"),
    (110100, "北京市", "北京市", "海淀区"),
    (310000, "上海市", "上海市", "浦东新区"),
    (310100, "上海市", "上海市", "闵行区"),
    (440300, "广东省", "深圳市", "南山区"),
    (440100, "广东省", "广州市", "天河区"),
    (320100, "江苏省", "南京市", "江宁区"),
    (330100, "浙江省", "杭州市", "余杭区"),
    (510100, "四川省", "成都市", "高新区"),
    (210200, "辽宁省", "大连市", "高新园区"),
]

STATIONS = [
    ("CS001", "国网朝阳充电站", 110000, 24, 1200, "国家电网"),
    ("CS002", "特来电海淀中关村站", 110100, 32, 1600, "特来电"),
    ("CS003", "星星充电浦东金桥站", 310000, 20, 1000, "星星充电"),
    ("CS004", "蔚来换电闵行站", 310100, 12, 600, "蔚来能源"),
    ("CS005", "比亚迪深圳南山旗舰站", 440300, 40, 2400, "比亚迪"),
    ("CS006", "小鹏广州天河超充站", 440100, 16, 960, "小鹏超充"),
    ("CS007", "国网南京江宁站", 320100, 18, 900, "国家电网"),
    ("CS008", "理想杭州余杭站", 330100, 14, 840, "理想汽车"),
    ("CS009", "特来电成都高新站", 510100, 26, 1300, "特来电"),
    ("CS010", "国网大连高新站", 210200, 10, 500, "国家电网"),
]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="datagen/output/dim")
    ap.add_argument("--cars", type=int, default=200)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    # 1. 车型维度
    model_rows, model_ids = [], []
    mid = 1001
    for brand, models in BRANDS.items():
        for name in models:
            energy, battery, motor, rng, base = MODEL_SPEC[name]
            vt = "SUV" if any(k in name for k in ("Y", "6", "7", "8", "9", "PLUS", "G9", "ES6")) else "轿车"
            model_ids.append((mid, name))
            model_rows.append([mid, name, brand, vt, energy, battery, motor, rng,
                               (date(2022, 1, 1) + timedelta(days=random.randint(0, 900))).isoformat()])
            mid += 1
    write_csv(f"{args.out}/car_model_info.csv",
              ["model_id", "model_name", "brand", "vehicle_type", "energy_type",
               "battery_kwh", "motor_kw", "range_km", "launch_date"], model_rows)

    # 2. 区域维度
    write_csv(f"{args.out}/region_info.csv",
              ["region_id", "province", "city", "district"], [list(r) for r in REGIONS])

    # 3. 充电站 / 充电桩维度
    station_rows, charger_rows = [], []
    for sid, sname, region_id, cnt, power, op in STATIONS:
        station_rows.append([sid, sname, region_id, cnt, power, op])
        for i in range(1, cnt + 1):
            ctype = "快充" if i % 3 else "慢充"
            kw = 120 if ctype == "快充" else 7
            charger_rows.append([f"{sid}-{i:03d}", sid, ctype, kw])
    write_csv(f"{args.out}/charge_station_info.csv",
              ["station_id", "station_name", "region_id", "charger_count", "total_power_kw", "operator"], station_rows)
    write_csv(f"{args.out}/charger_info.csv",
              ["charger_id", "station_id", "charger_type", "power_kw"], charger_rows)

    # 4. 车辆维度
    car_rows = []
    for i in range(args.cars):
        model_id, _ = random.choice(model_ids)
        region = random.choice(REGIONS)[0]
        vin = f"LGX{random.randint(10**11, 10**12 - 1)}"
        car_rows.append([f"C{i + 1:05d}", vin, model_id, region,
                         f"辽B{random.randint(10000, 99999)}" if region == 210200 else f"粤B{random.randint(10000, 99999)}",
                         (date(2023, 1, 1) + timedelta(days=random.randint(0, 700))).isoformat(),
                         random.choice(["个人", "个人", "个人", "网约车", "租赁"])])
    write_csv(f"{args.out}/car_info.csv",
              ["car_id", "vin", "model_id", "region_id", "plate_no", "purchase_date", "owner_type"], car_rows)

    # 5. 电价维度（分时段）
    price_rows, pid = [], 1
    for region_id, *_ in REGIONS:
        for period, price in (("峰", 1.28), ("平", 0.86), ("谷", 0.42)):
            price_rows.append([f"P{pid:04d}", region_id, period, price])
            pid += 1
    write_csv(f"{args.out}/energy_price_info.csv",
              ["price_id", "region_id", "period_type", "price_per_kwh"], price_rows)

    print(f"维度数据已生成 -> {args.out}")
    print(f"  车型 {len(model_rows)} / 车辆 {len(car_rows)} / 区域 {len(REGIONS)} / 充电站 {len(STATIONS)} / 充电桩 {len(charger_rows)}")


if __name__ == "__main__":
    main()
