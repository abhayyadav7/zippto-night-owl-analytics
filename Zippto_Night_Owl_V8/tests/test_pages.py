import io, zipfile
from streamlit.testing.v1 import AppTest


def test_pages():
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(
            "orders.csv",
            "id,user,created_at,city,status\n1,a,2026-10-01T00:00:00,M,ok\n2,b,2026-10-02T12:00:00,K,ok",
        )
    at = AppTest.from_file("../workbench.py", default_timeout=30).run()
    at.file_uploader[0].set_value(
        ("data.zip", archive.getvalue(), "application/zip")
    ).run()
    at.sidebar.selectbox[0].set_value("Data Cleaning").run()
    for widget, value in zip(
        at.main.selectbox[1:], ["id", "user", "created_at", "city", "status"]
    ):
        widget.select(value)
    at.run()
    at.multiselect[0].select("ok")
    at.main.radio[0].set_value("IST")
    at.button[0].click().run()
    assert not at.error, [e.value for e in at.error]
    at.button[1].click().run()
    assert "clean" in at.session_state.tables
    for page in at.sidebar.selectbox[0].options:
        at.sidebar.selectbox[0].set_value(page).run()
        assert not at.exception and not at.error, (page, [e.value for e in at.error])
        if page == "SQL Analytics Studio":
            at.text_area[0].set_value("select count(*) as n from scope")
            next(b for b in at.button if b.label == "Run SQL").click().run()
            assert at.session_state.result[2].iloc[0, 0] == 2
            for field in at.text_input:
                field.set_value("Synthetic review")
            picker = next(
                field
                for field in at.main.selectbox
                if field.label.startswith("Also publish")
            )
            name = picker.options[0]
            picker.select(name).run()
            next(b for b in at.button if b.label == "Approve result").click().run()
            assert not at.error, [e.value for e in at.error]
            assert at.session_state.active[name]["sources"] == ["scope"]
            assert at.session_state.active[name]["value"] == "2"
        if page == "Profitability":
            at.text_area[0].set_value(
                "select oid,city as store,10 as revenue,2 as rider,1 as packaging from clean"
            )
            at.text_area[1].set_value(
                "select city as store,city,cast(ist as date) as date,period,3 as fixed from clean"
            )
            at.text_area[2].set_value("Synthetic test only")
            at.run()
            at.button[0].click().run()
            assert not at.error and "ledger" in at.session_state.tables, [
                e.value for e in at.error
            ]
        if page == "A/B Experiment":
            at.text_area[0].set_value(
                "select * from (values ('a','f'),('b','c')) as t(uid,arm)"
            )
            at.button[0].click().run()
            at.main.selectbox[0].select("f").run()
            assert not at.error and "assigned" in at.session_state.tables, [
                e.value for e in at.error
            ]
        if page == "Report Builder":
            at.checkbox[0].check().run()
            at.checkbox[1].check().run()
            assert len(at.get("download_button")) == 5 and not at.error
