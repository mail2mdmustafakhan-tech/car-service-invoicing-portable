"""Entering an invoice under a number it already carries.

For the afternoon the old paper files get typed in. Off by default and
hidden until switched on, because for everyday work the numbering should
not be anybody's decision -- a series with gaps or repeats in it is a
series nobody can reconcile.

The failure that matters most here is not the obvious one. Refusing a
number already in use is easy and the UNIQUE constraint would catch it
anyway. The dangerous one is a hand-entered number *above* the counter:
nothing looks wrong for months, and then the series catches up and
issues a number that is already on a customer's copy.
"""

from __future__ import annotations

from app import repository as repo


def _enable(client, on: bool = True) -> None:
    client.post("/settings/custom-invoice-no",
                data={"allow_custom_invoice_no": "1"} if on else {})


def _invoice(client, **over):
    data = {
        "customer_id": "1", "vehicle_id": "1", "issue_date": "2023-04-11",
        "vat_rate": "15", "status": "issued",
        "item_catalog_id": [""], "item_description": ["Oil change"],
        "item_description_ar": [""], "item_kind": ["service"],
        "item_unit": ["pcs"], "item_qty": ["1"], "item_price": ["150"],
    }
    data.update(over)
    return client.post("/invoices/new", data=data, follow_redirects=True)


def _numbers(read_web_db) -> list[str]:
    with read_web_db() as c:
        return [r["invoice_no"] for r in
                c.execute("SELECT invoice_no FROM invoices ORDER BY id")]


def _prefix(read_web_db) -> str:
    with read_web_db() as c:
        return c.execute(
            "SELECT invoice_prefix FROM settings WHERE id = 1").fetchone()[0]


def _seq(read_web_db) -> int:
    with read_web_db() as c:
        return c.execute(
            "SELECT next_invoice_seq FROM settings WHERE id = 1").fetchone()[0]


# --- hidden until it is wanted ----------------------------------------------


def test_it_is_off_and_invisible_to_begin_with(shop):
    assert "use_custom_no" not in shop.get("/invoices/new").text


def test_the_box_appears_once_the_setting_is_on(shop):
    _enable(shop)
    assert "use_custom_no" in shop.get("/invoices/new").text


def test_a_number_posted_while_the_setting_is_off_is_ignored(shop, read_web_db):
    """The route drops it before the repository is ever reached."""
    _invoice(shop, use_custom_no="1", invoice_no="OLD-999")

    assert "OLD-999" not in _numbers(read_web_db)


def test_the_repository_refuses_a_number_when_the_setting_is_off(conn):
    """Tested here rather than through a form, because a form cannot
    reach this guard: the route strips the number first.

    Going through the route proved only that the route works, and the
    guard could be deleted with every test still green -- which is what
    happened when this was checked by putting the bug back. The
    repository is the floor under any other caller: a script, an import,
    a future screen that forgets to look at the setting.
    """
    customer_id = repo.create_customer(conn, {"name": "Walk-in"})
    vehicle_id = repo.create_vehicle(
        conn, {"customer_id": customer_id, "plate_no": "AAA-1", "make": "BMW"})
    line = {"description": "Oil change", "description_ar": "", "kind": "service",
            "unit": "pcs", "qty_milli": 1000, "unit_price_minor": 15000,
            "catalog_item_id": None}

    invoice_id = repo.create_invoice(
        conn,
        {"customer_id": customer_id, "vehicle_id": vehicle_id,
         "issue_date": "2023-04-11", "status": "issued",
         "invoice_no": "OLD-999"},
        [line],
    )

    stored = conn.execute(
        "SELECT invoice_no FROM invoices WHERE id = ?", (invoice_id,)
    ).fetchone()["invoice_no"]
    assert stored != "OLD-999"


def test_the_repository_honours_a_number_when_the_setting_is_on(conn):
    """The other half, so the test above is not passing for the wrong
    reason -- an invoice_no that is ignored in every case would satisfy
    it just as well."""
    repo.update_settings(conn, {"allow_custom_invoice_no": 1})
    customer_id = repo.create_customer(conn, {"name": "Walk-in"})
    vehicle_id = repo.create_vehicle(
        conn, {"customer_id": customer_id, "plate_no": "AAA-1", "make": "BMW"})
    line = {"description": "Oil change", "description_ar": "", "kind": "service",
            "unit": "pcs", "qty_milli": 1000, "unit_price_minor": 15000,
            "catalog_item_id": None}

    invoice_id = repo.create_invoice(
        conn,
        {"customer_id": customer_id, "vehicle_id": vehicle_id,
         "issue_date": "2023-04-11", "status": "issued",
         "invoice_no": "OLD-999"},
        [line],
    )

    stored = conn.execute(
        "SELECT invoice_no FROM invoices WHERE id = ?", (invoice_id,)
    ).fetchone()["invoice_no"]
    assert stored == "OLD-999"


# --- the number itself ------------------------------------------------------


def test_an_old_invoice_keeps_its_own_number(shop, read_web_db):
    _enable(shop)
    _invoice(shop, use_custom_no="1", invoice_no="2023/045")

    assert "2023/045" in _numbers(read_web_db)


def test_any_format_is_accepted(shop, read_web_db):
    """Old paperwork is numbered however the workshop numbered it.

    Insisting on the current prefix would defeat the point: the numbers
    being entered are from before this application existed.
    """
    _enable(shop)
    for wanted in ("417", "A-17/B", "ف-١٢٣", "INV 42"):
        _invoice(shop, use_custom_no="1", invoice_no=wanted)

    numbers = _numbers(read_web_db)
    for wanted in ("417", "A-17/B", "ف-١٢٣", "INV 42"):
        assert wanted in numbers


def test_leaving_the_box_unticked_uses_the_series(shop, read_web_db):
    """The field may still hold a number somebody typed and then thought
    better of. An unticked box means they decided against it."""
    _enable(shop)
    _invoice(shop, invoice_no="2023/045")  # typed, not ticked

    assert "2023/045" not in _numbers(read_web_db)
    assert _numbers(read_web_db)[-1].startswith(_prefix(read_web_db))


def test_a_number_already_in_use_is_refused_with_a_reason(shop, read_web_db):
    _enable(shop)
    _invoice(shop, use_custom_no="1", invoice_no="2023/045")
    before = _numbers(read_web_db)

    page = _invoice(shop, use_custom_no="1", invoice_no="2023/045")

    assert page.status_code == 200  # the form again, not a 500
    assert "already exists" in page.text
    assert _numbers(read_web_db) == before


def test_the_existing_series_is_matched_case_insensitively(shop, read_web_db):
    """"inv-00001" and "INV-00001" are the same number to everyone
    except a byte comparison."""
    _enable(shop)
    existing = _numbers(read_web_db)
    _invoice(shop)  # one through the series
    issued = _numbers(read_web_db)[-1]
    assert issued not in existing

    page = _invoice(shop, use_custom_no="1", invoice_no=issued.lower())

    assert "already exists" in page.text


def test_a_ticked_box_with_an_empty_field_says_so(shop):
    _enable(shop)

    page = _invoice(shop, use_custom_no="1", invoice_no="   ")

    assert page.status_code == 200
    assert "untick" in page.text


# --- the collision that would surface months later --------------------------


def test_a_hand_entered_number_above_the_series_moves_the_counter(
        shop, read_web_db):
    """The whole reason this is more than a text box.

    Enter INV-00100 by hand while the series is at 2 and nothing looks
    wrong -- until the series reaches 100 and issues a number that is
    already on a customer's copy. By then it is in the books too.
    """
    _enable(shop)
    prefix = _prefix(read_web_db)
    assert _seq(read_web_db) < 100

    _invoice(shop, use_custom_no="1", invoice_no=f"{prefix}00100")

    assert _seq(read_web_db) == 101
    _invoice(shop)  # the next one through the series
    assert _numbers(read_web_db)[-1] == f"{prefix}00101"


def test_a_number_below_the_series_leaves_the_counter_alone(shop, read_web_db):
    """The ordinary case: last year's invoices, numbered below today's."""
    _enable(shop)
    _invoice(shop)  # advance the series a little
    before = _seq(read_web_db)

    _invoice(shop, use_custom_no="1", invoice_no=f"{_prefix(read_web_db)}00001")

    assert _seq(read_web_db) == before


def test_a_number_in_another_format_leaves_the_counter_alone(shop, read_web_db):
    """2023/045 says nothing about where INV- has got to."""
    _enable(shop)
    before = _seq(read_web_db)

    _invoice(shop, use_custom_no="1", invoice_no="2023/045")

    assert _seq(read_web_db) == before


def test_no_two_invoices_can_end_up_with_the_same_number(shop, read_web_db):
    """Belt and braces across both paths, which is what the whole
    feature risks."""
    _enable(shop)
    _invoice(shop, use_custom_no="1", invoice_no=f"{_prefix(read_web_db)}00007")
    for _ in range(9):
        _invoice(shop)

    numbers = _numbers(read_web_db)
    assert len(numbers) == len(set(numbers))


# --- an invoice already raised ----------------------------------------------


def test_an_existing_invoice_does_not_offer_to_be_renumbered(shop):
    """A number that has gone out to a customer is not a thing to edit."""
    _enable(shop)
    _invoice(shop)

    assert "use_custom_no" not in shop.get("/invoices/1/edit").text
