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
from psycopg2 import IntegrityError

from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.payment.tests.common import PaymentCommon


@tagged('post_install', '-at_install')
class TestBraintreeMerchantAccount(PaymentCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.braintree = cls._prepare_provider('braintree')

    def test_rec_name_uses_merchant_account_id(self):
        account = self.env['braintree.merchant.account'].create({
            'merchant_account_id': 'usd-merchant',
            'currency_id': self.currency_usd.id,
            'provider_id': self.braintree.id,
        })
        self.assertEqual(account.display_name, 'usd-merchant')

    def test_currency_provider_mapping_is_unique(self):
        self.env['braintree.merchant.account'].create({
            'merchant_account_id': 'usd-merchant',
            'currency_id': self.currency_usd.id,
            'provider_id': self.braintree.id,
        })
        with self.cr.savepoint(), mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            self.env['braintree.merchant.account'].create({
                'merchant_account_id': 'usd-merchant-duplicate',
                'currency_id': self.currency_usd.id,
                'provider_id': self.braintree.id,
            })
