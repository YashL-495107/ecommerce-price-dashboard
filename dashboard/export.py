"""CSV export that Excel opens cleanly."""

from __future__ import annotations

import pandas as pd


def to_excel_csv(df: pd.DataFrame) -> bytes:
    """UTF-8 with BOM: without the BOM, Excel on Windows misreads characters like £."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            if col == "run_date":
                out[col] = out[col].dt.strftime("%Y-%m-%d")
            else:
                out[col] = out[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out.to_csv(index=False).encode("utf-8-sig")


def export_filename(mode: str, run_date: pd.Timestamp | None) -> str:
    date = run_date.strftime("%Y-%m-%d") if run_date is not None and pd.notna(run_date) else "na"
    if mode == "fuel":
        return f"fuel_prices_{date}.csv"
    suffix = "_SIMULATED" if mode == "simulated" else ""
    return f"products_{date}{suffix}.csv"
