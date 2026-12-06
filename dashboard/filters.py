"""Sidebar filters (category, price range, stock status) as plain functions."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Filters:
    """Empty tuples / None mean "no filter on this field"."""

    categories: tuple[str, ...] = ()
    price_min: float | None = None
    price_max: float | None = None
    statuses: tuple[str, ...] = ()


@dataclass(frozen=True)
class FilterOptions:
    categories: list[str]
    statuses: list[str]
    price_floor: float
    price_ceil: float


def filter_options(latest: pd.DataFrame) -> FilterOptions:
    prices = latest["price"].dropna()
    floor = math.floor(prices.min()) if not prices.empty else 0.0
    ceil = math.ceil(prices.max()) if not prices.empty else 0.0
    return FilterOptions(
        categories=sorted(latest["category"].dropna().unique().tolist()),
        statuses=sorted(latest["stock_status"].dropna().unique().tolist()),
        price_floor=float(floor),
        price_ceil=float(ceil),
    )


def apply_filters(latest: pd.DataFrame, f: Filters) -> pd.DataFrame:
    mask = pd.Series(True, index=latest.index)
    if f.categories:
        mask &= latest["category"].isin(f.categories)
    if f.statuses:
        mask &= latest["stock_status"].isin(f.statuses)
    # A product with no price can't be in a price range, so it drops out only when a range is set.
    if f.price_min is not None:
        mask &= latest["price"] >= f.price_min
    if f.price_max is not None:
        mask &= latest["price"] <= f.price_max
    return latest[mask.fillna(False)].reset_index(drop=True)


def filter_by_products(df: pd.DataFrame, product_ids: Iterable[str]) -> pd.DataFrame:
    """Keep rows for the products currently in view (used for history and changes)."""
    return df[df["product_id"].isin(set(product_ids))].reset_index(drop=True)
