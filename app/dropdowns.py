"""Workflow choices and record sources shown in Settings → Dropdown lists."""

from .i18n import LANGUAGES


def _keys(prefix: str, *values: str) -> dict[str, str]:
    return {value: prefix + value for value in values}


# Values are submitted and stored by the forms. The translation keys provide
# the labels until a workshop saves its own wording.
FIXED_OPTIONS = {
    "catalog_kinds": _keys("cat.kind_", "service", "part"),
    "customer_alerts": {"": "alert.none", **_keys("alert.", "note", "check", "refuse")},
    "attachment_kinds": _keys("att.kind_", "invoice", "document", "photo", "other"),
    "invoice_types": _keys("inv.doc_", "tax", "plain"),
    "discount_modes": _keys("lists.discount_", "amount", "percent"),
    "invoice_statuses": _keys("status.", "draft", "issued", "void"),
    "payment_states": _keys("status.", "unpaid", "partially_paid", "paid"),
    "estimate_statuses": _keys("status.", "draft", "sent", "approved", "declined", "invoiced"),
    "contract_statuses": _keys("status.", "open", "completed", "invoiced", "cancelled"),
    "inspection_statuses": _keys("status.", "draft", "checked", "quoted"),
    "inspection_conditions": _keys("ins.cond_", "ok", "attention", "urgent", "na"),
    "inspection_quotes": {"0": "ins.quote_no", "1": "ins.quote_yes"},
    "issue_severities": _keys("iss.sev_", "low", "medium", "high"),
    "issue_outcomes": _keys("iss.out_", "suspected", "confirmed", "ruled_out", "repaired"),
    "languages": _keys("lists.language_", *LANGUAGES),
    "whatsapp_types": _keys("wa.", "reminder", "offer", "greeting", "appointment", "follow_up"),
    "whatsapp_audiences": _keys("wa.", "all", "overdue"),
    "option_visibility": {"1": "lists.yes", "0": "lists.no"},
    "notification_types": _keys("notice.", "inactive", "unpaid", "estimate", "repair", "ready"),
    "notification_visibility": _keys("notice.", "unread", "read", "all"),
    "report_views": _keys("report.", "monthly", "yearly"),
    "aging_buckets": _keys("ar.", "current", "1_30", "31_60", "61_90", "91_plus", "undated"),
}

# Each entry points to the screen where the corresponding records are managed.
RECORD_SOURCES = {
    "customer_records": ("/customers", "nav.customers"),
    "vehicle_records": ("/vehicles", "nav.vehicles"),
    "catalog_records": ("/catalog", "nav.catalog"),
    "issue_records": ("/issues", "nav.issues"),
    "dashboard_makes": ("/vehicles", "nav.vehicles"),
    "issue_filter_makes": ("/issues", "nav.issues"),
    "report_currencies": ("/settings", "nav.settings"),
}
