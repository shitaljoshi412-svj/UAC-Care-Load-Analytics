# System Capacity & Care Load Analytics for Unaccompanied Children

Healthcare-analytics project that turns daily HHS Unaccompanied Alien Children (UAC) Program counts into capacity and care-load insights: how many children are in the CBP → HHS pipeline, when the system is under strain, and whether discharges are relieving the load.

**Data:** `dataset.csv` (HHS UAC Program daily reports, 12 Jan 2023 – 21 Dec 2025, 720 reported days)

---

## Project structure

| File | Purpose |
|---|---|
| `UAC_Care_Load_Analytics.ipynb` | Full analysis notebook (runs in Google Colab) |
| `uac_utils.py` | Shared processing code: ingestion, validation, metrics, KPIs |
| `app.py` | Streamlit dashboard |
| `dataset.csv` | Source data |
| `requirements.txt` | Python dependencies |
| `figs/` | Charts used in the research paper |
| Research paper (`.docx`) | EDA, insights, recommendations |
| Executive summary (`.docx`) | One-page brief for government stakeholders |

---

## How to run

### Option A: Google Colab
1. Go to [colab.research.google.com](https://colab.research.google.com) → **File → Upload notebook** → choose `UAC_Care_Load_Analytics.ipynb`.
2. **Runtime → Run all**.
3. Upload `dataset.csv` when prompted.
4. The dashboard cell prints a tunnel password; open the `loca.lt` link and paste the password.

### Option B: Local Streamlit dashboard
```bash
pip install -r requirements.txt
streamlit run app.py
```
`app.py`, `uac_utils.py` and `dataset.csv` must be in the same folder. You can also upload a CSV from the dashboard sidebar.

---

## Methodology

1. **Ingestion & structuring:** parse dates, sort chronologically, convert text numbers (e.g. `"2,484"`), drop blank rows, build a complete daily calendar.
2. **Data quality & validation:** check duplicate and missing dates and the logical constraints *transfers ≤ CBP custody* and *discharges ≤ HHS care*. Anomalies are flagged, not removed.
3. **Gap handling:** stock variables (children in custody/care) are interpolated on unreported days; flow variables (intake, transfers, discharges) are left blank instead of zero. Weekly/monthly flows are averages per reported day.
4. **Derived metrics:**
   - Total System Load = CBP custody + HHS care
   - Net Daily Intake = transfers into HHS − discharges
   - Care Load Growth Rate = day-over-day % change in total load
   - Backlog indicator = 7-day average net intake > 0 for ≥ 7 consecutive days
5. **Trend analysis:** daily / weekly / monthly load, early vs late timeline, calendar-period comparison.
6. **Pressure & stress:** 7- and 14-day rolling averages, volatility, and prolonged-strain windows (≥ 14 consecutive days in the top load quartile).

## KPIs

| KPI | Definition | Result |
|---|---|---|
| Total Children Under Care | CBP custody + HHS care | 2,502 latest; 6,232 average |
| Net Intake Pressure | Avg daily transfers − discharges | −44.7 |
| Care Load Volatility Index | Coefficient of variation of total load | 46.7% |
| Backlog Accumulation Rate | % of days in sustained backlog | 30.6% |
| Discharge Offset Ratio | Discharges ÷ transfers | 1.35 |

## Dashboard features

- **Modules:** System Load Overview, CBP vs HHS Comparison, Net Intake & Backlog Trends, KPI Summary Cards
- **Controls:** date range selector, metric toggles, daily/weekly/monthly granularity

## Key findings

- Load peaked at **11,762** on 20 Dec 2023 and has declined to about **2,500**.
- The longest prolonged-strain window lasted **167 days** (1 Aug 2023 – 14 Jan 2024).
- About **98%** of children in the system are in HHS care, so HHS capacity is the binding constraint.
- December–January is the seasonal peak; July is the low.

## Limitations

- About one-third of calendar days (355) are unreported.
- Transfers exceed CBP custody on 86 days (likely same-day transfers).
- Net intake (CBP transfers − discharges) does not fully explain changes in HHS load, which suggests admission routes not present in this dataset.
- Descriptive analysis only; no forecasting model, length-of-stay or facility-capacity data.
