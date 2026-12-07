"""Everything a page needs, computed once per run from the bundle and the sidebar filters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from dashboard.filters import Filters, apply_filters, filter_by_products
from dashboard.freshness import Freshness, describe_freshness
from dashboard.loaders import DataBundle


@dataclass(frozen=True)
class View:
    bundle: DataBundle
    filters: Filters
    latest: pd.DataFrame  # filtered
    history: pd.DataFrame  # rows for the products in view
    changes: pd.DataFrame  # latest-run changes for the products in view
    freshness: Freshness

    @property
    def mode(self) -> str:
        return self.bundle.mode

    @property
    def is_books(self) -> bool:
        """The books sandbox: real but static, so empty movement needs explaining."""
        return self.bundle.mode == "books"

    @property
    def is_fallback(self) -> bool:
        return self.bundle.source == "fallback"

    @property
    def report(self) -> dict[str, Any]:
        return self.bundle.report

    @property
    def is_filtered(self) -> bool:
        return self.filters != Filters()


def build_view(
    bundle: DataBundle, filters: Filters, now: pd.Timestamp, stale_after_hours: float
) -> View:
    latest = apply_filters(bundle.latest, filters)
    if filters == Filters():
        # No filter: keep everything, including REMOVED products that aren't in latest.
        history, changes = bundle.history, bundle.changes
    else:
        ids = latest["product_id"]
        history = filter_by_products(bundle.history, ids)
        changes = filter_by_products(bundle.changes, ids)
    freshness = describe_freshness(
        bundle.latest, now, bundle.mode, bundle.source, stale_after_hours
    )
    return View(bundle, filters, latest, history, changes, freshness)
