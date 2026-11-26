# Changelog

## 1.0.0 - 2026-11-15

Initial release.

* Subscriptions audit over a WooCommerce Subscriptions CSV
  export: renewals past due, active subscriptions with no next
  payment date or no saved payment method, trials that ended
  without a payment, cancelled subscriptions with a future
  payment date, subscriptions stuck on hold, renewals and
  trials due soon, duplicate subscription ids and duplicate
  active subscriptions for one customer, and malformed rows.
* Active MRR estimate: each active subscription's total
  normalised to a monthly amount with Decimal math, summed
  over the active subscriptions with a valid total.
* Summary table of subscriptions by status.
* Findings carry a code, rule name, severity (error or warning),
  and message; errors and warnings are counted in the summary.
* Text and --json output, --out file output, overridable
  windows (--grace-days, --hold-days, --renewal-window,
  --trial-window, --as-of), and a --check CI gate that exits 1
  on errors (and on warnings with --strict).
* Zero dependencies, Python 3.10 or newer.
