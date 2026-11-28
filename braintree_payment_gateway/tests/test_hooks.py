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
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from odoo.addons.braintree_payment_gateway import post_init_hook, uninstall_hook


@tagged('post_install', '-at_install')
class TestHooks(TransactionCase):

    def test_post_init_hook_sets_up_provider(self):
        with patch('odoo.addons.braintree_payment_gateway.setup_provider') as setup_provider:
            post_init_hook(self.env)
        setup_provider.assert_called_once_with(self.env, 'braintree')

    def test_uninstall_hook_resets_provider(self):
        with patch('odoo.addons.braintree_payment_gateway.reset_payment_provider') as reset_provider:
            uninstall_hook(self.env)
        reset_provider.assert_called_once_with(self.env, 'braintree')
