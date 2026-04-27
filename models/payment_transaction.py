# -*- coding: utf-8 -*-
"""Transaction-level behavior for the invoice_terms provider.

The transaction is short-circuited to ``done`` immediately — there is no
external PSP call. Once done, the standard ``website_sale`` flow
confirms the related sale order. We then create and post a customer
invoice that inherits the partner's payment term.
"""
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    # ------------------------------------------------------------------
    # Rendering / payment-request short-circuit
    # ------------------------------------------------------------------
    def _get_specific_rendering_values(self, processing_values):
        """No redirect URL or hidden form is needed for invoice_terms."""
        res = super()._get_specific_rendering_values(processing_values)
        if self.provider_code != 'invoice_terms':
            return res
        # Tell the JS payment form to call the /payment/status endpoint
        # straight away — the transaction will already be done.
        return {
            'api_url': '/payment/status',
        }

    def _send_payment_request(self):
        """Mark the transaction as done immediately (no online payment)."""
        super()._send_payment_request()
        if self.provider_code != 'invoice_terms':
            return
        _logger.info(
            "invoice_terms: short-circuiting transaction %s as done",
            self.reference,
        )
        # Provider-side reference is just our own reference.
        self.provider_reference = self.reference
        self._set_done()

    # ------------------------------------------------------------------
    # Post-processing: confirm SO, create invoice with partner term
    # ------------------------------------------------------------------
    def _post_process(self):
        """Hook into Odoo 19's post-processing phase.

        `_post_process` runs after a transaction has reached a final
        state (done / cancel / error) — it confirms the linked sale
        order, sends mail templates, etc. It replaces the old
        `_reconcile_after_done` from <= v17.
        """
        # Standard implementation confirms the sale order(s) tied to
        # the transaction. Run it first so SO state is `sale` before
        # we try to invoice.
        res = super()._post_process()
        for tx in self.filtered(
            lambda t: t.provider_code == 'invoice_terms' and t.state == 'done'
        ):
            try:
                tx._invoice_terms_create_invoice()
            except Exception as exc:  # pragma: no cover - safety net
                _logger.exception(
                    "invoice_terms: failed to auto-create invoice for "
                    "transaction %s: %s",
                    tx.reference, exc,
                )
                # Don't raise: the order is already confirmed and the
                # customer has seen the thank-you page. A salesperson
                # can invoice manually.
        return res

    def _invoice_terms_create_invoice(self):
        """Create + post a customer invoice for the SO of this transaction."""
        self.ensure_one()
        sale_orders = self.sale_order_ids.filtered(
            lambda so: so.state in ('sale', 'done')
        )
        if not sale_orders:
            _logger.info(
                "invoice_terms: tx %s has no confirmed sale order yet, "
                "skipping invoice creation",
                self.reference,
            )
            return

        provider = self.provider_id
        for order in sale_orders:
            # Make sure the SO carries the partner's term BEFORE invoicing
            # so the downstream invoice inherits it.
            order._invoice_terms_sync_payment_term()

            invoiceable = order._get_invoiceable_lines() if hasattr(
                order, '_get_invoiceable_lines'
            ) else order.order_line
            if not any(invoiceable):
                _logger.info(
                    "invoice_terms: nothing to invoice on order %s "
                    "(state=%s, lines=%s)",
                    order.name,
                    order.state,
                    [
                        {
                            'product': line.product_id.display_name,
                            'invoice_policy': line.product_id.invoice_policy,
                            'qty_ordered': line.product_uom_qty,
                            'qty_delivered': line.qty_delivered,
                            'qty_invoiced': line.qty_invoiced,
                            'qty_to_invoice': line.qty_to_invoice,
                            'display_type': line.display_type,
                        }
                        for line in order.order_line
                    ],
                )
                continue

            invoices = order._create_invoices()
            invoices.action_post()

            if provider.auto_send_invoice:
                for invoice in invoices:
                    try:
                        invoice.action_invoice_sent()
                    except Exception:  # pragma: no cover
                        _logger.exception(
                            "invoice_terms: could not send invoice %s",
                            invoice.name,
                        )

            _logger.info(
                "invoice_terms: created invoice(s) %s for order %s with "
                "term %s",
                invoices.mapped('name'),
                order.name,
                order.payment_term_id.display_name or '∅',
            )
