# Payment Provider: Invoice with Customer Terms

Adds a custom **payment provider** to Odoo 19 eCommerce that does not
collect funds online. Instead it confirms the sale order and creates a
posted customer invoice using the **partner's payment term**
(`res.partner.property_payment_term_id`, e.g. *30 Days Net*).

## Features

- Visible in the eCommerce checkout only for **logged-in B2B customers**
  who have a payment term set on their record.
- Optional **credit-limit** gating (`res.partner.credit_limit`).
- Optional **overdue-receivables** gating (any open AML past
  `date_maturity`).
- Optional **auto-send** of the resulting invoice by e-mail.
- Dynamic checkout label — the provider shows up as
  *"Invoice — 30 Days Net"* (the actual term name).

## Installation

1. Drop this folder into your Odoo addons path
   (e.g. `addons/payment_invoice_terms`).
2. Update the apps list and install **Payment Provider: Invoice with
   Customer Terms**.
3. Open *Accounting → Configuration → Payment Providers*, find
   **Invoice with Customer Terms**, set its state to *Enabled* and
   make sure it is *Published*.

## Configuration

On the Payment Provider form, the **Customer Terms** tab exposes:

| Field | Default | Effect |
|-------|---------|--------|
| Require Customer Payment Term | True | Hide the method when the partner has no term |
| Enforce Credit Limit | True | Hide when partner credit + order > credit_limit |
| Block on Overdue Receivables | True | Hide when partner has any overdue invoice |
| Auto-send Invoice by Email | False | Send the auto-created invoice to the customer right away |

## Compatibility notes

### `sale_invoice_policy_extended` (OCA)

When OCA's
[`sale_invoice_policy_extended`](https://github.com/OCA/sale-workflow)
is also installed, the SO's `invoice_policy` field overrides the
product's `invoice_policy`. If a customer's `default_invoice_policy`
(or the company-wide default) is `delivery`, the SO created at
checkout will inherit that and **no invoice will be auto-created**
until the order is delivered — which is correct B2B behavior, but may
not be what you want for `payment_invoice_terms`.

**Recommendation:** for B2B partners that should always be invoiced on
order, set `Default Invoicing Policy = Ordered quantities` on the
partner record. Or set the company-wide default via
*Sales → Configuration → Settings → Invoicing Policy*.

## Manual QA checklist

1. Log in as a portal user whose partner has *30 Days Net*.
2. Add a product to the cart, proceed to `/shop/checkout`.
3. On `/shop/payment` the method **Invoice — 30 Days Net** should appear.
4. Confirm — you should land on the thank-you page.
5. In the backend, the SO is *Sales Order* (not *Quotation*) and the
   invoice tied to it is *Posted* with payment term *30 Days Net*.
6. Repeat as a partner without a term → method must be hidden.

## Tests

```
odoo-bin -d <db> -i payment_invoice_terms --test-tags payment_invoice_terms --stop-after-init
```

## License

LGPL-3
