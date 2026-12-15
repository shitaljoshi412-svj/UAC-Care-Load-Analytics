import streamlit as st, pandas as pd, plotly.graph_objects as go
from uac_utils import *

st.set_page_config(page_title="UAC Care Load Analytics", layout="wide")
st.title("System Capacity & Care Load Analytics — Unaccompanied Children")

@st.cache_data
def load(src):
    return add_metrics(build_daily(ingest(pd.read_csv(src))))

up = st.sidebar.file_uploader("Dataset CSV (optional)", type="csv")
try:
    data = load(up if up else "dataset.csv")
except Exception as e:
    st.warning(f"Upload the dataset CSV in the sidebar. ({e})"); st.stop()

st.sidebar.header("Filters")
lo, hi = data.index.min().date(), data.index.max().date()
rng = st.sidebar.date_input("Date range", (lo, hi), min_value=lo, max_value=hi)
if len(rng) != 2: st.stop()
gran = st.sidebar.radio("Time granularity", ["Daily", "Weekly", "Monthly"])
opts = {"Total load":"total_load","CBP custody":"cbp_custody","HHS care":"hhs_care",
        "Net intake":"net_intake","Transfers CBP→HHS":"cbp_to_hhs","Discharges":"hhs_discharged","CBP intake":"cbp_intake"}
sel = st.sidebar.multiselect("Metrics", list(opts), default=["Total load","CBP custody","HHS care"])

d = data.loc[str(rng[0]):str(rng[1])]
dg = resample_metrics(d, {"Daily":"D","Weekly":"W","Monthly":"M"}[gran])

k = compute_kpis(d)
cols = st.columns(len(k))
for c, (n, v) in zip(cols, k.items()):
    c.metric(n.split(" (")[0], f"{v:,.1f}", help=n)

def line(df, cols_, title):
    f = go.Figure()
    for lbl in cols_:
        f.add_trace(go.Scatter(x=df.index, y=df[opts[lbl]], name=lbl))
    f.update_layout(title=title, height=380, margin=dict(t=40,b=10)); return f

t1, t2, t3, t4 = st.tabs(["System Load Overview", "CBP vs HHS", "Net Intake & Backlog", "Data"])
with t1:
    st.plotly_chart(line(dg, sel or ["Total load"], f"{gran} selected metrics"), use_container_width=True)
    ov = go.Figure(go.Scatter(x=d.index, y=d["total_load"], name="Total load"))
    ov.add_trace(go.Scatter(x=d.index, y=d["load_ma7"], name="7d MA")); ov.add_trace(go.Scatter(x=d.index, y=d["load_ma14"], name="14d MA"))
    ov.update_layout(title="Total load with rolling averages", height=350); st.plotly_chart(ov, use_container_width=True)
with t2:
    st.plotly_chart(line(dg, ["CBP custody","HHS care"], "CBP vs HHS care load"), use_container_width=True)
with t3:
    b = go.Figure(go.Bar(x=dg.index, y=dg["net_intake"], name="Net intake"))
    b.update_layout(title=f"{gran} avg daily net intake (transfers − discharges)", height=350); st.plotly_chart(b, use_container_width=True)
    cs = go.Figure(go.Scatter(x=d.index, y=d["cum_net_intake"], name="Cumulative net intake", line=dict(color="crimson")))
    cs.update_layout(title="Cumulative net intake (backlog build-up)", height=350); st.plotly_chart(cs, use_container_width=True)
    st.caption(f"Sustained-backlog days: {int(d['backlog_flag'].sum())} | Prolonged-strain days: {int(d['strain_window'].sum())}")
with t4:
    st.dataframe(dg.round(2)); st.download_button("Download CSV", dg.to_csv().encode(), "uac_metrics.csv")