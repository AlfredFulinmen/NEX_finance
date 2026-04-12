import json
from pathlib import Path
import sys

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app


def test_validate_cost_allocations_flags_invalid_rows():
    df = pd.DataFrame(
        [
            {
                "id": "row1",
                "department": "Liquidity",
                "team": "Alpha",
                "total_cost": 1000,
                **{line: 0.0 for line in app.PRODUCT_LINES},
            }
        ]
    )
    df.at[0, "1a"] = 0.3
    df.at[0, "1b"] = 0.3

    invalid = app.validate_cost_allocations(df)
    assert len(invalid) == 1


def test_save_cost_items_rejects_invalid_allocations(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "COST_PATH", tmp_path / "cost_items.json")
    df = pd.DataFrame(
        [
            {
                "id": "bad",
                "department": "Liquidity",
                "team": "Alpha",
                "total_cost": 1000,
                **{line: 0.0 for line in app.PRODUCT_LINES},
            }
        ]
    )
    df.at[0, "1a"] = 0.4

    with pytest.raises(ValueError):
        app.save_cost_items(df)


def test_load_json_falls_back_on_invalid_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"oops":')
    default = {"ok": True}
    assert app.load_json(bad, default) == default


def test_compute_dashboard_totals():
    cost_items = pd.DataFrame(
        [
            {
                "id": "t1",
                "department": "Liquidity",
                "team": "Alpha",
                "total_cost": 100.0,
                **{line: 0.0 for line in app.PRODUCT_LINES},
            }
        ]
    )
    cost_items.at[0, "1a"] = 1.0

    pnl = pd.DataFrame(
        [{"product_line": line, "revenue": 0.0} for line in app.PRODUCT_LINES]
    )
    pnl.loc[pnl["product_line"] == "1a", "revenue"] = 250.0

    dashboard, totals = app.compute_dashboard(cost_items, pnl, 0.2)

    row_1a = dashboard[dashboard["Line"] == "1a"].iloc[0]
    assert row_1a["Cost"] == 100.0
    assert row_1a["Revenue"] == 250.0
    assert row_1a["Raw PnL"] == 150.0
    assert row_1a["Incentive"] == 30.0

    assert totals["total_revenue"] == 250.0
    assert totals["total_cost"] == 100.0
    assert totals["total_pnl"] == 150.0
    assert totals["total_incentive"] == 30.0
