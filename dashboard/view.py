"""Everything a page needs, computed once per run from the bundle and the sidebar filters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from dashboard.config import ModeSettings
from dashboard.filters import Filters, apply_filters, filter_by_products
from dashboard.formatting import fmt_money, fmt_pct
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
    settings: ModeSettings

    @property
    def mode(self) -> str:
        return self.bundle.mode

    @property
    def is_books(self) -> bool:
        """The books sandbox: real but static, so empty movement needs explaining."""
        return self.bundle.mode == "books"

    @property
    def kind(self) -> str:
        return self.bundle.kind

    @property
    def is_fuel(self) -> bool:
        return self.bundle.kind == "fuel"

    @property
    def noun(self) -> str:
        """What one row is, for captions."""
        return "station prices" if self.is_fuel else "products"

    @property
    def unit(self) -> str:
        """Price unit suffix: fuel is priced per litre."""
        return "/L" if self.is_fuel else ""

    @property
    def symbol(self) -> str:
        return self.settings.currency_symbol

    def money(self, value: float | None) -> str:
        return fmt_money(value, self.settings.currency_symbol, self.settings.price_decimals)

    def price(self, value: float | None) -> str:
        """Money with the unit, e.g. "€1.679/L"; "–" when missing."""
        text = self.money(value)
        return text if text == "–" else text + self.unit

    def pct(self, value: float | None, signed: bool = False) -> str:
        return fmt_pct(value, signed, self.settings.pct_decimals)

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
    bundle: DataBundle, filters: Filters, now: pd.Timestamp, settings: ModeSettings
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
        bundle.latest,
        now,
        bundle.mode,
        bundle.source,
        stale_after_hours=settings.stale_after_hours,
        stale_after_days=settings.stale_after_days,
        kind=bundle.kind,
    )
    return View(bundle, filters, latest, history, changes, freshness, settings)
