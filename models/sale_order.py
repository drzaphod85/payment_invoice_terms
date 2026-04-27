# -*- coding: utf-8 -*-
"""Sale-order helpers for the invoice_terms provider.

The invoice that is auto-created after checkout inherits its payment term
from the sale order. We make sure the SO's ``payment_term_id`` matches
the partner's ``property_payment_term_id`` whenever the customer is
about to use the invoice_terms provider.
"""
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _invoice_terms_sync_payment_term(self):
        """Copy the partner's payment term onto the SO if needed."""
        for order in self:
            partner = order.partner_invoice_id or order.partner_id
            term = partner and partner.property_payment_term_id
            if term and order.payment_term_id != term:
                _logger.info(
                    "invoice_terms: setting payment_term_id=%s on order %s "
                    "(partner=%s)",
                    term.name, order.name, partner.display_name,
                )
                order.payment_term_id = term

    def _create_payment_transaction(self, vals):
        """Sync the payment term whenever a tx is created with our provider."""
        tx = super()._create_payment_transaction(vals)
        for order in self:
            provider = tx.provider_id if len(tx) == 1 else tx.mapped('provider_id')
            if provider and any(p.code == 'invoice_terms' for p in provider):
                order._invoice_terms_sync_payment_term()
        return tx
