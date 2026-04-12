# NEX Finance

NEX Finance is a local Streamlit app for lightweight financial planning.

## What it does
- Capture team cost allocations across product lines
- Input revenue per product line
- Compute dashboard metrics (Revenue, Cost, Raw PnL, Incentive)
- Track OKRs and preview OKR-adjusted incentives
- Run scenario planning by changing incentive rate

## Tech stack
- Python 3.10+
- Streamlit
- pandas

## Quick start
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Data files
Stored locally in `data/`:
- `cost_items.json`
- `pnl.json`
- `okr.json`
- `config.json`

## Testing
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Notes
- Designed for local/private usage.
- Save operations now validate input constraints before writing.
