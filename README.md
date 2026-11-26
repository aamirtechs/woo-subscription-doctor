# woo-subscription-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/woo-subscription-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/woo-subscription-doctor/issues)

A zero-dependency Python CLI that audits a WooCommerce
Subscriptions CSV export for the mistakes that quietly stop
recurring revenue: active subscriptions with a renewal date
already past, active subscriptions with no next payment date
at all, active subscriptions with no saved payment method,
subscriptions stuck on hold for weeks, trials that ended
without a payment, cancelled subscriptions that still carry
a future payment date, duplicate subscriptions for one
customer, and malformed rows.

A failed renewal happens in the background, on a schedule,
with nobody watching: the subscription goes on hold and the
revenue quietly stops. WooCommerce Subscriptions relies on
scheduled actions to create renewal orders, so a renewal that
never ran looks exactly like a customer who never paid, and
the usual fixes are one subscription at a time in the
dashboard. This tool is the offline audit: it reads the
exported CSV, flags every problem with a rule name and a
severity, estimates the active MRR the store is actually
collecting, and never touches your store.

## Install

Requires Python 3.10 or newer. No dependencies beyond the standard
library.

```bash
pip install woo-subscription-doctor
```

Or run it straight from the source checkout:

```bash
python3 woo_subscription_doctor.py examples/subscriptions.csv
```

## Input format

A CSV export with a header row. Columns used:
`subscription_id`, `customer_email`, `product`, `status`,
`next_payment_date`, `last_payment_date`, `trial_end_date`,
`total`, `billing_period`, `billing_interval`,
`payment_method`, `created_date`. WooCommerce aliases work
too (`Subscription ID`, `Customer Email`, `Next Payment
Date`, `Billing Period`, `Recurring Total`), and snake_case
headers. Extra columns are ignored, so a full export works
as-is. A UTF-8 BOM header is handled. Totals accept currency
symbols and thousands separators, and are handled with Decimal
throughout, so the MRR estimate is exact and never
float-rounded.

```csv
subscription_id,customer_email,product,status,next_payment_date,last_payment_date,trial_end_date,total,billing_period,billing_interval,payment_method,created_date
SUB-1001,alice@example.com,Monthly Widget Box,active,2026-11-20,2026-10-20,,29.99,month,1,stripe,2026-06-01
SUB-1003,carol@example.com,Annual Pro Plan,active,,2026-01-05,,199.00,year,1,paypal,2025-01-05
```

## What it checks

Errors, the ones that break renewals or the data:

* `missing-next-payment`: an active subscription with no next
  payment date, so it will never renew.
* `past-next-payment`: an active subscription whose renewal
  date is more than `--grace-days` (default 1) in the past.
* `missing-payment-method`: an active subscription with no
  saved payment method, so the renewal cannot be charged.
* `trial-ended-no-payment`: a trial ended but no payment was
  ever taken.
* `cancelled-with-future-payment`: a cancelled or expired
  subscription that still has a future payment date.
* `duplicate-subscription-id`: the same subscription id
  listed more than once.
* `missing-subscription-id`, `missing-status`,
  `missing-customer-email`: rows that cannot be identified or
  contacted.
* `invalid-status`: a status that is not active, on-hold,
  pending-cancel, cancelled, expired, or pending.
* `invalid-email`: a customer email that is not an email
  address.
* `invalid-total`, `negative-total`: an unparseable or
  negative recurring total.
* `invalid-billing-period`, `invalid-billing-interval`: a
  period that is not day, week, month, or year, or an interval
  below 1.
* `invalid-date`, `future-date`: an unparseable date, or a
  created date in the future.

Warnings, patterns worth investigating:

* `renewal-due-soon`: an active subscription renewing within
  `--renewal-window` days (default 7).
* `on-hold-long`: a subscription on hold for more than
  `--hold-days` days (default 14), measured from the last
  payment, or the created date when there is none.
* `trial-ending-soon`: a trial ending within `--trial-window`
  days (default 7).
* `trial-ended-still-pending`: a trial ended but the
  subscription is still pending.
* `zero-total-active`: an active subscription charging $0.00.
* `missing-product`: a subscription with no product, so
  nobody can tell what the customer is paying for.
* `duplicate-active-subscription`: the same customer email
  with two active subscriptions for the same product.

The report also prints a subscriptions-by-status table and an
active MRR estimate: each active subscription's total
normalised to a monthly amount (yearly totals divided by 12,
quarterly totals divided by 3, weekly totals times 4.333333),
summed over the active subscriptions with a valid total.

## Usage

```bash
python3 woo_subscription_doctor.py examples/subscriptions.csv --as-of 2026-11-15
```

Captured output:

```
WARNING [renewal-due-soon] SUB-1001: active subscription renews on 2026-11-20, in 5 days
ERROR [past-next-payment] SUB-1002: active subscription renewal was due 2026-11-10, 5 days ago
ERROR [missing-next-payment] SUB-1003: active subscription has no next payment date, so it will never renew
ERROR [missing-payment-method] SUB-1004: active subscription has no saved payment method, so the renewal cannot be charged
WARNING [on-hold-long] SUB-1005: subscription has been on hold for 75 days, since 2026-09-01
ERROR [cancelled-with-future-payment] SUB-1007: cancelled subscription still has a future payment date 2026-12-15
ERROR [duplicate-subscription-id] SUB-1001: subscription id SUB-1001 is listed more than once
WARNING [duplicate-active-subscription] SUB-1001: customer alice@example.com already has an active subscription for Monthly Widget Box
ERROR [invalid-email] SUB-1010: customer email 'not-an-email' is not a valid email address
WARNING [zero-total-active] SUB-1011: active subscription charges $0.00, so it earns nothing each cycle
ERROR [missing-next-payment] SUB-1012: active subscription has no next payment date, so it will never renew
ERROR [trial-ended-no-payment] SUB-1012: trial ended 2026-10-20 but no payment was ever taken
ERROR [negative-total] SUB-1013: recurring total -15.00 is below zero
ERROR [invalid-billing-period] SUB-1013: billing period 'fortnight' is not day, week, month, or year
WARNING [missing-product] SUB-1014: subscription has no product, so nobody can tell what the customer is paying for
WARNING [trial-ending-soon] SUB-1015: trial ends 2026-11-18, in 3 days
ERROR [invalid-total] SUB-1016: total is not a number: 'free'
ERROR [invalid-date] SUB-1016: created date is not a YYYY-MM-DD date: '2026-13-01'

Subscriptions by status:
  active             11 subscriptions
  cancelled          1 subscriptions
  expired            1 subscriptions
  on-hold            1 subscriptions
  pending            1 subscriptions
  pending-cancel     1 subscriptions

Active MRR estimate: $196.51 (8 active subscriptions counted)

Subscriptions: 16, findings: 18, errors: 12, warnings: 6
```

The sample has 16 subscriptions and 18 findings. The story it
tells: one renewal is 5 days overdue, one active subscription
has no next payment date at all, one has no saved payment
method, one subscription has been on hold for 75 days, one
cancelled subscription still carries a future payment date,
one trial ended without a payment, and the same subscription
id appears twice.

Use it as a CI gate: `--check` exits 1 when any error is found,
and 0 otherwise. On the sample above it exits 1:

```bash
python3 woo_subscription_doctor.py examples/subscriptions.csv --as-of 2026-11-15 --check
```

On `examples/clean.csv`, five clean subscriptions, it exits 0:

```

Subscriptions by status:
  active             2 subscriptions
  on-hold            1 subscriptions
  pending            1 subscriptions
  pending-cancel     1 subscriptions

Active MRR estimate: $46.57 (2 active subscriptions counted)

Subscriptions: 5, findings: 0, errors: 0, warnings: 0
All subscriptions clean.
```

With `--strict`, `--check` also fails on warnings: a file with
warnings only (a renewal due in 5 days, a 75-day hold, a trial
ending in 3 days, and a subscription with no product) exits 0
under `--check` and 1 under `--check --strict`. `--json` emits
the summary, the status table, the MRR, and findings as JSON,
and `--out` writes the report to a file.

Tune the windows to your dunning process: `--grace-days 7`
on the sample stops flagging the 5-day-overdue renewal and
drops the findings from 18 to 17.

## Options

| Flag | Meaning |
| --- | --- |
| `--grace-days` | Days past the renewal date before it counts as overdue (default: 1) |
| `--hold-days` | Flag on-hold subscriptions held longer than this (default: 14) |
| `--renewal-window` | Flag renewals due within this many days (default: 7) |
| `--trial-window` | Flag trials ending within this many days (default: 7) |
| `--as-of` | Reference date YYYY-MM-DD for due, hold, and trial checks (default: today) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A renewal due exactly `--grace-days` ago is not flagged; it
  must be strictly more than the grace days overdue. A renewal
  due exactly `--renewal-window` days out is flagged.
* An on-hold subscription with no last payment date is
  measured from its created date instead.
* A cancelled or expired subscription with a past next payment
  date is clean; only a future payment date is an error.
* A pending-cancel subscription with a future payment date is
  clean, since it is supposed to run to the end of its paid
  period.
* The MRR estimate counts only active subscriptions with a
  valid total above zero and a valid period and interval.
  Negative, zero, and unparseable totals are excluded.
* A duplicate active subscription is only a duplicate for the
  same customer email and the same product. The same customer
  with two different products is clean.
* Rows with an unparseable total or date are flagged as errors
  but still count in the subscription totals.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

60 tests, all passing: every rule, error and warning severities,
header aliases and BOM handling, MRR math with Decimal
(monthly, yearly, and quarterly totals), threshold boundaries
and overrides, summary counts, JSON output shape, `--check`
and `--strict` exit codes, and the three sample files with
their exact finding counts.

## License

MIT. See [LICENSE](LICENSE).
