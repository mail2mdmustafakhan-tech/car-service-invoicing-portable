"""Date-aware reporting and the workshop notification queue."""

from __future__ import annotations

from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, timedelta
from sqlite3 import Connection
from typing import Any

from . import dropdowns
from . import repository as repo


def shift_month(day: date, amount: int) -> date:
    index = day.year * 12 + day.month - 1 + amount
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def currency_choices(conn: Connection, default: str) -> list[str]:
    return sorted({default, *(r[0] for r in conn.execute(
        "SELECT DISTINCT currency_code FROM invoices WHERE status = 'issued' AND currency_code <> ''"
    ))})


def _period(value: str, yearly: bool, fallback: date, today: date) -> date:
    try:
        if yearly:
            if len(value) != 4 and not (len(value) == 7 and value[4] == "-"):
                return fallback
            parsed = date(int(value[:4]), 1, 1)
        else:
            parsed = date.fromisoformat(value + "-01")
        if parsed.year >= 1900 and parsed <= today:
            return parsed
    except ValueError:
        pass
    return fallback


def _key(value: str, yearly: bool) -> str:
    return value[:4 if yearly else 7]


METRICS = ("invoiced", "collected", "outstanding", "invoices", "vat", "customers")


def dashboard_report(conn: Connection, params: Any, today: date | None = None) -> dict:
    """Padded calendar trends and end-of-period balances for one filter scope."""
    today = today or date.today()
    yearly = params.get("view") == "yearly"
    current = today.replace(month=1 if yearly else today.month, day=1)
    step = 12 if yearly else 1
    primary = _period(params.get("period", ""), yearly, current, today)
    previous = shift_month(primary, -step)
    comparison = _period(params.get("compare", ""), yearly, previous, today)
    starts = [shift_month(primary, offset * step) for offset in range(-4 if yearly else -11, 1)]
    requested = sorted({*starts, comparison})
    last_day = {
        start: min(today, shift_month(start, step) - timedelta(days=1)) for start in requested
    }
    latest = max(last_day.values()).isoformat()

    settings = repo.get_settings(conn)
    currencies = currency_choices(conn, settings["currency_code"])
    currency = params.get("report_currency", settings["currency_code"])
    if currency not in currencies:
        currency = settings["currency_code"]

    make = str(params.get("report_make", ""))[:100].strip()
    category = str(params.get("report_category", ""))[:100].strip()
    doc_type = params.get("report_type", "")
    doc_type = doc_type if doc_type in ("tax", "plain") else ""
    where = ["i.status = 'issued'", "i.issue_date <= ?", "i.currency_code = ?"]
    values = [today.isoformat(), currency]
    for condition, value in (("TRIM(v.make) = ? COLLATE NOCASE", make),
                             ("c.category = ?", category), ("i.doc_type = ?", doc_type)):
        if value:
            where.append(condition)
            values.append(value)
    scope = """
        FROM invoices i JOIN customers c ON c.id = i.customer_id
        LEFT JOIN vehicles v ON v.id = i.vehicle_id
        WHERE """ + " AND ".join(where)

    sales = conn.execute(
        """SELECT i.id, i.issue_date, i.total_minor, i.vat_minor,
                  i.customer_id, c.category, COALESCE(NULLIF(TRIM(v.make), ''), '') AS make """ + scope,
        values,
    ).fetchall()
    payment_sql = """
        WITH scoped AS (SELECT i.id """ + scope + """)
        SELECT p.invoice_id, p.paid_on, p.amount_minor
        FROM payments p JOIN scoped s ON s.id = p.invoice_id
        WHERE p.paid_on <= ?
        ORDER BY p.invoice_id, p.paid_on, p.id
    """
    period_values = defaultdict(Counter)
    customer_sets = defaultdict(set)
    balance_events = Counter()
    by_id = {}
    remaining = {}
    primary_key = _key(primary.isoformat(), yearly)
    breakdown_make = Counter()
    breakdown_category = Counter()

    for sale in sales:
        period = _key(sale["issue_date"], yearly)
        total = sale["total_minor"]
        period_values[period].update(invoiced=total, invoices=1, vat=sale["vat_minor"])
        customer_sets[period].add(sale["customer_id"])
        balance_events[sale["issue_date"]] += total
        by_id[sale["id"]] = sale["issue_date"]
        remaining[sale["id"]] = total
        if period == primary_key:
            breakdown_make[sale["make"]] += total
            breakdown_category[sale["category"]] += total

    for payment in conn.execute(payment_sql, [*values, latest]):
        paid_date = payment["paid_on"]
        amount = payment["amount_minor"]
        invoice_id = payment["invoice_id"]
        period_values[_key(paid_date, yearly)]["collected"] += amount
        applied = min(remaining[invoice_id], amount)
        remaining[invoice_id] -= applied
        balance_events[max(paid_date, by_id[invoice_id])] -= applied

    snapshots = {}
    balance = 0
    events = iter(sorted(balance_events.items()))
    event = next(events, None)
    for start in requested:
        end = last_day[start].isoformat()
        while event and event[0] <= end:
            balance += event[1]
            event = next(events, None)
        key = _key(start.isoformat(), yearly)
        values = period_values[key]
        snapshots[start] = dict(
            label=key, invoiced=values["invoiced"], collected=values["collected"],
            outstanding=balance, invoices=values["invoices"], vat=values["vat"],
            customers=len(customer_sets[key]),
        )

    categories = {row["value"] for row in repo.list_options(conn, "customer_types")}
    categories.update(r[0] for r in conn.execute("SELECT DISTINCT category FROM customers WHERE category <> ''"))
    makes = [r[0] for r in conn.execute(
        "SELECT DISTINCT TRIM(make) FROM vehicles WHERE TRIM(make) <> '' ORDER BY 1 COLLATE NOCASE"
    )]
    if make and make not in makes:
        makes.append(make)
    if category:
        categories.add(category)
    return {
        "view": "yearly" if yearly else "monthly", "currency": currency,
        "currencies": currencies, "make": make, "makes": makes,
        "category": category, "categories": sorted(categories),
        "doc_type": doc_type, "today": today.isoformat(),
        "primary": snapshots[primary], "comparison": snapshots[comparison],
        "diff": {m: snapshots[primary][m] - snapshots[comparison][m] for m in METRICS},
        "trend": [snapshots[start] for start in starts], "metrics": METRICS,
        "by_make": breakdown_make.most_common(8), "by_category": breakdown_category.most_common(8),
    }


BUCKETS = tuple(dropdowns.FIXED_OPTIONS["aging_buckets"])


def receivables(conn: Connection, currency: str, query: str = "",
                today: date | None = None) -> tuple[list[dict], dict[str, int]]:
    today = today or date.today()
    amounts = {bucket: 0 for bucket in BUCKETS}
    rows = []
    for row in conn.execute(
        """
        WITH paid AS (
            SELECT invoice_id, SUM(amount_minor) AS total FROM payments WHERE paid_on <= ?
            GROUP BY invoice_id
        )
        SELECT i.id, i.invoice_no, i.customer_id, c.name, c.name_ar, i.issue_date, i.due_date,
               i.total_minor, COALESCE(paid.total, 0) AS paid_minor,
               i.total_minor - COALESCE(paid.total, 0) AS balance
          FROM invoices i JOIN customers c ON c.id = i.customer_id
          LEFT JOIN paid ON paid.invoice_id = i.id
         WHERE i.status = 'issued' AND i.issue_date <= ? AND i.currency_code = ?
           AND i.total_minor > COALESCE(paid.total, 0)
         ORDER BY NULLIF(i.due_date, '') IS NULL, i.due_date, i.issue_date, i.id
        """, (today.isoformat(), today.isoformat(), currency),
    ):
        if query and not any(query in row[key].casefold() for key in ("invoice_no", "name", "name_ar")):
            continue
        try:
            days = (today - date.fromisoformat(row["due_date"] or "")).days
        except ValueError:
            days = None
        if days is None:
            bucket = "undated"
        elif days <= 0:
            bucket = "current"
        elif days <= 30:
            bucket = "1_30"
        elif days <= 60:
            bucket = "31_60"
        elif days <= 90:
            bucket = "61_90"
        else:
            bucket = "91_plus"
        amounts[bucket] += row["balance"]
        rows.append({**dict(row), "bucket": bucket, "days": days})
    return rows, amounts


NOTICE_KINDS = tuple(dropdowns.FIXED_OPTIONS["notification_types"])


def _notices(today: date) -> tuple[str, tuple[str, ...]]:
    visits = repo.workshop_visits_query(
        "SELECT id, name, name_ar, phone FROM customers WHERE is_active = 1",
        "(SELECT as_of FROM limits)",
    )
    return f"""
        WITH limits(as_of, inactive_before, expiry_limit) AS (VALUES (?, ?, ?)),
        visits AS ({visits}),
        paid AS (
            SELECT invoice_id, SUM(amount_minor) AS total FROM payments, limits
            WHERE paid_on <= as_of GROUP BY invoice_id
        ), notices AS (
            SELECT 'inactive' AS kind, id AS source_id, last_visit AS event_key,
                   name, name_ar, '' AS reference, last_visit AS date_value, 0 AS amount, '' AS currency
              FROM visits, limits WHERE last_visit < inactive_before
            UNION ALL
            SELECT 'unpaid', i.id, i.due_date, c.name, c.name_ar, i.invoice_no, i.due_date,
                   i.total_minor - COALESCE(paid.total, 0), i.currency_code
              FROM invoices i JOIN customers c ON c.id = i.customer_id
              LEFT JOIN paid ON paid.invoice_id = i.id CROSS JOIN limits
             WHERE i.status = 'issued' AND i.issue_date <= as_of AND i.due_date < as_of AND i.due_date <> ''
               AND i.total_minor > COALESCE(paid.total, 0)
            UNION ALL
            SELECT 'estimate', e.id, e.valid_until, c.name, c.name_ar, e.estimate_no, e.valid_until,
                   0, ''
              FROM estimates e JOIN customers c ON c.id = e.customer_id CROSS JOIN limits
             WHERE e.status = 'sent' AND e.issue_date <= as_of
               AND e.valid_until < expiry_limit AND e.valid_until <> ''
            UNION ALL
            SELECT 'repair', o.id, o.expected_date_out, c.name, c.name_ar, o.contract_no, o.expected_date_out,
                   0, ''
              FROM repair_orders o JOIN customers c ON c.id = o.customer_id CROSS JOIN limits
             WHERE o.status = 'open' AND o.expected_date_out < as_of AND o.expected_date_out <> ''
            UNION ALL
            SELECT 'ready', o.id, COALESCE(o.updated_at, o.date_in), c.name, c.name_ar, o.contract_no,
                   SUBSTR(COALESCE(o.updated_at, o.date_in), 1, 10), 0, ''
              FROM repair_orders o JOIN customers c ON c.id = o.customer_id
             WHERE o.status = 'completed' AND o.invoice_id IS NULL
        )
        SELECT n.*, s.read_at
        FROM notices n LEFT JOIN notification_reads s USING (kind, source_id, event_key)
    """, (today.isoformat(), shift_month(today, -6).isoformat(), (today + timedelta(days=8)).isoformat())


def notifications(conn: Connection, today: date | None = None) -> list:
    sql, params = _notices(today or date.today())
    return conn.execute(sql + " ORDER BY date_value, kind, source_id", params).fetchall()


def unread_notifications(conn: Connection) -> int:
    sql, params = _notices(date.today())
    return conn.execute(f"SELECT COUNT(*) FROM ({sql}) WHERE read_at IS NULL", params).fetchone()[0]


def mark_notification(conn: Connection, kind: str, source_id: int, event_key: str, read: bool) -> bool:
    sql, params = _notices(date.today())
    key = (kind, source_id, event_key)
    with repo.transaction(conn):
        exists = conn.execute(
            f"SELECT 1 FROM ({sql}) WHERE kind = ? AND source_id = ? AND event_key = ?", (*params, *key)
        ).fetchone()
        if not exists:
            return False
        if read:
            conn.execute("INSERT OR IGNORE INTO notification_reads (kind, source_id, event_key) VALUES (?, ?, ?)", key)
        else:
            conn.execute("DELETE FROM notification_reads WHERE kind = ? AND source_id = ? AND event_key = ?", key)
    return True

