# -*- coding: utf-8 -*-
"""Custom payment provider that mirrors the customer's payment terms.

This provider does not collect funds online; it confirms the order and
generates a customer invoice using the partner's
``property_payment_term_id`` (e.g. *30 Days Net*).
"""
import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class PaymentProvider(models.Model):
    _inherit = 'payment.provider'

    code = fields.Selection(
        selection_add=[('invoice_terms', "Invoice with Customer Terms")],
        ondelete={'invoice_terms': 'set default'},
    )

    # --- Behavior toggles -------------------------------------------------
    require_payment_term = fields.Boolean(
        string="Require Customer Payment Term",
        default=True,
        help="If enabled, the provider is hidden in checkout when the "
             "partner has no payment term configured.",
    )
    enforce_credit_limit = fields.Boolean(
        string="Enforce Credit Limit",
        default=True,
        help="Hide the provider in checkout if the partner's outstanding "
             "credit plus the current order amount exceeds the partner's "
             "credit_limit (when credit_limit > 0).",
    )
    block_on_overdue = fields.Boolean(
        string="Block on Overdue Receivables",
        default=True,
        help="Hide the provider in checkout when the partner has any "
             "overdue receivable journal items.",
    )
    auto_send_invoice = fields.Boolean(
        string="Auto-send Invoice by Email",
        default=False,
        help="When enabled the auto-created invoice is sent to the "
             "customer right away. Otherwise it is posted but not sent.",
    )

    # --- Provider feature flags ------------------------------------------
    def _compute_feature_support_fields(self):
        """Mark our provider as 'token-less, redirect-less, tokenize-less'."""
        res = super()._compute_feature_support_fields()
        for provider in self.filtered(lambda p: p.code == 'invoice_terms'):
            provider.support_tokenization = False
            provider.support_manual_capture = False
            provider.support_refund = False
            provider.support_express_checkout = False
        return res

    def _get_default_payment_method_codes(self):
        """Return the payment-method codes provided natively by us."""
        default_codes = super()._get_default_payment_method_codes()
        if self.code != 'invoice_terms':
            return default_codes
        return ['invoice_terms']

    # --- Compatibility filtering -----------------------------------------
    @api.model
    def _get_compatible_providers(
        self,
        company_id,
        partner_id,
        amount,
        currency_id=None,
        force_tokenization=False,
        is_express_checkout=False,
        is_validation=False,
        **kwargs,
    ):
        """Filter out 'invoice_terms' for partners that should not see it."""
        providers = super()._get_compatible_providers(
            company_id,
            partner_id,
            amount,
            currency_id=currency_id,
            force_tokenization=force_tokenization,
            is_express_checkout=is_express_checkout,
            is_validation=is_validation,
            **kwargs,
        )

        invoice_terms_providers = providers.filtered(
            lambda p: p.code == 'invoice_terms'
        )
        if not invoice_terms_providers:
            return providers

        partner = self.env['res.partner'].browse(partner_id) if partner_id else None
        unsupported = self.env['payment.provider']
        for provider in invoice_terms_providers:
            if not provider._invoice_terms_is_partner_eligible(partner, amount, currency_id):
                unsupported |= provider

        return providers - unsupported

    def _invoice_terms_is_partner_eligible(self, partner, amount, currency_id):
        """Return True when this partner can use the invoice_terms method.

        Centralised here so the same logic can be reused from tests and
        from the order-side sync code.
        """
        self.ensure_one()
        if self.code != 'invoice_terms':
            return True

        # Guests / public users are never eligible.
        # In Odoo 19 `is_public` is a computed boolean field on res.partner
        # (the helper method moved to res.users as `_is_public()`).
        if not partner or partner.is_public:
            _logger.debug("invoice_terms: hidden for public/guest user")
            return False

        # Payment term required and present?
        if self.require_payment_term and not partner.property_payment_term_id:
            _logger.debug(
                "invoice_terms: hidden — partner %s has no payment term",
                partner.display_name,
            )
            return False

        # Credit limit check (only meaningful when > 0).
        if self.enforce_credit_limit and partner.credit_limit:
            current_credit = partner.credit or 0.0
            projected = current_credit + (amount or 0.0)
            if projected > partner.credit_limit:
                _logger.info(
                    "invoice_terms: hidden — partner %s would exceed credit "
                    "limit (%.2f + %.2f > %.2f)",
                    partner.display_name,
                    current_credit, amount or 0.0, partner.credit_limit,
                )
                return False

        # Overdue receivables.
        if self.block_on_overdue and partner._invoice_terms_has_overdue():
            _logger.info(
                "invoice_terms: hidden — partner %s has overdue receivables",
                partner.display_name,
            )
            return False

        return True

    # --- Display -----------------------------------------------------------
    @api.depends('name', 'code')
    @api.depends_context('uid')
    def _compute_display_name(self):
        """Inject the current partner's payment term into the display name.

        Result for our provider becomes "Invoice with Customer Terms — 30
        Days Net" wherever ``display_name`` is shown (forms, breadcrumbs,
        many2one widgets and most QWeb templates that don't already use
        ``name`` directly).
        """
        res = super()._compute_display_name()
        for provider in self.filtered(lambda p: p.code == 'invoice_terms'):
            partner = self.env.user.partner_id
            term = partner and partner.property_payment_term_id
            if term:
                provider.display_name = self.env._(
                    "%(name)s — %(term)s",
                    name=provider.name,
                    term=term.name,
                )
        return res

    def _invoice_terms_display_label(self, partner):
        """Return the dynamic label shown in the checkout for a partner.

        Kept for explicit callers (e.g. controllers / wizards) that have
        a partner reference different from ``self.env.user``.
        """
        self.ensure_one()
        if self.code != 'invoice_terms':
            return self.name
        term = partner and partner.property_payment_term_id
        if term:
            return self.env._("Invoice — %(term)s", term=term.name)
        return self.name


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _invoice_terms_has_overdue(self):
        """Return True if the partner has any overdue receivable line."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        # Look at posted, not-fully-reconciled receivable AML lines whose
        # maturity date has passed.
        domain = [
            ('partner_id', '=', self.id),
            ('account_id.account_type', '=', 'asset_receivable'),
            ('parent_state', '=', 'posted'),
            ('reconciled', '=', False),
            ('date_maturity', '<', today),
            ('amount_residual', '!=', 0.0),
        ]
        return bool(
            self.env['account.move.line'].sudo().search_count(domain, limit=1)
        )
