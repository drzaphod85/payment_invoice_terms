# -*- coding: utf-8 -*-
"""Post-install / uninstall hooks for payment_invoice_terms.

The standard Odoo `payment` module exposes helpers to (de)activate provider
records without us having to touch their state by hand.
"""
from odoo.addons.payment import setup_provider, reset_payment_provider


def post_init_hook(env):
    """Register the 'invoice_terms' provider with the payment framework."""
    setup_provider(env, 'invoice_terms')


def uninstall_hook(env):
    """Reset and disable the 'invoice_terms' provider on uninstall."""
    reset_payment_provider(env, 'invoice_terms')
