from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app import repository as repo
from app.db import session


def test_inactivity_uses_latest_real_visit(shop, web_db):
    old = (date.today() - timedelta(days=180)).isoformat()
    recent = (date.today() - timedelta(days=7)).isoformat()
    for name in ("Recent Driver", "No Visit Driver", "Draft Driver", "Former Driver"):
        shop.post("/customers/new", data={"name": name, "phone": "0551234567"})
    shop.post("/customers/new", data={"name": "No Phone Driver"})

    with session(web_db) as conn:
        for customer_id in (1, 2, 5, 6):
            repo.create_invoice(conn, {
                "customer_id": customer_id, "issue_date": old, "status": "issued",
            }, [])
        for status in ("draft", "void"):
            repo.create_invoice(conn, {
                "customer_id": 1, "issue_date": recent, "status": status,
            }, [])
        repo.create_invoice(conn, {
            "customer_id": 4, "issue_date": old, "status": "draft",
        }, [])
        conn.executemany(
            "INSERT INTO repair_orders (contract_no, customer_id, date_in, status) VALUES (?, ?, ?, ?)",
            [("R-1", 1, recent, "cancelled"), ("R-2", 2, recent, "completed")],
        )
        conn.execute("UPDATE customers SET is_active = 0 WHERE id = 5")
        conn.commit()

    reminders = shop.get("/settings/whatsapp?audience=overdue")
    assert reminders.status_code == 200
    reminder_table = reminders.text.partition("<tbody>")[2].partition("</tbody>")[0]
    assert "Test Customer" in reminder_table
    assert old in reminder_table
    for name in ("Recent Driver", "No Visit Driver", "Draft Driver", "Former Driver", "No Phone Driver"):
        assert name not in reminder_table

    default = shop.get("/settings/whatsapp")
    assert '<option value="all" selected>' in default.text
    assert 'id="wa_customer"' in default.text
    all_customers = default.text.partition("<tbody>")[2].partition("</tbody>")[0]
    assert "Recent Driver" in all_customers
    assert recent in all_customers
    assert "No Visit Driver" in all_customers
    assert "No Phone Driver" not in all_customers

    picked = shop.get("/settings/whatsapp?customer=3&audience=overdue&q=unmatched&kind=greeting")
    assert 'id="wa_message"' in picked.text
    assert "Hi No Visit Driver, everyone at Test Auto Service sends you their best wishes." in picked.text

    missing_phone = shop.get("/settings/whatsapp?customer=6")
    assert '<a class="btn" href="/customers/6/edit">' in missing_phone.text
    assert 'id="wa_message"' not in missing_phone.text


def test_saved_template_previews_and_opens_whatsapp_without_sending(shop):
    response = shop.post("/settings/whatsapp/templates", data={
        "days": "120", "offer": "Hi {customer}, 15% off at {business} & replies welcome.",
    })
    assert response.status_code == 200
    assert 'value="120"' in response.text

    preview = shop.get("/settings/whatsapp?kind=offer&customer=1")
    assert "15% off at Test Auto Service &amp; replies welcome." in preview.text

    message = "Hi Test Customer, here's our offer! عرض"
    response = shop.post("/settings/whatsapp/open", data={"customer_id": "1", "message": message},
                         follow_redirects=False)
    assert response.status_code == 303
    link = urlsplit(response.headers["location"])
    assert (link.netloc, link.path) == ("wa.me", "/966500000000")
    assert parse_qs(link.query)["text"] == [message]


def test_chat_uses_international_prefix_and_refuses_unusable_contacts(shop):
    for name, number in (("International", "+44 7700 900123"), ("Incomplete", "12345")):
        shop.post("/customers/new", data={"name": name, "phone": number})
    response = shop.post("/settings/whatsapp/open", data={"customer_id": "2", "message": "Hello"},
                         follow_redirects=False)
    assert response.headers["location"] == "https://wa.me/447700900123?text=Hello"

    response = shop.post("/settings/whatsapp/open", data={"customer_id": "3", "message": "Hello"},
                         follow_redirects=False)
    assert response.headers["location"].startswith("/settings/whatsapp?")


def test_workshop_logo_appears_on_home_and_both_sides_of_invoice(shop, web_db):
    logo = Path("app/static/img/advanced-repair-centre.png")
    response = shop.post("/settings/logo", files={"logo": (logo.name, logo.read_bytes(), "image/png")})
    assert response.status_code == 200
    assert shop.get("/logo").content == logo.read_bytes()
    homepage = shop.get("/").text
    assert 'class="website-workshop-logo"' in homepage
    assert homepage.count('class="dashboard-watermark"') == 2

    with session(web_db) as conn:
        invoice_id = repo.create_invoice(conn, {"customer_id": 1}, [])
    invoice = shop.get(f"/invoices/{invoice_id}/print?autoprint=0").text
    assert "invoice-watermark-left" in invoice
    assert "invoice-watermark-right" in invoice
    assert 'data:image/png;base64,' in invoice


def test_templates_in_main_settings_save_and_update_whatsapp_drafts(shop):
    settings = shop.get("/settings").text
    assert 'id="whatsapp-templates"' in settings
    for kind in ("reminder", "offer", "greeting", "appointment", "follow_up"):
        assert f'id="wa_template_{kind}"' in settings

    response = shop.post("/settings/whatsapp/templates", data={
        "days": "180", "offer": "A new offer for {customer}.",
        "appointment": "Please confirm, {customer}.",
        "follow_up": "How is your vehicle, {customer}?",
        "from_settings": "true",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/settings?msg=msg.saved#whatsapp-templates"
    assert "A new offer for {customer}." in shop.get("/settings").text
    assert "A new offer for Test Customer." in shop.get("/settings/whatsapp?kind=offer&customer=1").text
    for kind, message in (
        ("appointment", "Please confirm, Test Customer."),
        ("follow_up", "How is your vehicle, Test Customer?"),
    ):
        preview = shop.get("/settings/whatsapp", params={"kind": kind, "customer": 1})
        assert f'value="{kind}" selected' in preview.text
        assert message in preview.text

