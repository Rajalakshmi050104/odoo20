#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#############################################################################
{
    'name': 'Braintree Payment Gateway',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Payment Providers',
    'summary': 'Accept online payments securely with Braintree in Odoo 20',
    'author': 'Cybrosys Techno Solutions',
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': 'https://www.cybrosys.com',
    'depends': ['payment', 'mail'],
    'data': [
        'security/ir.access.csv',
        'views/braintree_templates.xml',
        'views/payment_provider_views.xml',
        'data/payment_provider_data.xml',
        'data/payment_method_data.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'braintree_payment_gateway/static/src/interactions/payment_form.js',
            'braintree_payment_gateway/static/src/xml/inline_form.xml',
        ],
    },
    'external_dependencies': {
        'python': ['braintree'],
    },
    'images': ['static/description/banner.jpg'],
    'license': 'LGPL-3',
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
}
