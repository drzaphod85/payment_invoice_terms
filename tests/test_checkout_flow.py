# -*- coding: utf-8 -*-
"""End-to-end style test: confirm a SO via the invoice_terms provider
and verify the resulting invoice carries the partner's payment term.

This test does not drive a browser. It exercises the same Python entry
points the website_sale checkout uses to validate a transaction.
"""
from odoo.tests import tagged

from .common import InvoiceTermsCommon


@tagged('post_install', '-at_install')
class TestInvoiceTermsCheckoutFlow(InvoiceTermsCommon):

    def setUp(self):
        super().setUp()
        # A simple sellable product. `invoice_policy='order'` ensures the
        # PRODUCT-level policy is order-based.
        self.product = self.env['product.product'].create({
            'name': 'Test Product',
            'type': 'consu',
            'list_price': 120.0,
            'invoice_policy': 'order',
            'taxes_id': [(5, 0, 0)],
        })

        so_vals = {
            'partner_id': self.partner_b2b.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 1.0,
                'price_unit': 120.0,
            })],
        }
        # If OCA's `sale_invoice_policy_extended` is installed it adds a
        # SO-level `invoice_policy` field that WINS over the product's
        # policy in `_compute_qty_to_invoice`. Set it to 'order' so the
        # test passes regardless of system defaults / partner defaults.
        # If the field is not present (module not installed), nothing
        # happens — vanilla Odoo just uses the product policy.
        if 'invoice_policy' in self.env['sale.order']._fields:
            so_vals['invoice_policy'] = 'order'

        self.sale_order = self.env['sale.order'].create(so_vals)

    def _create_transaction(self):
        method = self.env.ref(
            'payment_invoice_terms.payment_method_invoice_terms'
        )
        return self.env['payment.transaction'].create({
            'provider_id': self.provider.id,
            'payment_method_id': method.id,
            'reference': 'TEST-INVTERMS-1',
            'amount': self.sale_order.amount_total,
            'currency_id': self.sale_order.currency_id.id,
            'partner_id': self.partner_b2b.id,
            'sale_order_ids': [(6, 0, [self.sale_order.id])],
        })

    def test_full_flow_creates_invoice_with_partner_term(self):
        tx = self._create_transaction()

        # Drive the same path the controller would in Odoo 19.
        tx._send_payment_request()
        # `_post_process` is what confirms the SO and triggers our
        # invoice hook (replaces the old `_reconcile_after_done`).
        tx._post_process()

        self.assertEqual(tx.state, 'done')
        self.assertIn(self.sale_order.state, ('sale', 'done'),
                      "Sale order should have been confirmed")
        self.assertEqual(
            self.sale_order.payment_term_id, self.term_30,
            "SO payment term should be synced from the partner",
        )

        invoices = self.sale_order.invoice_ids
        # Build a rich diagnostic string used only on failure.
        line = self.sale_order.order_line[:1]
        diag = (
            f"SO state={self.sale_order.state} | "
            f"line.product.invoice_policy="
            f"{line.product_id.invoice_policy if line else '?'} | "
            f"line.qty_ordered="
            f"{line.product_uom_qty if line else '?'} | "
            f"line.qty_delivered="
            f"{line.qty_delivered if line else '?'} | "
            f"line.qty_to_invoice="
            f"{line.qty_to_invoice if line else '?'}"
        )
        self.assertTrue(invoices, f"An invoice must have been created. {diag}")
        self.assertTrue(
            all(inv.invoice_payment_term_id == self.term_30 for inv in invoices),
            "Every invoice must inherit the partner's payment term",
        )
        self.assertTrue(
            all(inv.state == 'posted' for inv in invoices),
            "Invoices should be posted, not draft",
        )
