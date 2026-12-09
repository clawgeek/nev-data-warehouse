# -*- coding: utf-8 -*-
"""ADS 层指标看板（Streamlit 版，替代课程中的 FineBI 报表）。

先执行 demo/build_demo.py 生成 demo/output/ads/*.csv，再运行：
    streamlit run demo/dashboard.py
"""
import json
import os

import pandas as pd
import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
ADS_DIR = os.path.join(BASE, "output", "ads")


@st.cache_data
def load_csv(name):
    path = os.path.join(ADS_DIR, f"{name}.csv")
    return pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()


@st.cache_data
def load_summary():
    path = os.path.join(BASE, "output", "summary.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


st.set_page_config(page_title="新能源汽车数仓 · 指标看板", page_icon="🔋", layout="wide")
summary = load_summary()

st.title("🔋 新能源汽车数仓 · 指标看板")
st.caption("数据链路：车联网日志 → Flume → Kafka → HDFS → ODS → DWD → DWS → ADS")

if not summary:
    st.error("未找到指标数据，请先运行 `python demo/build_demo.py` 生成 demo/output/ads/*.csv")
    st.stop()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("接入车辆", f"{summary.get('car_cnt', 0):,}")
c2.metric("统计天数", summary.get("days", 0))
c3.metric("总里程 (km)", f"{summary.get('total_km', 0):,.0f}")
c4.metric("总耗电 (kWh)", f"{summary.get('total_kwh', 0):,.0f}")
c5.metric("平均百公里电耗", f"{summary.get('avg_kwh_per_100km', 0)} kWh")

tab1, tab2, tab3, tab4 = st.tabs(["里程主题", "能耗主题", "告警与温控", "充电与费用"])

with tab1:
    month = load_csv("ads_month_mileage")
    if not month.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("月度里程 · 按品牌")
            pivot = month.groupby(["month", "brand"])["total_km"].sum().unstack(fill_value=0)
            st.bar_chart(pivot)
        with col2:
            st.subheader("最近 7 天里程 · 按品牌")
            last7 = load_csv("ads_last7d_mileage")
            st.bar_chart(last7.set_index("brand")["total_km"])
        st.subheader("不同车身类型月度行程")
        tt = load_csv("ads_month_trip_by_type")
        st.dataframe(tt, width='stretch', hide_index=True)

with tab2:
    trip = load_csv("ads_trip_energy")
    if not trip.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("车型百公里电耗排行")
            top = trip.sort_values("avg_kwh_per_100km", ascending=False).head(12)
            st.bar_chart(top.set_index("model_name")["avg_kwh_per_100km"])
        with col2:
            st.subheader("能源类型平均能耗")
            avg = load_csv("ads_avg_energy_by_type")
            st.dataframe(avg, width='stretch', hide_index=True)
        st.subheader("最近 100km 能耗（按车）")
        st.dataframe(load_csv("ads_last100km_energy").head(20), width='stretch', hide_index=True)

with tab3:
    fault = load_csv("ads_month_fault")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("月度告警 Top 10")
        if not fault.empty:
            st.bar_chart(fault.head(10).set_index("description")["fault_cnt"])
    with col2:
        st.subheader("电池温度月度走势")
        temp = load_csv("ads_month_battery_temp")
        if not temp.empty:
            st.bar_chart(temp.groupby("month")["avg_pack_temp"].mean())
    if not fault.empty:
        st.dataframe(fault, width='stretch', hide_index=True)

with tab4:
    charge = load_csv("ads_energy_charge")
    if not charge.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("充电电量 · 快充 / 慢充")
            pivot = charge.groupby(["month", "charge_type"])["total_kwh"].sum().unstack(fill_value=0)
            st.bar_chart(pivot)
        with col2:
            st.subheader("充电费用")
            pivot2 = charge.groupby(["month", "charge_type"])["total_amount"].sum().unstack(fill_value=0)
            st.bar_chart(pivot2)
        st.dataframe(charge, width='stretch', hide_index=True)
        st.metric("累计充电费用（元）", f"{summary.get('charge_amount', 0):,.2f}")
