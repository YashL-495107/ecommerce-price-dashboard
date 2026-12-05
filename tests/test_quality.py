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


def test_run_history_prefers_run_log(report, history) -> None:
    log = pd.DataFrame(
        {
            "run_date": pd.to_datetime(["2026-12-01", "2026-12-02"]),
            "status": ["PASS", "FAIL"],
            "rows_clean": [300, 0],
        }
    )
    rh = q.run_history(report, history, log)
    assert rh.source == "run_log"
    assert rh.runs["status"].tolist() == ["PASS", "FAIL"]
    assert rh.runs["rows"].tolist() == [300, 0]
