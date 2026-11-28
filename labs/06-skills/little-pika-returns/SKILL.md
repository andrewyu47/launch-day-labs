---
name: little-pika-returns
description: ""   # TODO 1: what this skill does and when Claude should use it
---

# Little Pika Gear Co. returns

Pika return procedure v1.

1. For each item the customer names, run `python3 scripts/check_return.py <order_id> <sku>` from this folder. If you do not have the SKU, run the script with only the order id. It prints one line for every item on the order, with its name.
2. Do not decide eligibility yourself; use the script's output.
3. Reply in two or three sentences: what can be returned, what cannot and why, and the next step (a prepaid label by email within one business day).

For the policy wording, see POLICY.md.
