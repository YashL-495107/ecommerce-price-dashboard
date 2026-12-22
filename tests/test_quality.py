import pandas as pd

from dashboard import quality as q


def test_summary(report) -> None:
    s = q.quality_summary(report)
    assert (s.rows_scraped, s.rows_clean, s.rows_dropped) == (4, 3, 1)
    assert (s.checks_passed, s.checks_total) == (1, 2)
    assert s.status == "PASS"


def test_summary_tolerates_odd_values() -> None:
    s = q.quality_summary({"status": "fail", "rows_scraped": None, "checks": None})
    assert s.status == "FAIL" and s.rows_scraped == 0 and s.checks_total == 0


def test_counts_frame(report) -> None:
    df = q.counts_frame(report["dropped_by_reason"], "reason")
    assert df.to_dict("records") == [{"reason": "missing_price", "count": 1}]
    assert q.counts_frame({}, "reason").empty


def test_null_rates_flag_expected_empty_fields(report) -> None:
    df = q.null_rate_frame(report).set_index("field")
    assert df.loc["brand", "null_pct"] == 100.0
    assert bool(df.loc["brand", "expected_empty"])
    assert not bool(df.loc["title", "expected_empty"])
    assert q.unexpected_nulls(df.reset_index()).empty


def test_checks_table(report) -> None:
    assert q.checks_table(report)["result"].tolist() == ["PASS", "FAIL"]
    assert list(q.checks_table({}).columns) == ["check", "result", "message"]


def test_run_history_from_history(report, history) -> None:
    rh = q.run_history(report, history, None)
    assert rh.source == "history"
    assert rh.runs["status"].tolist() == ["PASS"] * 3
    assert rh.runs["rows"].tolist() == [2, 3, 3]


def test_run_history_adds_latest_fail(report, history) -> None:
    fail = dict(report, status="FAIL", run_date="2026-12-04", rows_clean=0)
    rh = q.run_history(fail, history, None)
    assert rh.runs["status"].tolist() == ["PASS", "PASS", "PASS", "FAIL"]


def run_log_frame() -> pd.DataFrame:
    """Shaped like sample 1's run_log.csv (subset of its 18 columns)."""
    return pd.DataFrame(
        {
            "run_date": pd.to_datetime(["2026-12-02", "2026-12-01", "2026-12-02"]),
            "status": ["FAIL", "PASS", "PASS"],
            "rows_scraped": [120, 300, 300],
            "rows_clean": [100, 300, 300],
            "PRICE_CHANGE": [180, 0, 0],  # rejected run: must not be used
            "failed_checks": ["row_count", None, None],
            "started_at": ["2026-12-02T06:17:00Z", "2026-12-01T06:17:00Z", "2026-12-02T09:00:00Z"],
            "error_message": ["crash: timeout", "", "stale text on a PASS row"],
        }
    )


def test_run_history_prefers_run_log(report, history) -> None:
    rh = q.run_history(report, history, run_log_frame())
    assert rh.source == "run_log"
    assert rh.note == "From the pipeline's run log (every run, including failures)."
    assert rh.runs["status"].tolist() == ["PASS", "FAIL", "PASS"]  # by date, then start time
    assert rh.runs["rows"].tolist() == [300, 100, 300]
    assert rh.runs["run_label"].tolist() == [
        "2026-12-01 06:17", "2026-12-02 06:17", "2026-12-02 09:00",
    ]  # fmt: skip
    assert rh.runs["error_message"].tolist() == ["", "crash: timeout", ""]
    assert rh.runs["failed_checks"].tolist() == ["", "row_count", ""]
    assert "PRICE_CHANGE" not in rh.runs.columns


def test_run_labels_unique_without_start_time(report, history) -> None:
    log = run_log_frame().drop(columns=["started_at"])
    labels = q.run_history(report, history, log).runs["run_label"]
    assert labels.is_unique


def test_simulated_run_log_note(report, history) -> None:
    rh = q.run_history(report, history, run_log_frame(), mode="simulated")
    assert rh.note.startswith("From the simulated run log")


def test_history_notes_without_run_log(report, history) -> None:
    rh = q.run_history(report, history, None, mode="simulated")
    assert "run log" not in rh.note.lower()
    books = q.run_history(report, history, None, mode="books")
    assert "run log" not in books.note.lower()  # no promise about a file that now exists


# ---------- retried days (append-only run log) ----------


def _log(rows: list[tuple[str, str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_date": pd.to_datetime([r[0] for r in rows]),
            "status": [r[1] for r in rows],
            "failed_checks": [r[2] for r in rows],
            "started_at": [r[3] for r in rows],
            "rows_clean": [100] * len(rows),
            "error_message": ["source_fresh: 4.4% of prices updated" if r[1] != "PASS" else ""
                              for r in rows],
        }
    )  # fmt: skip


def test_a_skip_retried_and_passed_is_resolved() -> None:
    log = _log(
        [
            ("2026-12-19", "PASS", "", "2026-12-20T07:00:00Z"),
            ("2026-12-20", "SKIPPED", "source_fresh", "2026-12-21T15:07:41Z"),
            ("2026-12-20", "PASS", "", "2026-12-22T07:18:20Z"),
        ]
    )
    runs = q.run_history({}, pd.DataFrame(), log, mode="fuel", kind="fuel").runs
    skipped = runs[runs["status"] == "SKIPPED"].iloc[0]
    assert bool(skipped["resolved"]) and skipped["resolved_on"] == "2026-12-22"
    assert q.resolved_text(next(runs[runs["status"] == "SKIPPED"].itertuples())) == (
        "2026-12-20: skipped on first try (source_fresh), re-processed and passed on 2026-12-22."
    )
    assert len(runs) == 3  # the log is shown as written: nothing dropped or rewritten
    assert skipped["error_message"].startswith("source_fresh")


def test_unresolved_skips_and_fails_stay_unresolved() -> None:
    log = _log(
        [
            ("2026-12-19", "FAIL", "row_count", "2026-12-20T07:00:00Z"),
            ("2026-12-20", "PASS", "", "2026-12-21T07:00:00Z"),  # a different date
            ("2026-12-21", "PASS", "", "2026-12-22T07:00:00Z"),
            ("2026-12-21", "SKIPPED", "source_fresh", "2026-12-22T09:00:00Z"),  # PASS was earlier
        ]
    )
    runs = q.mark_resolved(q._from_run_log(log))
    assert not runs.loc[runs["status"] != "PASS", "resolved"].any()
    assert (runs.loc[runs["status"] != "PASS", "resolved_on"] == "").all()


def test_second_failed_try_is_numbered() -> None:
    log = _log(
        [
            ("2026-12-20", "FAIL", "price_validity", "2026-12-21T07:00:00Z"),
            ("2026-12-20", "FAIL", "price_validity", "2026-12-21T09:00:00Z"),
            ("2026-12-20", "PASS", "", "2026-12-22T07:00:00Z"),
        ]
    )
    runs = q.mark_resolved(q._from_run_log(log))
    texts = [q.resolved_text(r) for r in runs[runs["status"] == "FAIL"].itertuples()]
    assert texts == [
        "2026-12-20: failed on first try (price_validity), re-processed and passed on 2026-12-22.",
        "2026-12-20: failed on try 2 (price_validity), re-processed and passed on 2026-12-22.",
    ]
