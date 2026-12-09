# -*- coding: utf-8 -*-
"""CI / 冒烟测试：校验 build_demo.py 产出的 ADS 指标是否落到合理区间。"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = os.path.join(BASE, "demo", "output", "summary.json")

if not os.path.exists(path):
    print(f"[fail] 未找到 {path}，请先执行 demo/build_demo.py")
    sys.exit(1)

s = json.load(open(path, encoding="utf-8"))
assert s["trip_cnt"] > 0, s
assert s["total_km"] > 0, s
assert 5 < s["avg_kwh_per_100km"] < 30, s
assert s["car_cnt"] > 0, s
print("[ok]", json.dumps(s, ensure_ascii=False))
