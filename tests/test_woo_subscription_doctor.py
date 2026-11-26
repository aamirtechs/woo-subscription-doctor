"""Tests for woo_subscription_doctor."""

import json
import os
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import woo_subscription_doctor as wsd

AS_OF = date(2026, 11, 15)


def options(**overrides):
    """Audit options, with clean defaults."""
    base = {
        "grace_days": 1,
        "hold_days": 14,
        "renewal_window": 7,
        "trial_window": 7,
        "as_of": AS_OF,
    }
    base.update(overrides)
    return base


def row(**overrides):
    """One subscription row, with clean defaults."""
    base = {"subscription_id": "SUB-2001",
            "customer_email": "alice@example.com",
            "product": "Monthly Widget Box",
            "status": "active",
            "next_payment_date": "2026-12-20",
            "last_payment_date": "2026-11-20",
            "trial_end_date": "",
            "total": "29.99",
            "billing_period": "month",
            "billing_interval": "1",
            "payment_method": "stripe",
            "created_date": "2026-06-01"}
    base.update(overrides)
    return base


def codes(findings, rule=None):
    """Finding rules, optionally filtered to one rule."""
    return [f.rule for f in findings
            if rule is None or f.rule == rule]


def run(rows, **overrides):
    """Audit rows and return (findings, report, summary)."""
    findings, report = wsd.audit(rows, options(**overrides))
    return findings, report, wsd.summarize(findings, report)


class TestParseHelpers(unittest.TestCase):
    def test_parse_decimal_strips_currency_and_commas(self):
        self.assertEqual(wsd.parse_decimal("$1,025.50", "x",
                                           "total"),
                         Decimal("1025.50"))
        self.assertEqual(wsd.parse_decimal("29.99", "x", "total"),
                         Decimal("29.99"))

    def test_parse_decimal_blank_is_none(self):
        self.assertIsNone(wsd.parse_decimal("", "x", "total"))
        self.assertIsNone(wsd.parse_decimal(None, "x", "total"))

    def test_parse_decimal_rejects_text(self):
        with self.assertRaises(ValueError):
            wsd.parse_decimal("free", "x", "total")

    def test_parse_int(self):
        self.assertEqual(wsd.parse_int("3", "x", "interval"), 3)
        self.assertIsNone(wsd.parse_int("", "x", "interval"))
        with self.assertRaises(ValueError):
            wsd.parse_int("two", "x", "interval")

    def test_parse_date(self):
        self.assertEqual(wsd.parse_date("2026-09-15", "x", "date"),
                         date(2026, 9, 15))
        self.assertIsNone(wsd.parse_date("", "x", "date"))
        with self.assertRaises(ValueError):
            wsd.parse_date("15/09/2026", "x", "date")

    def test_monthly_amount(self):
        self.assertEqual(wsd.monthly_amount(Decimal("29.99"),
                                            "month", 1),
                         Decimal("29.99"))
        self.assertEqual(wsd.monthly_amount(Decimal("199.00"),
                                            "year", 1),
                         Decimal("199.00") / 12)
        self.assertEqual(wsd.monthly_amount(Decimal("89.00"),
                                            "month", 3),
                         Decimal("89.00") / 3)


class TestCleanRow(unittest.TestCase):
    def test_clean_row_has_no_findings(self):
        findings, report, summary = run([row()])
        self.assertEqual(findings, [])
        self.assertEqual(summary["subscriptions"], 1)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)

    def test_expired_without_next_payment_is_clean(self):
        findings, _, _ = run([row(status="expired",
                                  next_payment_date="",
                                  payment_method="")])
        self.assertEqual(findings, [])

    def test_cancelled_without_future_payment_is_clean(self):
        findings, _, _ = run([row(status="cancelled",
                                  next_payment_date="2026-11-01")])
        self.assertEqual(findings, [])

    def test_pending_cancel_with_future_payment_is_clean(self):
        findings, _, _ = run([row(status="pending-cancel")])
        self.assertEqual(findings, [])

    def test_renewal_just_inside_grace_is_clean(self):
        findings, _, _ = run([row(next_payment_date="2026-11-14")])
        self.assertEqual(findings, [])

    def test_on_hold_recently_is_clean(self):
        findings, _, _ = run([row(status="on-hold",
                                  next_payment_date="",
                                  last_payment_date="2026-11-10")])
        self.assertEqual(findings, [])

    def test_trial_ending_after_window_is_clean(self):
        findings, _, _ = run([row(trial_end_date="2026-11-30",
                                  next_payment_date="2026-12-20")])
        self.assertNotIn("trial-ending-soon", codes(findings))


class TestErrors(unittest.TestCase):
    def test_missing_subscription_id(self):
        findings, _, summary = run([row(subscription_id="")])
        self.assertIn("missing-subscription-id", codes(findings))
        self.assertEqual(summary["errors"], 1)

    def test_duplicate_subscription_id(self):
        rows = [row(), row(next_payment_date="2026-12-25")]
        findings, _, _ = run(rows)
        self.assertIn("duplicate-subscription-id", codes(findings))

    def test_missing_status(self):
        findings, _, _ = run([row(status="")])
        self.assertIn("missing-status", codes(findings))

    def test_invalid_status(self):
        findings, _, _ = run([row(status="paused")])
        self.assertIn("invalid-status", codes(findings))

    def test_missing_customer_email(self):
        findings, _, _ = run([row(customer_email="")])
        self.assertIn("missing-customer-email", codes(findings))

    def test_invalid_email(self):
        for bad in ("not-an-email", "alice@", "@example.com",
                    "alice@example"):
            findings, _, _ = run([row(customer_email=bad)])
            self.assertIn("invalid-email", codes(findings))

    def test_missing_next_payment(self):
        findings, _, _ = run([row(next_payment_date="")])
        self.assertIn("missing-next-payment", codes(findings))

    def test_past_next_payment(self):
        findings, _, _ = run([row(next_payment_date="2026-11-10")])
        self.assertIn("past-next-payment", codes(findings))

    def test_grace_days_overridable(self):
        findings, _, _ = run([row(next_payment_date="2026-11-10")],
                             grace_days=7)
        self.assertNotIn("past-next-payment", codes(findings))

    def test_missing_payment_method(self):
        findings, _, _ = run([row(payment_method="")])
        self.assertIn("missing-payment-method", codes(findings))

    def test_negative_total(self):
        findings, _, _ = run([row(total="-15.00")])
        self.assertIn("negative-total", codes(findings))

    def test_invalid_total(self):
        findings, _, _ = run([row(total="free")])
        self.assertIn("invalid-total", codes(findings))

    def test_invalid_billing_period(self):
        findings, _, _ = run([row(billing_period="fortnight")])
        self.assertIn("invalid-billing-period", codes(findings))

    def test_invalid_billing_interval(self):
        findings, _, _ = run([row(billing_interval="two")])
        self.assertIn("invalid-billing-interval", codes(findings))
        findings, _, _ = run([row(billing_interval="0")])
        self.assertIn("invalid-billing-interval", codes(findings))

    def test_cancelled_with_future_payment(self):
        findings, _, _ = run([row(status="cancelled",
                                  next_payment_date="2026-12-15")])
        self.assertIn("cancelled-with-future-payment",
                      codes(findings))

    def test_expired_with_future_payment(self):
        findings, _, _ = run([row(status="expired",
                                  next_payment_date="2026-12-15")])
        self.assertIn("cancelled-with-future-payment",
                      codes(findings))

    def test_trial_ended_no_payment(self):
        findings, _, _ = run([row(next_payment_date="",
                                  last_payment_date="",
                                  trial_end_date="2026-10-20")])
        self.assertIn("trial-ended-no-payment", codes(findings))
        self.assertIn("missing-next-payment", codes(findings))

    def test_invalid_date(self):
        findings, _, _ = run([row(created_date="2026-13-01")])
        self.assertIn("invalid-date", codes(findings))

    def test_future_created_date(self):
        findings, _, _ = run([row(created_date="2027-01-01")])
        self.assertIn("future-date", codes(findings))


class TestWarnings(unittest.TestCase):
    def test_renewal_due_soon(self):
        findings, _, _ = run([row(next_payment_date="2026-11-20")])
        self.assertIn("renewal-due-soon", codes(findings))

    def test_renewal_outside_window_not_flagged(self):
        findings, _, _ = run([row(next_payment_date="2026-11-23")])
        self.assertNotIn("renewal-due-soon", codes(findings))

    def test_renewal_window_overridable(self):
        findings, _, _ = run([row(next_payment_date="2026-11-20")],
                             renewal_window=3)
        self.assertNotIn("renewal-due-soon", codes(findings))

    def test_on_hold_long(self):
        findings, _, _ = run([row(status="on-hold",
                                  next_payment_date="",
                                  last_payment_date="2026-09-01")])
        self.assertIn("on-hold-long", codes(findings))

    def test_on_hold_uses_created_when_no_payment(self):
        findings, _, _ = run([row(status="on-hold",
                                  next_payment_date="",
                                  last_payment_date="",
                                  created_date="2026-01-01")])
        self.assertIn("on-hold-long", codes(findings))

    def test_trial_ending_soon(self):
        findings, _, _ = run([row(trial_end_date="2026-11-18")])
        self.assertIn("trial-ending-soon", codes(findings))

    def test_trial_ended_still_pending(self):
        findings, _, _ = run([row(status="pending",
                                  next_payment_date="",
                                  last_payment_date="",
                                  trial_end_date="2026-10-20")])
        self.assertIn("trial-ended-still-pending", codes(findings))

    def test_zero_total_active(self):
        findings, _, _ = run([row(total="0.00")])
        self.assertIn("zero-total-active", codes(findings))

    def test_zero_total_not_active_is_clean(self):
        findings, _, _ = run([row(status="cancelled",
                                  next_payment_date="2026-11-01",
                                  total="0.00")])
        self.assertNotIn("zero-total-active", codes(findings))

    def test_missing_product(self):
        findings, _, _ = run([row(product="")])
        self.assertIn("missing-product", codes(findings))

    def test_duplicate_active_subscription(self):
        rows = [row(), row(subscription_id="SUB-2002",
                           next_payment_date="2026-12-25")]
        findings, _, _ = run(rows)
        self.assertIn("duplicate-active-subscription",
                      codes(findings))

    def test_same_customer_different_product_is_clean(self):
        rows = [row(), row(subscription_id="SUB-2002",
                           product="Annual Pro Plan",
                           next_payment_date="2026-12-25")]
        findings, _, _ = run(rows)
        self.assertNotIn("duplicate-active-subscription",
                         codes(findings))


class TestReport(unittest.TestCase):
    def test_by_status_table_and_mrr(self):
        rows = [row(),
                row(subscription_id="SUB-2002",
                    customer_email="bob@example.com",
                    product="Annual Pro Plan", total="199.00",
                    billing_period="year",
                    next_payment_date="2027-01-05",
                    last_payment_date="2026-01-05"),
                row(subscription_id="SUB-2003",
                    customer_email="carol@example.com",
                    product="Monthly Widget Box",
                    status="cancelled",
                    next_payment_date="2026-11-01")]
        findings, report, summary = run(rows)
        statuses = {e["status"]: e["count"]
                    for e in report["by_status"]}
        self.assertEqual(statuses, {"active": 2, "cancelled": 1})
        self.assertEqual(report["active_mrr"], Decimal("46.57"))
        self.assertEqual(report["active_counted"], 2)
        self.assertEqual(summary["active_mrr"], "46.57")

    def test_mrr_excludes_negative_and_invalid_totals(self):
        rows = [row(), row(subscription_id="SUB-2002",
                           customer_email="bob@example.com",
                           product="Annual Pro Plan",
                           total="-15.00",
                           next_payment_date="2026-12-25")]
        _, report, _ = run(rows)
        self.assertEqual(report["active_mrr"], Decimal("29.99"))
        self.assertEqual(report["active_counted"], 1)

    def test_summary_counts(self):
        rows = [row(next_payment_date=""),
                row(subscription_id="SUB-2002",
                    customer_email="bob@example.com",
                    product="Annual Pro Plan",
                    status="cancelled",
                    next_payment_date="2026-12-15")]
        _, _, summary = run(rows)
        self.assertEqual(summary["findings"], 2)
        self.assertEqual(summary["errors"], 2)
        self.assertEqual(summary["warnings"], 0)

    def test_text_format(self):
        findings, report, summary = run(
            [row(next_payment_date="")])
        text = wsd.format_text(findings, report, summary)
        self.assertIn("ERROR [missing-next-payment] SUB-2001:",
                      text)
        self.assertIn("Active MRR estimate: $29.99", text)
        self.assertIn("Subscriptions: 1, findings: 1, errors: 1, "
                      "warnings: 0", text)

    def test_text_format_clean(self):
        findings, report, summary = run([row()])
        text = wsd.format_text(findings, report, summary)
        self.assertIn("All subscriptions clean.", text)

    def test_json_format(self):
        findings, report, summary = run(
            [row(next_payment_date="")])
        payload = json.loads(wsd.format_json(findings, report,
                                             summary))
        self.assertEqual(payload["summary"]["errors"], 1)
        self.assertEqual(payload["findings"][0]["rule"],
                         "missing-next-payment")
        self.assertEqual(payload["active_mrr"], "29.99")


class TestFileHandling(unittest.TestCase):
    def write_csv(self, text):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        return handle.name

    def test_read_csv_header_aliases(self):
        path = self.write_csv(
            "Subscription ID,Customer Email,Next Payment Date,"
            "Billing Period\n"
            "SUB-1,alice@example.com,2026-12-20,month\n")
        try:
            rows = wsd.read_csv(path)
            self.assertEqual(rows[0]["subscription_id"], "SUB-1")
            self.assertEqual(rows[0]["next_payment_date"],
                             "2026-12-20")
            self.assertEqual(rows[0]["billing_period"], "month")
        finally:
            os.unlink(path)

    def test_read_csv_handles_bom(self):
        path = self.write_csv(
            "subscription_id,customer_email,product,status,"
            "next_payment_date,last_payment_date,trial_end_date,"
            "total,billing_period,billing_interval,"
            "payment_method,created_date\n"
            "SUB-1,alice@example.com,Monthly Widget Box,active,"
            "2026-12-20,2026-11-20,,29.99,month,1,stripe,"
            "2026-06-01\n")
        try:
            with open(path, "rb") as handle:
                raw = handle.read()
            with open(path, "wb") as handle:
                handle.write(b"\xef\xbb\xbf" + raw)
            rows = wsd.read_csv(path)
            self.assertEqual(rows[0]["subscription_id"], "SUB-1")
        finally:
            os.unlink(path)

    def test_main_missing_file_exits_2(self):
        self.assertEqual(wsd.main(["/no/such/file.csv"]), 2)

    def test_main_missing_id_column_exits_2(self):
        path = self.write_csv("customer_email,total\n"
                              "alice@example.com,29.99\n")
        try:
            self.assertEqual(wsd.main([path]), 2)
        finally:
            os.unlink(path)

    def test_main_check_exits_1_on_error(self):
        path = self.write_csv(
            "subscription_id,customer_email,product,status,"
            "next_payment_date,last_payment_date,trial_end_date,"
            "total,billing_period,billing_interval,"
            "payment_method,created_date\n"
            "SUB-1,alice@example.com,Monthly Widget Box,active,,"
            "2026-11-20,,29.99,month,1,stripe,2026-06-01\n")
        try:
            self.assertEqual(
                wsd.main([path, "--check", "--as-of",
                          "2026-11-15"]), 1)
        finally:
            os.unlink(path)

    def test_main_check_passes_on_warnings_only(self):
        path = self.write_csv(
            "subscription_id,customer_email,product,status,"
            "next_payment_date,last_payment_date,trial_end_date,"
            "total,billing_period,billing_interval,"
            "payment_method,created_date\n"
            "SUB-1,alice@example.com,Monthly Widget Box,active,"
            "2026-11-20,2026-10-20,,29.99,month,1,stripe,"
            "2026-06-01\n")
        try:
            self.assertEqual(
                wsd.main([path, "--check", "--as-of",
                          "2026-11-15"]), 0)
            self.assertEqual(
                wsd.main([path, "--check", "--strict", "--as-of",
                          "2026-11-15"]), 1)
        finally:
            os.unlink(path)

    def test_main_json_output(self):
        path = self.write_csv(
            "subscription_id,customer_email,product,status,"
            "next_payment_date,last_payment_date,trial_end_date,"
            "total,billing_period,billing_interval,"
            "payment_method,created_date\n"
            "SUB-1,alice@example.com,Monthly Widget Box,active,,"
            "2026-11-20,,29.99,month,1,stripe,2026-06-01\n")
        try:
            with tempfile.NamedTemporaryFile(
                    "w", suffix=".json", delete=False) as out:
                out_path = out.name
            code = wsd.main([path, "--json", "--out", out_path,
                             "--as-of", "2026-11-15"])
            self.assertEqual(code, 0)
            with open(out_path, encoding="utf-8") as handle:
                payload = json.load(handle)
            self.assertEqual(payload["summary"]["errors"], 1)
        finally:
            os.unlink(path)
            os.unlink(out_path)


class TestSampleFiles(unittest.TestCase):
    def sample_path(self, name):
        return os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "examples", name)

    def test_sample_counts(self):
        rows = wsd.read_csv(self.sample_path("subscriptions.csv"))
        findings, report, summary = run(rows)
        self.assertEqual(summary["subscriptions"], 16)
        self.assertEqual(summary["findings"], 18)
        self.assertEqual(summary["errors"], 12)
        self.assertEqual(summary["warnings"], 6)
        self.assertEqual(report["active_mrr"], Decimal("196.51"))

    def test_clean_sample_is_clean(self):
        rows = wsd.read_csv(self.sample_path("clean.csv"))
        findings, _, summary = run(rows)
        self.assertEqual(summary["findings"], 0)

    def test_warnings_sample_has_no_errors(self):
        rows = wsd.read_csv(self.sample_path("warnings.csv"))
        findings, _, summary = run(rows)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 4)


if __name__ == "__main__":
    unittest.main()
