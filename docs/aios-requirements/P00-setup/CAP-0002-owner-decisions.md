---
id: CAP-0002
phase: 0
title: Record the owner's answers
status: draft
owner_plugin: docs/DECISIONS.md
priority: must
---

## Requirements

REQ-0002.01 (F, must) Before spec phase 1 starts, the system shall hold one written answer for each Section 2 question R1 through R12. An unanswered question shall use the default written in that section.

REQ-0002.02 (V, must) The answer for remote use shall keep remote calls off until the owner turns them on for a named role.

REQ-0002.03 (S, must) The answer for forbidden actions shall include deleting outside the sandbox, using sudo, making a payment, and sending a message without confirmation.

REQ-0002.04 (U, must) The owner shall be able to reject any recorded default before spec phase 1 starts, and the record shall show the old value and the replacement.

REQ-0002.05 (P, should) A person shall be able to find the answer for any one of R1 through R12 by opening one decision record, without reading the whole specification.

## Acceptance tests

AT-0002.01 Open the decision record and find one row each for R1 through R12. A row that the owner did not answer is marked as the Section 2 default.

AT-0002.02 The remote-use row says remote fallback is off. A config read of the same switch agrees with that row.

AT-0002.03 The forbidden-actions row names deletion outside the sandbox, sudo, payments, and unconfirmed sending.

AT-0002.04 Change one default in review, for example the wake-word name. The record keeps the previous value, the new value, and the date.

AT-0002.05 A reader names an R number and reaches its answer from the decision record alone.

## Innovation cards

None. These are records, not a new method.

## Open questions

The product decision record already stored defaults on 2026-10-28 in the `aios` repo. This draft does not copy those rows into Voice OS. Confirm that the `aios` record remains the one that counts.

R4's default name is Atlas, with the wake word "Hey Atlas". Voice OS on this desktop currently speaks as Ryan. That voice belongs to Voice OS, not to this requirement, unless you want one name for both.

## Change log

- 2026-10-29: drafted from Section 2. Not reviewed.
