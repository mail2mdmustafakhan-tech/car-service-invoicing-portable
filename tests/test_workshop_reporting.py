from datetime import date

from app import charts, reporting, repository as repo
from app.db import session


def add_invoice(conn, no, customer, vehicle, issued, total, due=None, currency="SAR", kind="tax", status="issued"):
    return conn.execute(
        """INSERT INTO invoices (invoice_no, customer_id, vehicle_id, issue_date, total_minor,
                                  due_date, currency_code, doc_type, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (no, customer, vehicle, issued, total, due, currency, kind, status),
    ).lastrowid


def test_reporting_keeps_prior_balances_and_pads_periods(conn):
    customer = repo.create_customer(conn, {"name": "Test", "category": "fleet"})
    bmw = repo.create_vehicle(conn, {"customer_id": customer, "plate_no": "A", "make": "BMW"})
    audi = repo.create_vehicle(conn, {"customer_id": customer, "plate_no": "B", "make": "Audi"})
    old = add_invoice(conn, "OLD", customer, bmw, "2024-02-11", 15000)
    add_invoice(conn, "JAN", customer, bmw, "2026-01-07", 5000)
    add_invoice(conn, "USD", customer, bmw, "2026-01-02", 80000, currency="USD")
    add_invoice(conn, "AUDI", customer, audi, "2026-01-08", 90000)
    add_invoice(conn, "DRAFT", customer, bmw, "2026-01-08", 99000, status="draft")
    conn.execute("INSERT INTO payments (invoice_id, paid_on, amount_minor) VALUES (?, '2026-02-02', 6000)", (old,))

    filters = {
        "period": "2026-02", "compare": "2026-01", "report_make": "BMW",
        "report_category": "fleet", "report_type": "tax", "report_currency": "SAR",
    }
    result = reporting.dashboard_report(conn, filters, date(2026, 2, 20))
    assert result["primary"]["outstanding"] == 14000
    assert result["primary"]["collected"] == 6000
    assert result["primary"]["invoiced"] == 0
    assert result["comparison"]["invoiced"] == 5000
    assert result["comparison"]["outstanding"] == 20000
    assert result["diff"]["outstanding"] == -6000
    assert len(result["trend"]) == 12
    yearly = reporting.dashboard_report(conn, {**filters, "view": "yearly"}, date(2026, 2, 20))
    assert yearly["primary"]["label"] == "2026"
    assert yearly["primary"]["invoiced"] == 5000
    assert yearly["primary"]["outstanding"] == 14000
    assert len(yearly["trend"]) == 5


def test_inactivity_requires_a_visit_older_than_six_calendar_months(conn):
    customers = [repo.create_customer(conn, {"name": "Customer " + str(n)}) for n in range(4)]
    add_invoice(conn, "OLD", customers[0], None, "2026-05-29", 100)
    add_invoice(conn, "BOUNDARY", customers[1], None, "2026-05-30", 100)
    add_invoice(conn, "INSPECTED", customers[2], None, "2026-05-20", 100)
    conn.execute(
        """INSERT INTO inspections (inspection_no,customer_id,inspected_on,status)
           VALUES ('IN1',?,'2026-10-01','checked')""", (customers[2],)
    )
    ids = [n["source_id"] for n in reporting.notifications(conn, date(2026, 11, 30)) if n["kind"] == "inactive"]
    assert ids == [customers[0]]
    assert reporting.shift_month(date(2026, 8, 31), -6) == date(2026, 2, 28)
    assert [n["source_id"] for n in reporting.notifications(conn, date(2026, 12, 1)) if n["kind"] == "inactive"] == customers[:2]


def test_payment_aging_and_notification_read_state(shop, web_db):
    today = date.today()
    older = reporting.shift_month(today, -7).isoformat()
    due = reporting.shift_month(today, -2).isoformat()
    with session(web_db) as conn:
        invoice = add_invoice(conn, "AGING-1", 1, 1, older, 12000, due)
        add_invoice(conn, "UNDATED", 1, 1, older, 3000)
        conn.execute("INSERT INTO payments (invoice_id, paid_on, amount_minor) VALUES (?, ?, 2000)", (invoice, older))
        conn.commit()

    center = shop.get("/notifications")
    assert center.status_code == 200 and "Customer away over 6 months" in center.text and "AGING-1" in center.text
    marked = shop.post("/notifications/read", data={"kind":"unpaid", "subject":invoice, "event":due, "read":1})
    assert marked.status_code == 200 and "AGING-1" not in marked.text
    assert "AGING-1" in shop.get("/notifications?show=read").text
    assert "AGING-1" in shop.get("/receivables").text
    csv = shop.get("/receivables/export.csv?q=AGING")
    assert csv.status_code == 200 and "AGING-1" in csv.text and "100.00" in csv.text and "UNDATED" not in csv.text
    report = shop.get("/dashboard/report?report_make=Toyota")
    assert report.status_code == 200 and "data-report-period" in report.text


def test_near_expiry_and_repair_alerts_clear_when_work_advances(conn):
    customer = repo.create_customer(conn, {"name": "Customer"})
    conn.executemany(
        """INSERT INTO estimates (estimate_no, customer_id, issue_date, valid_until, status)
           VALUES (?, ?, '2026-06-01', ?, ?)""",
        [("SOON", customer, "2026-06-27", "sent"), ("LATER", customer, "2026-06-28", "sent"),
         ("DRAFT", customer, "2026-06-21", "draft")],
    )
    conn.executemany(
        """INSERT INTO repair_orders (contract_no, customer_id, date_in, expected_date_out, status)
           VALUES (?, ?, '2026-06-10', ?, ?)""",
        [("LATE", customer, "2026-06-19", "open"), ("READY", customer, "2026-06-19", "completed")],
    )
    now = date(2026, 6, 20)
    assert {(row["kind"], row["reference"]) for row in reporting.notifications(conn, now)} == {
        ("estimate", "SOON"), ("repair", "LATE"), ("ready", "READY")
    }
    conn.execute("UPDATE estimates SET status='approved' WHERE estimate_no='SOON'")
    conn.execute("UPDATE repair_orders SET status='cancelled' WHERE contract_no='LATE'")
    assert [row["reference"] for row in reporting.notifications(conn, now)] == ["READY"]


def test_column_chart_axes_and_dashboard_order(shop):
    for peak in (0, 1, 1527, 9384000):
        ticks = charts.column_axis([peak])
        assert ticks[-1] == 0
        assert ticks[0] >= peak and ticks[0] > 0
        assert len({a - b for a, b in zip(ticks, ticks[1:])}) == 1

    page = shop.get("/").text
    assert page.index('id="analytics"') < page.index('id="dashboard-reports"')
    fragment = shop.get("/dashboard/report").text
    assert fragment.count('class="report-column-axis"') == 3
    assert fragment.count('data-report-period=') == 36
    assert "period-track" not in fragment
