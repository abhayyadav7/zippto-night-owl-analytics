import numpy as np
from streamlit.testing.v1 import AppTest
from src.experience import simulate, store_chart, pilot_table, read, surface


def test_scenario_reconciles_all_costs():
    b = read("break_even")
    for area in b.area.unique():
        r, fixed, rider, x, y, z = simulate(area)
        assert abs(fixed - 2300) < 0.01
        assert abs(rider - 58) < 0.01
        assert (
            abs(
                r.variable_per_order * r.actual_per_night
                - fixed
                - r.period_cm / r.store_nights
            )
            < 0.001
        )
        assert (np.diff(z, axis=1) > 0).all() and (np.diff(z, axis=0) < 0).all()
        for rate in [-10, 0, 10]:
            v = b[(b.area == area) & np.isclose(b.rider_change, rate / 100)].iloc[0]
            assert (
                abs(
                    (r.variable_per_order - rider * rate / 100) * v.actual_per_night
                    - fixed
                    - v.period_cm / v.store_nights
                )
                < 0.01
            )
    assert len(x) == 71 and len(y) == 21


def test_two_views_agree():
    r, f, c, x, y, z = simulate("All")
    assert z[10, 37] < 0 < z[10, 38]
    assert np.allclose(simulate("All", 5)[-1] - z, 5 * x)
    for mode in [True, False]:
        fig = surface(x, y, z, 48, 0, z[10, 38], mode)
        assert np.allclose(fig.data[0].z, z)
        assert fig.data[0].type == ("surface" if mode else "contour")
    d = read("store_hour").query("band=='Night'")
    assert np.allclose(store_chart(d, True).data[0].z, d.unit_cm)
    assert np.isclose(np.nansum(store_chart(d, False).data[0].z), d.unit_cm.sum())


def test_store_rank():
    d = pilot_table()
    assert len(d) == 16 and d.store_id.is_unique
    assert np.isclose(d.period_cm.sum(), read("band").iloc[1].cm)
    assert np.isclose(d.share_of_loss_pct.sum(), 100)
    assert (d.period_cm > 0).sum() == 1


def test_v8_ui():
    a = AppTest.from_file("../app.py", default_timeout=60).run()
    next(b for b in a.button if b.label == "Night only").click().run()
    assert not a.exception and a.metric[0].value == "29,343"
    next(b for b in a.button if b.label == "Reset filters").click().run()
    assert not a.exception and a.metric[0].value == "173,726"
    for page, choice in [
        ("Decision lab", "3D surface"),
        ("Store explorer", "3D bubbles"),
    ]:
        a.sidebar.radio[0].set_value(page).run()
        assert not a.exception
        next(w for w in a.radio if w.label == "Visualization").set_value(choice).run()
        assert not a.exception
    a.sidebar.radio[0].set_value("Evidence").run()
    assert len(a.code) == 1 and not a.exception


def test_projection_reconciles_to_history():
    from src.experience import projection

    for city in read("city").city.unique():
        before, f = projection(city)
        assert len(before) == 8 and len(f) == 4
        assert before.wk.max() < f.week.min()
        assert (f.cm_lower <= f.cm_orders).all() and (f.cm_orders <= f.cm_upper).all()
        assert np.isclose(
            f.break_even_orders.iloc[0],
            before.orders.sum() / len(before)
            - before.cm.sum() / len(before) / simulate(city)[0].variable_per_order,
        )
