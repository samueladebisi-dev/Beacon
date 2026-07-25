---
title: Payment failures and declined cards
category: Billing
version: 3
---
# Payment failures and declined cards

## Why a payment fails
Common reasons are an expired card, not enough funds, a card limit, an address mismatch, or the bank blocking an online payment. Some banks require 3-D Secure confirmation for each charge.

## What happens after a failed payment
Cobalt retries the payment automatically 3 times: after 1 day, after 3 days and after 5 days. Each failure sends an email to the billing contact. If all retries fail, the workspace is moved to read-only mode on day 7.

## Read-only mode
In read-only mode members can view and export data but cannot create or edit items. Cobalt keeps your data for 60 days in read-only mode. Updating a valid payment method and paying the open invoice restores full access within 15 minutes.

## Fix a failed payment
Open **Settings > Billing > Payment method**, add or replace the card and choose **Retry payment now**. You can also ask your bank to allow charges from Cobalt.

## Card updater
Cobalt receives updated card numbers and expiry dates from Visa and Mastercard for many cards, so renewals often succeed after a card is reissued.

## Disputes and chargebacks
Please contact billing@cobaltworks.example before starting a chargeback. A chargeback suspends the workspace until it is resolved.

## Invoice payments
Business and Enterprise customers who pay by invoice have 30 days from the invoice date to pay. A late invoice is marked overdue on day 31.
