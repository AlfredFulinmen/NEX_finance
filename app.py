import json
from pathlib import Path
import tempfile

import pandas as pd

try:
    import streamlit as st
except (
    ModuleNotFoundError
):  # allows running pure unit tests without streamlit installed

    class _StreamlitStub:
        def __getattr__(self, _name):
            raise RuntimeError(
                "streamlit is required to run the UI. Install requirements.txt"
            )

    st = _StreamlitStub()

PRODUCT_LINES = [
    "1a",
    "1b",
    "2a",
    "2b",
    "3a",
    "3b",
    "4",
    "5a",
    "5b",
    "6a",
    "6b",
    "6c",
    "6d",
    "6e",
]
DATA_DIR = Path(__file__).parent / "data"
COST_PATH = DATA_DIR / "cost_items.json"
PNL_PATH = DATA_DIR / "pnl.json"
OKR_PATH = DATA_DIR / "okr.json"
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULT_COST_ITEMS = [
    {
        "id": "team_alpha",
        "department": "Liquidity",
        "team": "Alpha",
        "total_cost": 100000,
        "1a": 0.2,
        "1b": 0.3,
        "2a": 0.1,
        "2b": 0.1,
        "3a": 0.1,
        "3b": 0.1,
        "4": 0.05,
        "5a": 0.05,
        "5b": 0.0,
        "6a": 0.0,
        "6b": 0.0,
        "6c": 0.0,
        "6d": 0.0,
        "6e": 0.0,
    }
]

DEFAULT_PNL = {line: {"revenue": 0} for line in PRODUCT_LINES}
DEFAULT_OKRS = [
    {"team": "Alpha", "objective": "Grow A-FUND", "progress": 0.6, "notes": ""}
]
DEFAULT_CONFIG = {"incentive_rate": 0.2}


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as tmp:
        json.dump(payload, tmp, indent=2)
        tmp.flush()
        temp_name = tmp.name
    Path(temp_name).replace(path)


def ensure_data_files():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not COST_PATH.exists():
        save_json(COST_PATH, DEFAULT_COST_ITEMS)
    if not PNL_PATH.exists():
        save_json(PNL_PATH, DEFAULT_PNL)
    if not OKR_PATH.exists():
        save_json(OKR_PATH, DEFAULT_OKRS)
    if not CONFIG_PATH.exists():
        save_json(CONFIG_PATH, DEFAULT_CONFIG)


def normalize_cost_items(records):
    normalized = []
    for raw in records:
        row = {
            "id": str(raw.get("id", "")),
            "department": str(raw.get("department", "")),
            "team": str(raw.get("team", "")),
            "total_cost": float(raw.get("total_cost", 0) or 0),
        }
        for line in PRODUCT_LINES:
            row[line] = float(raw.get(line, 0) or 0)
        normalized.append(row)
    return normalized


def normalize_okrs(records):
    normalized = []
    for raw in records:
        normalized.append(
            {
                "team": str(raw.get("team", "")),
                "objective": str(raw.get("objective", "")),
                "progress": float(raw.get("progress", 0) or 0),
                "notes": str(raw.get("notes", "")),
            }
        )
    return normalized


def cost_df():
    records = normalize_cost_items(load_json(COST_PATH, DEFAULT_COST_ITEMS))
    return pd.DataFrame(
        records, columns=["id", "department", "team", "total_cost", *PRODUCT_LINES]
    )


def pnl_df():
    raw = load_json(PNL_PATH, DEFAULT_PNL)
    rows = [
        {
            "product_line": line,
            "revenue": float(raw.get(line, {}).get("revenue", 0) or 0),
        }
        for line in PRODUCT_LINES
    ]
    return pd.DataFrame(rows)


def okr_df():
    records = normalize_okrs(load_json(OKR_PATH, DEFAULT_OKRS))
    return pd.DataFrame(records, columns=["team", "objective", "progress", "notes"])


def config():
    raw = load_json(CONFIG_PATH, DEFAULT_CONFIG)
    return {
        "incentive_rate": float(
            raw.get("incentive_rate", DEFAULT_CONFIG["incentive_rate"]) or 0
        )
    }


def prepare_cost_editor(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()
    for column in ["id", "department", "team"]:
        working[column] = working[column].fillna("").astype(str)
    numeric_columns = ["total_cost", *PRODUCT_LINES]
    for column in numeric_columns:
        working[column] = pd.to_numeric(working[column], errors="coerce").fillna(0.0)
    return working


def prepare_okr_editor(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()
    for column in ["team", "objective", "notes"]:
        working[column] = working[column].fillna("").astype(str)
    working["progress"] = pd.to_numeric(working["progress"], errors="coerce").fillna(
        0.0
    )
    return working


def validate_cost_allocations(df: pd.DataFrame):
    if df.empty:
        return []
    sums = df[PRODUCT_LINES].sum(axis=1)
    invalid = []
    for index, total in sums.items():
        if abs(total - 1.0) > 0.01:
            row_id = df.at[index, "id"] if "id" in df.columns else f"Row {index + 1}"
            invalid.append((index + 1, row_id, total))
    return invalid


def validate_okr_progress(df: pd.DataFrame):
    if df.empty:
        return []
    invalid = []
    for index, value in df["progress"].items():
        if value < 0 or value > 1:
            invalid.append((index + 1, df.at[index, "team"], value))
    return invalid


def save_cost_items(df: pd.DataFrame):
    cleaned = prepare_cost_editor(df)
    invalid_rows = validate_cost_allocations(cleaned)
    if invalid_rows:
        raise ValueError("Allocation sums must be 1.0 per row before saving.")
    save_json(COST_PATH, cleaned.to_dict(orient="records"))


def save_pnl(df: pd.DataFrame):
    working = df.copy()
    working["revenue"] = pd.to_numeric(working["revenue"], errors="coerce").fillna(0.0)
    payload = {
        row["product_line"]: {"revenue": float(row["revenue"])}
        for _, row in working.iterrows()
    }
    for line in PRODUCT_LINES:
        payload.setdefault(line, {"revenue": 0.0})
    save_json(PNL_PATH, payload)


def save_okrs(df: pd.DataFrame):
    cleaned = prepare_okr_editor(df)
    invalid_rows = validate_okr_progress(cleaned)
    if invalid_rows:
        raise ValueError("OKR progress must be between 0 and 1 before saving.")
    save_json(OKR_PATH, cleaned.to_dict(orient="records"))


def save_config_value(incentive_rate: float):
    save_json(CONFIG_PATH, {"incentive_rate": float(incentive_rate)})


def compute_dashboard(
    cost_items: pd.DataFrame, pnl: pd.DataFrame, incentive_rate: float
):
    total_cost_by_line = {
        line: (
            float((cost_items["total_cost"] * cost_items[line]).sum())
            if not cost_items.empty
            else 0.0
        )
        for line in PRODUCT_LINES
    }
    revenue_by_line = dict(zip(pnl["product_line"], pnl["revenue"]))

    rows = []
    for line in PRODUCT_LINES:
        revenue = float(revenue_by_line.get(line, 0.0))
        cost = total_cost_by_line[line]
        raw_pnl = revenue - cost
        incentive = max(0.0, raw_pnl * incentive_rate)
        rows.append(
            {
                "Line": line,
                "Revenue": revenue,
                "Cost": cost,
                "Raw PnL": raw_pnl,
                "Incentive": incentive,
            }
        )

    dashboard = pd.DataFrame(rows)
    totals = {
        "total_revenue": float(dashboard["Revenue"].sum()),
        "total_cost": float(dashboard["Cost"].sum()),
        "total_pnl": float(dashboard["Raw PnL"].sum()),
        "total_incentive": float(dashboard["Incentive"].sum()),
    }
    return dashboard, totals


def render_totals(totals):
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"{totals['total_revenue']:,.2f}")
    col2.metric("Total PnL", f"{totals['total_pnl']:,.2f}")
    col3.metric("Total Incentive", f"{totals['total_incentive']:,.2f}")


def render_okr_incentive_preview(okrs: pd.DataFrame):
    st.subheader("OKR Incentive Preview")
    if okrs.empty:
        st.info("Add OKR rows to preview OKR-adjusted team incentive.")
        return

    base_incentive = st.number_input(
        "Base incentive to test", min_value=0.0, value=10000.0, step=1000.0
    )
    preview = okrs.copy()
    preview["OKR-adjusted incentive"] = (
        preview["progress"].clip(lower=0, upper=1) * base_incentive
    )
    st.dataframe(preview, use_container_width=True, hide_index=True)


def page_cost_input():
    st.header("Cost Input")
    st.caption(
        "Edit cost items and allocation weights. Each row should sum to 1.0 across product lines."
    )

    edited = st.data_editor(
        prepare_cost_editor(cost_df()),
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "total_cost": st.column_config.NumberColumn(
                "total_cost", min_value=0.0, step=1000.0, format="%.2f"
            ),
            **{
                line: st.column_config.NumberColumn(
                    line, min_value=0.0, max_value=1.0, step=0.01, format="%.2f"
                )
                for line in PRODUCT_LINES
            },
        },
    )

    invalid_rows = validate_cost_allocations(edited)
    if invalid_rows:
        messages = [
            f"row {row_no} ({row_id}) = {total:.2f}"
            for row_no, row_id, total in invalid_rows
        ]
        st.warning("Allocation sums must be 1.0. Invalid rows: " + ", ".join(messages))
    else:
        st.success("All allocation rows are within tolerance.")

    if st.button("Save Cost Items", type="primary"):
        try:
            save_cost_items(edited)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success("Saved cost items to data/cost_items.json")


def page_pnl_input():
    st.header("PnL Input")
    st.caption(
        "Enter revenue by product line. Product lines are fixed so the app always has full coverage."
    )

    edited = st.data_editor(
        pnl_df(),
        num_rows="fixed",
        use_container_width=True,
        hide_index=True,
        disabled=["product_line"],
        column_config={
            "product_line": st.column_config.TextColumn("product_line"),
            "revenue": st.column_config.NumberColumn(
                "revenue", min_value=0.0, step=1000.0, format="%.2f"
            ),
        },
    )

    missing_lines = sorted(set(PRODUCT_LINES) - set(edited["product_line"]))
    if missing_lines:
        st.error("Missing product lines: " + ", ".join(missing_lines))
    else:
        st.success("All required product lines are present.")

    if st.button("Save PnL", type="primary"):
        save_pnl(edited)
        st.success("Saved PnL to data/pnl.json")


def page_dashboard():
    st.header("Dashboard")
    cfg = config()
    dashboard, totals = compute_dashboard(
        prepare_cost_editor(cost_df()), pnl_df(), cfg["incentive_rate"]
    )

    st.caption(f"Using saved incentive rate: {cfg['incentive_rate']:.0%}")
    st.dataframe(dashboard, use_container_width=True, hide_index=True)
    render_totals(totals)


def page_okr_tracking():
    st.header("OKR Tracking")
    st.caption("Track one simple objective per row and keep progress between 0 and 1.")

    edited = st.data_editor(
        prepare_okr_editor(okr_df()),
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "progress": st.column_config.NumberColumn(
                "progress", min_value=0.0, max_value=1.0, step=0.05, format="%.2f"
            )
        },
    )

    invalid_rows = validate_okr_progress(edited)
    if invalid_rows:
        messages = [
            f"row {row_no} ({team}) = {value:.2f}"
            for row_no, team, value in invalid_rows
        ]
        st.warning(
            "OKR progress should stay between 0 and 1. Invalid rows: "
            + ", ".join(messages)
        )
    else:
        st.success("All OKR progress values are within range.")

    if st.button("Save OKRs", type="primary"):
        try:
            save_okrs(edited)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success("Saved OKRs to data/okr.json")

    render_okr_incentive_preview(prepare_okr_editor(edited))


def page_scenario():
    st.header("Scenario")
    current_rate = config()["incentive_rate"]
    rate_pct = st.slider(
        "Incentive rate",
        min_value=0,
        max_value=50,
        value=int(round(current_rate * 100)),
        step=1,
        format="%d%%",
    )
    rate = rate_pct / 100.0

    dashboard, totals = compute_dashboard(
        prepare_cost_editor(cost_df()), pnl_df(), rate
    )
    st.dataframe(dashboard, use_container_width=True, hide_index=True)
    render_totals(totals)
    render_okr_incentive_preview(prepare_okr_editor(okr_df()))

    if st.button("Save Scenario Rate", type="primary"):
        save_config_value(rate)
        st.success("Saved scenario rate to data/config.json")


def main():
    st.set_page_config(page_title="Amber Budget OS v1", layout="wide")
    ensure_data_files()

    st.title("Amber Budget OS v1")
    st.caption(
        "Local financial planning for costs, product-line PnL, incentives, and OKR tracking."
    )

    page = st.sidebar.radio(
        "Navigate",
        ["Cost Input", "PnL Input", "Dashboard", "OKR Tracking", "Scenario"],
    )

    if page == "Cost Input":
        page_cost_input()
    elif page == "PnL Input":
        page_pnl_input()
    elif page == "Dashboard":
        page_dashboard()
    elif page == "OKR Tracking":
        page_okr_tracking()
    else:
        page_scenario()


if __name__ == "__main__":
    main()
