# -*- coding: utf-8 -*-
"""Unit tests for the compatibility filter of `invoice_terms`."""
from odoo.tests import tagged

from .common import InvoiceTermsCommon


@tagged('post_install', '-at_install')
class TestInvoiceTermsCompat(InvoiceTermsCommon):

    def _get_compatible(self, partner, amount):
        return self.Provider._get_compatible_providers(
            company_id=self.env.company.id,
            partner_id=partner.id,
            amount=amount,
            currency_id=self.env.company.currency_id.id,
        )

    def test_visible_for_b2b_with_term(self):
        compat = self._get_compatible(self.partner_b2b, 50.0)
        self.assertIn(
            self.provider, compat,
            "Logged-in B2B customer with payment term should see the method",
        )

    def test_hidden_for_partner_without_term(self):
        compat = self._get_compatible(self.partner_no_term, 50.0)
        self.assertNotIn(
            self.provider, compat,
            "Customer without payment term should NOT see the method",
        )

    def test_hidden_for_public_user(self):
        public = self.env.ref('base.public_partner', raise_if_not_found=False)
        if not public:
            self.skipTest("base.public_partner not present in this DB")
        compat = self._get_compatible(public, 50.0)
        self.assertNotIn(
            self.provider, compat,
            "Public/guest user must never see the method",
        )

    def test_hidden_when_credit_limit_exceeded(self):
        # The fixture partner_overlimit has credit_limit=100. An order of
        # 250 alone is enough to push them over.
        compat = self._get_compatible(self.partner_overlimit, 250.0)
        self.assertNotIn(
            self.provider, compat,
            "Customer above credit limit should NOT see the method",
        )

    def test_visible_when_under_credit_limit(self):
        compat = self._get_compatible(self.partner_overlimit, 50.0)
        self.assertIn(
            self.provider, compat,
            "Customer below credit limit should still see the method",
        )

    def test_credit_limit_check_can_be_disabled(self):
        self.provider.enforce_credit_limit = False
        compat = self._get_compatible(self.partner_overlimit, 250.0)
        self.assertIn(
            self.provider, compat,
            "Disabling enforce_credit_limit must allow large orders",
        )

    def test_dynamic_label(self):
        label = self.provider._invoice_terms_display_label(self.partner_b2b)
        self.assertIn(
            self.term_30.name, label,
            "Dynamic label should include the partner's payment term name",
        )
