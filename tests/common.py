# -*- coding: utf-8 -*-
"""Shared test fixtures for payment_invoice_terms."""
from odoo.tests.common import TransactionCase


class InvoiceTermsCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Provider = cls.env['payment.provider']
        cls.Partner = cls.env['res.partner']
        cls.PaymentTerm = cls.env['account.payment.term']

        # The provider record is seeded by data XML; fetch + enable it
        # for testing.
        cls.provider = cls.env.ref(
            'payment_invoice_terms.payment_provider_invoice_terms'
        )
        cls.provider.write({
            'state': 'test',
            'is_published': True,
        })

        cls.term_30 = cls.env.ref('account.account_payment_term_30days', raise_if_not_found=False)
        if not cls.term_30:
            cls.term_30 = cls.PaymentTerm.create({
                'name': '30 Days Net',
                'line_ids': [(0, 0, {
                    'value': 'percent',
                    'value_amount': 100.0,
                    'nb_days': 30,
                })],
            })

        cls.partner_b2b = cls.Partner.create({
            'name': 'B2B Test Customer',
            'email': 'b2b@example.com',
            'property_payment_term_id': cls.term_30.id,
            'credit_limit': 0.0,
        })

        cls.partner_no_term = cls.Partner.create({
            'name': 'No Term Customer',
            'email': 'noterm@example.com',
        })

        cls.partner_overlimit = cls.Partner.create({
            'name': 'Over Limit Customer',
            'email': 'over@example.com',
            'property_payment_term_id': cls.term_30.id,
            'credit_limit': 100.0,
        })
