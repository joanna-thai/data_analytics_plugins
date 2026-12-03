# Streamlit data apps

Use Streamlit when the "dashboard" needs Python logic (models, what-if inputs,
custom analysis) or a quick internal tool. For governed, widely shared KPI
reporting prefer the organisation's BI tool.

## Minimal production-shaped app

```
app/
├── streamlit_app.py
├── queries.py
├── requirements.txt          # streamlit, pandas, plotly, + warehouse connector
└── .streamlit/
    ├── config.toml           # theme
    └── secrets.toml          # NEVER commit — add to .gitignore
```

`.streamlit/secrets.toml` (local only; in Streamlit Community Cloud / Snowflake /
your platform use its secrets manager):
```toml
[connections.warehouse]
url = "postgresql+psycopg2://USER:PASSWORD@HOST:5432/DB"   # or snowflake://… / databricks://…
```

`queries.py`:
```python
KPI_SQL = """
SELECT date_trunc('day', ordered_at)::date AS day,
       region,
       SUM(net_amount)                     AS revenue,
       COUNT(DISTINCT order_id)            AS orders
FROM marts.fct_orders
WHERE ordered_at >= :start AND ordered_at < :end
GROUP BY 1, 2
"""
```

`streamlit_app.py`:
```python
import datetime as dt

import pandas as pd
import plotly.express as px
import streamlit as st

from queries import KPI_SQL

st.set_page_config(page_title="Revenue overview", layout="wide")

conn = st.connection("warehouse", type="sql")          # reads [connections.warehouse] from secrets


@st.cache_data(ttl=600, show_spinner="Loading data…")   # cache query results for 10 minutes
def load(start: dt.date, end: dt.date) -> pd.DataFrame:
    df = conn.query(KPI_SQL, params={"start": start, "end": end}, ttl=600)
    df["day"] = pd.to_datetime(df["day"])
    return df


with st.sidebar:
    today = dt.date.today()
    period = st.date_input("Period", (today - dt.timedelta(days=90), today))
    if len(period) != 2:                       # user is still picking the end date
        st.stop()
    start, end = period
    df = load(start, end + dt.timedelta(days=1))
    regions = st.multiselect("Region", sorted(df["region"].unique()))
if regions:
    df = df[df["region"].isin(regions)]
if df.empty:
    st.warning("No data for this selection.")
    st.stop()

st.title("Revenue overview")
st.caption(f"Data through {df['day'].max():%Y-%m-%d} · Source: marts.fct_orders · net of refunds")

midpoint = pd.Timestamp(start) + (pd.Timestamp(end) - pd.Timestamp(start)) / 2
cur = df[df["day"] > midpoint]
prev = df[df["day"] <= midpoint]
c1, c2, c3 = st.columns(3)
rev, prev_rev = cur["revenue"].sum(), prev["revenue"].sum()
orders, prev_orders = cur["orders"].sum(), prev["orders"].sum()
c1.metric("Revenue", f"${rev:,.0f}", f"{(rev / prev_rev - 1):+.1%}" if prev_rev else None)
c2.metric("Orders", f"{orders:,}", f"{(orders / prev_orders - 1):+.1%}" if prev_orders else None)
c3.metric("AOV", f"${rev / orders:,.2f}" if orders else "–")

daily = df.groupby("day", as_index=False)["revenue"].sum()
st.plotly_chart(px.line(daily, x="day", y="revenue", title="Daily revenue"), use_container_width=True)

by_region = df.groupby("region", as_index=False)["revenue"].sum().sort_values("revenue")
st.plotly_chart(px.bar(by_region, x="revenue", y="region", orientation="h",
                       title="Revenue by region"), use_container_width=True)

with st.expander("Detail"):
    st.dataframe(df.sort_values(["day", "region"], ascending=[False, True]), hide_index=True)
    st.download_button("Download CSV", df.to_csv(index=False), "revenue.csv", "text/csv")
```

Run: `streamlit run app/streamlit_app.py`.

Note: the KPI split above compares the second half of the selected period with
the first half — replace with your agreed comparison (vs prior period, vs target).

## Rules

* **Secrets** only in `st.secrets` / platform secret manager; `.streamlit/secrets.toml`
  in `.gitignore`.
* **Cache** data loads with `@st.cache_data(ttl=…)`; cache clients/models with
  `@st.cache_resource`. Every widget interaction reruns the script top to bottom.
* **Parameterised SQL** (`params=`), never f-strings with user input.
* Aggregate in SQL; send small frames to the browser (`st.dataframe` on millions of
  rows is slow).
* Use `st.form` to batch inputs that trigger expensive queries; `st.session_state`
  for state across reruns.
* Multipage: `pages/` folder or `st.navigation`.
* Deploy: Streamlit Community Cloud, Streamlit in Snowflake, Databricks Apps,
  or a container behind SSO. Add authentication for anything non-public.

## Dash alternative

Plotly Dash suits apps needing fine-grained callbacks/layout control:
`dash.Dash`, `dcc.Graph`, `@callback(Output(...), Input(...))`; use
`flask-caching` for query caching. Same rules on secrets and parameterised SQL.
