# -*- coding: utf-8 -*-
{
    'name': "Payment Provider: Invoice with Customer Terms",
    'summary': "eCommerce payment method that uses the customer's payment terms",
    'author': "Familjen Larsson",
    'website': "https://familjenlarsson.eu",
    'license': 'LGPL-3',
    'category': 'Accounting/Payment Providers',
    'version': '19.0.1.0.0',
    'depends': [
        'payment',
        'website_sale',
        'sale_management',
        'account',
    ],
    'data': [
        'views/payment_provider_views.xml',
        'data/payment_provider_data.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
}
