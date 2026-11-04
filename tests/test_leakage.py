"""Date-leakage, sealed-window and point-in-time tests."""
import numpy as np
import pandas as pd
import pytest

from causal_rag.config import NY, SealedWindowError, assert_not_sealed, truncate_sealed, window_months
from causal_rag.data.pit import LeakageError, PITPanel
from causal_rag.validation.paths import Validator
from conftest import event_data, make_world, month_end_cutoffs


def test_protected_window_is_sealed():
    with pytest.raises(SealedWindowError):
        window_months("protected_test")
    with pytest.raises(SealedWindowError):
        assert_not_sealed("2023-01-03")
    with pytest.raises(SealedWindowError):
        assert_not_sealed(pd.Timestamp("2023-01-01 00:00", tz=NY))
    assert_not_sealed(pd.Timestamp("2022-12-30 20:00", tz=NY))
    df = pd.DataFrame({"date": pd.to_datetime(["2022-12-30", "2023-01-03"])})
    assert list(truncate_sealed(df)["date"]) == [pd.Timestamp("2022-12-30")]


def test_windows_match_protocol():
    dev = window_months("development")
    assert dev[0] == "2019-03" and dev[-1] == "2022-12" and len(dev) == 46
    tr = window_months("training")
    assert tr[0] == "2015-02" and tr[-1] == "2019-02"


def test_panel_rejects_sealed_rows():
    f = pd.DataFrame({"date": pd.to_datetime(["2022-12-30", "2023-01-03"]), "value": [1.0, 2.0],
                      "available_at": pd.to_datetime(["2022-12-30 16:00", "2023-01-03 16:00"]).tz_localize(NY)})
    p = PITPanel.from_series({"X": f})          # from_series truncates before building
    assert p.values.index.max() < pd.Timestamp("2023-01-01")
    with pytest.raises(LeakageError):
        PITPanel(pd.DataFrame({"X": [1.0]}, index=pd.to_datetime(["2023-01-03"])),
                 pd.DataFrame({"X": [pd.Timestamp("2023-01-03 16:00", tz=NY)]}, index=pd.to_datetime(["2023-01-03"])))


def test_view_hides_values_not_yet_public():
    panel, _, _ = make_world()
    c = pd.Timestamp("2019-06-14 20:00", tz=NY)
    v = panel.view(c)
    # H.15-style yields for 2019-06-14 are public only the next business day at 18:00
    assert np.isnan(v.at[pd.Timestamp("2019-06-14"), "UST10Y"])
    assert np.isfinite(v.at[pd.Timestamp("2019-06-13"), "UST10Y"])
    assert np.isfinite(v.at[pd.Timestamp("2019-06-14"), "SPY"])   # close at 16:00 is before the 20:00 cutoff
    assert v.loc[v.index > pd.Timestamp("2019-06-14")].isna().all().all()
    with pytest.raises(LeakageError):
        panel.require("UST10Y", [pd.Timestamp("2019-06-14")], c)


def test_event_rows_complete_only_after_all_inputs_public(world_effect):
    s = world_effect.event_sample(["cpi"], "treatment", "UST10Y", (0, 0))
    # yields need next-business-day availability, so every row completes after its event day
    assert (s["complete_at"] > (pd.to_datetime(s["event_day"]).dt.tz_localize(NY) + pd.Timedelta(hours=20))).all()
    c = pd.Timestamp("2020-06-30 20:00", tz=NY)
    at = world_effect.event_sample(["cpi"], "treatment", "UST10Y", (0, 0), cutoff=c)
    assert (at["complete_at"] <= c).all() and len(at) < len(s)
    long = world_effect.event_sample(["cpi"], "treatment", "IEF", (0, 21), cutoff=c)
    assert (pd.to_datetime(long["event_day"]) < c.tz_localize(None) - pd.Timedelta(days=21)).all()


def test_estimates_unaffected_by_post_cutoff_data(mechanisms, criteria):
    """Overwrite every value after the cutoff with noise: every estimate at the cutoff must be identical."""
    ed = event_data()
    cut = pd.Timestamp("2020-12-31 20:00", tz=NY)
    cutoffs = [c for c in month_end_cutoffs() if c <= cut]
    a = Validator(ed, mechanisms["mechanisms"], criteria, cutoffs).run(cut)
    ed2 = event_data()
    rng = np.random.default_rng(0)
    late = ed2.panel.values.index > cut.tz_localize(None).normalize() - pd.Timedelta(days=0)
    ed2.panel.values.loc[late] = rng.normal(50, 20, ed2.panel.values.loc[late].shape)
    ed2.events.loc[ed2.events["release_date"] > cut.tz_localize(None), "z"] = rng.normal(0, 5, int((ed2.events["release_date"] > cut.tz_localize(None)).sum()))
    ed2.__post_init__()
    b = Validator(ed2, mechanisms["mechanisms"], criteria, cutoffs).run(cut)
    for m in a["mechanisms"]:
        for k, t in a["mechanisms"][m]["tests"].items():
            u = b["mechanisms"][m]["tests"][k]
            assert t.get("testable") == u.get("testable")
            if t.get("testable"):
                assert t["primary"]["beta"] == pytest.approx(u["primary"]["beta"], abs=1e-12), k
                assert t["primary"]["n"] == u["primary"]["n"]
                assert t["classification"] == u["classification"]


def test_walkforward_uses_only_earlier_cutoffs(world_effect, mechanisms, criteria):
    cut = pd.Timestamp("2019-12-31 20:00", tz=NY)
    v = Validator(world_effect, mechanisms["mechanisms"], criteria, month_end_cutoffs())
    r = v.run(cut)
    wf = r["mechanisms"]["M1"]["tests"]["M1.E1"]["walkforward"]
    assert wf and all(pd.Timestamp(w["cutoff"]) <= cut.tz_localize(None) for w in wf)
