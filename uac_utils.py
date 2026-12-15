import pandas as pd, numpy as np

COLMAP = {
    "date": "date",
    "apprehended": "cbp_intake",       # Children apprehended and placed in CBP custody
    "in cbp": "cbp_custody",           # Children in CBP custody
    "transferred": "cbp_to_hhs",       # Children transferred out of CBP custody
    "in hhs": "hhs_care",              # Children in HHS Care
    "discharged": "hhs_discharged",    # Children discharged from HHS Care
}

def standardize_columns(df):
    new = {}
    for c in df.columns:
        k = str(c).lower().replace("*", "").strip()
        if k == "date": new[c] = "date"
        elif "apprehended" in k: new[c] = "cbp_intake"
        elif "transferred" in k: new[c] = "cbp_to_hhs"
        elif "discharged" in k: new[c] = "hhs_discharged"
        elif "in cbp" in k: new[c] = "cbp_custody"
        elif "in hhs" in k: new[c] = "hhs_care"
    df = df.rename(columns=new)
    need = ["date","cbp_intake","cbp_custody","cbp_to_hhs","hhs_care","hhs_discharged"]
    missing = [c for c in need if c not in df.columns]
    if missing: raise ValueError(f"Could not map columns: {missing}. Found: {list(df.columns)}")
    return df[need]

def ingest(raw):
    """Step 1: ingestion & structuring -> complete daily index."""
    df = standardize_columns(raw.copy())
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    for c in df.columns[1:]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ""), errors="coerce")
    df = df.sort_values("date")
    return df

def validate(df):
    """Step 2: quality checks. Returns (report dict, anomalies DataFrame)."""
    full = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    rep = {
        "rows": len(df),
        "date_min": df["date"].min(), "date_max": df["date"].max(),
        "duplicate_dates": int(df["date"].duplicated().sum()),
        "missing_calendar_days": int(len(full.difference(pd.DatetimeIndex(df["date"].unique())))),
        "null_values": df.isna().sum().to_dict(),
    }
    d = df.drop_duplicates("date", keep="last").set_index("date")
    viol1 = d["cbp_to_hhs"] > d["cbp_custody"]
    viol2 = d["hhs_discharged"] > d["hhs_care"]
    neg = (d.select_dtypes("number") < 0).any(axis=1)
    rep["transfers_gt_cbp_custody"] = int(viol1.sum())
    rep["discharges_gt_hhs_care"] = int(viol2.sum())
    rep["negative_values"] = int(neg.sum())
    an = pd.DataFrame({"transfers_gt_cbp_custody": viol1, "discharges_gt_hhs_care": viol2, "negative_value": neg})
    an = an[an.any(axis=1)]
    return rep, an

def build_daily(df):
    """Complete daily index. Stocks (custody/care) interpolated, flows filled with 0; imputed days flagged."""
    d = df.drop_duplicates("date", keep="last").set_index("date").sort_index()
    idx = pd.date_range(d.index.min(), d.index.max(), freq="D")
    d = d.reindex(idx); d.index.name = "date"
    d["imputed"] = d.isna().any(axis=1)
    for c in ["cbp_custody", "hhs_care"]:
        d[c] = d[c].interpolate(limit_direction="both")
    # flows on unreported days are unknown -> keep NaN (never fabricate zeros)
    return d

def add_metrics(d, backlog_window=7):
    """Step 3 & 5: derived capacity metrics + rolling pressure indicators."""
    d = d.copy()
    d["total_load"] = d["cbp_custody"] + d["hhs_care"]
    d["net_intake"] = d["cbp_to_hhs"] - d["hhs_discharged"]
    d["growth_rate_pct"] = d["total_load"].pct_change().replace([np.inf, -np.inf], np.nan) * 100
    d["cum_net_intake"] = d["net_intake"].fillna(0).cumsum()   # cumulative over reported days
    for w in (7, 14):
        d[f"load_ma{w}"] = d["total_load"].rolling(w).mean()
        d[f"net_intake_ma{w}"] = d["net_intake"].rolling(w, min_periods=max(2, w // 2)).mean()
        d[f"load_std{w}"] = d["total_load"].rolling(w).std()
    # sustained backlog = 7-day avg net intake > 0 for >= backlog_window consecutive days
    pos = (d["net_intake_ma7"] > 0).fillna(False)
    g = (pos != pos.shift()).cumsum()
    d["backlog_flag"] = pos & (pos.groupby(g).transform("size") >= backlog_window)
    d["volatility_14d"] = d["growth_rate_pct"].rolling(14, min_periods=7).std()
    thr = d["total_load"].quantile(0.75)
    d["high_load"] = d["total_load"] > thr
    # prolonged strain: >= 14 consecutive high-load days
    grp = (d["high_load"] != d["high_load"].shift()).cumsum()
    run = d.groupby(grp)["high_load"].transform("size")
    d["strain_window"] = d["high_load"] & (run >= 14)
    return d

def resample_metrics(d, rule):
    """rule: 'D', 'W', 'M'. Stocks and flows -> average per reported day (flows have gaps, so sums would understate)."""
    if rule == "D": return d
    agg = {"cbp_custody":"mean","hhs_care":"mean","total_load":"mean",
           "cbp_intake":"mean","cbp_to_hhs":"mean","hhs_discharged":"mean","net_intake":"mean"}
    return d.resample("ME" if rule == "M" else rule).agg(agg)

def compute_kpis(d):
    tr, ds = d["cbp_to_hhs"].sum(), d["hhs_discharged"].sum()
    return {
        "Total Children Under Care (latest)": float(d["total_load"].iloc[-1]),
        "Total Children Under Care (avg)": float(d["total_load"].mean()),
        "Net Intake Pressure (avg daily transfers - discharges)": float(d["net_intake"].mean()),
        "Care Load Volatility Index (CV of load, %)": float(d["total_load"].std() / d["total_load"].mean() * 100),
        "Backlog Accumulation Rate (% of days in sustained backlog)": float(d["backlog_flag"].mean() * 100),
        "Discharge Offset Ratio (discharges / transfers)": float(ds / tr) if tr else float("nan"),
    }