# Good first issues

Seeded issues for new contributors. File each one on GitHub with the
`good first issue` and `help wanted` labels.

## 1. Flag subscriptions whose renewal failed more than once

Title: Track repeat failed renewals per customer

Description: The tool flags a renewal that is past due, but it
never counts how many times the same customer has missed a
renewal. Add a warning when a customer email appears on two or
more subscriptions with a past-next-payment error, so a store
can spot the customers whose cards keep failing instead of
treating each missed renewal as a one-off.

Difficulty: Easy

Acceptance criteria: a sample file with two past-due
subscriptions for one customer gets the new warning; a file
with one past-due subscription per customer stays clean; a
test covers both cases; README documents the rule.

## 2. Add a churn-risk score to the summary

Title: Show a churn-risk count per status in the report

Description: The report prints subscriptions by status, but a
store owner wants one number for how much revenue is at risk.
Add a churn-risk line to the text report: the count of active
subscriptions with any error, plus their combined monthly
amount, so the store can see the MRR that will stop if nothing
is fixed.

Difficulty: Medium

Acceptance criteria: the sample file shows 8 at-risk active
subscriptions and their combined monthly amount of $146.53;
the clean file shows 0 at risk; a test checks both values;
README documents the line.

## 3. Support a failed-payments reference file

Title: Let stores cross-check against gateway declines

Description: Add an optional --declines flag that takes a CSV
of gateway decline records (subscription_id, decline_reason).
Flag any audited subscription whose renewal is past due and
appears in the declines file, with the decline reason in the
message, so a store can tell a bank decline from a scheduler
failure at a glance.

Difficulty: Medium

Acceptance criteria: a declines file flags the sample overdue
subscription with its reason; a past-due subscription with no
decline record gets the plain message; a missing declines file
exits 2 with a clear error; a test covers both cases; README
documents the flag.

## 4. Add a dunning follow-up list to the output

Title: Print a plain-text follow-up list for on-hold subscriptions

Description: The report flags on-hold subscriptions one by one,
but a support agent needs a single list to work through. Add an
optional --followup flag that prints a compact list of the
on-hold subscriptions (id, customer email, days held, last
payment date), sorted by days held descending, so the agent can
start with the longest-held subscription first.

Difficulty: Medium

Acceptance criteria: the sample file lists the one on-hold
subscription with 75 days held; a file with no on-hold
subscriptions prints an empty list note; a test checks the
ordering with two on-hold rows; README documents the flag.
