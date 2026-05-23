# Stock Portfolio Tracker (Python)

This repository is now a Python-only portfolio tracker with a Tkinter desktop UI.

## Files

- `portfolio_tracker.py` — main portfolio tracker GUI script
- `positions.json` — saved positions file created by the app

## How to run

```bash
python portfolio_tracker.py
```

## Description

The Python script includes:

- `Position` dataclass for stocks
- portfolio summary with market value, cost basis, and profit/loss
- holdings table with current price and position value
- allocation panel with scrolling support
- live price fetch button with Yahoo and Nasdaq fallbacks
