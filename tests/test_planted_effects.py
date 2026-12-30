"""The simulation has known effects built in. The analysis must find them again.

This is the advantage of simulated data: with real data nobody could say whether the analysis
is right. The true values are the constants in `simulate/harvest.py`.
"""

from __future__ import annotations

import numpy as np
import pytest
import statsmodels.formula.api as smf


@pytest.fixture(scope="module")
def batches(warehouse):
    frame = warehouse.execute(
        """
        select acidity_pct as acidity, hours_to_press as hours, malaxing_temp_c::double as temp,
               oil_yield_pct as oil_yield, polyphenols_mg_kg as polyphenols, variety, crop_year,
               date_diff('day',
                   make_date((year(pressed_date) - if(month(pressed_date) < 9, 1, 0))::int, 10, 10),
                   pressed_date) / 102.0 as progress
        from marts.fct_batches
        where acidity_pct is not null and hours_to_press is not null
        """
    ).df()
    frame["progress"] = np.clip(frame.progress, 0, 1)
    return frame


def test_waiting_raises_acidity(batches):
    fit = smf.ols("acidity ~ hours + I(hours**2) + progress + C(variety) + C(crop_year)", batches).fit()
    per_hour_after_a_day = fit.params["hours"] + 2 * 24 * fit.params["I(hours ** 2)"]
    assert per_hour_after_a_day == pytest.approx(0.0065 + 2 * 24 * 0.00013, rel=0.2)


def test_a_warmer_paste_gives_more_oil(batches):
    fit = smf.ols("oil_yield ~ temp + progress + C(variety) + C(crop_year)", batches).fit()
    assert fit.params["temp"] == pytest.approx(0.22, abs=0.06)


def test_a_warmer_paste_costs_polyphenols(batches):
    fit = smf.ols("polyphenols ~ temp + hours + progress + C(variety) + C(crop_year)", batches).fit()
    assert fit.params["temp"] == pytest.approx(-14, abs=3)
