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
from types import SimpleNamespace
from unittest.mock import patch

import braintree
from braintree.exceptions.authentication_error import AuthenticationError

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.payment.tests.common import PaymentCommon


@tagged('post_install', '-at_install')
class TestPaymentProvider(PaymentCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with patch(
            'odoo.addons.braintree_payment_gateway.models.payment_provider.'
            'PaymentProvider._verify_braintree_credentials',
        ):
            cls.braintree = cls._prepare_provider('braintree', update_values={
                'merchant_id': 'merchant-id',
                'public_key': 'public-key',
                'private_key': 'private-key',
                'default_merchant_account_id': 'default-merchant',
            })

    def test_feature_support_and_defaults(self):
        self.braintree._compute_feature_support_fields()
        self.assertFalse(self.braintree.support_express_checkout)
        self.assertFalse(self.braintree.support_manual_capture)
        self.assertEqual(self.braintree.support_refund, 'none')
        self.assertFalse(self.braintree.support_tokenization)
        self.assertEqual(self.braintree._get_default_payment_method_codes(), {'braintree'})
        self.assertDictEqual(
            self.braintree._get_reset_values(),
            {
                'merchant_id': False,
                'public_key': False,
                'private_key': False,
            },
        )
        self.assertNotEqual(self.dummy_provider._get_default_payment_method_codes(), {'braintree'})
        self.assertDictEqual(self.dummy_provider._get_reset_values(), {})

    def test_multi_currency_requires_default_or_mapping(self):
        with self.assertRaises(ValidationError):
            self.braintree.write({
                'is_multi_currency_enabled': True,
                'default_merchant_account_id': False,
                'merchant_account_ids': [(5, 0, 0)],
            })

    def test_get_merchant_account_for_currency_returns_default_when_disabled(self):
        self.braintree.write({
            'is_multi_currency_enabled': False,
            'default_merchant_account_id': 'default-merchant',
        })
        self.assertEqual(
            self.braintree.get_merchant_account_for_currency('USD'),
            'default-merchant',
        )

    def test_get_merchant_account_for_currency_returns_specific_mapping(self):
        self.braintree.write({
            'is_multi_currency_enabled': True,
            'default_merchant_account_id': 'default-merchant',
            'merchant_account_ids': [(0, 0, {
                'merchant_account_id': 'usd-merchant',
                'currency_id': self.currency_usd.id,
            })],
        })
        self.assertEqual(
            self.braintree.get_merchant_account_for_currency('USD'),
            'usd-merchant',
        )
        self.assertEqual(
            self.braintree.get_merchant_account_for_currency('EUR'),
            'default-merchant',
        )

    def test_get_braintree_gateway_uses_environment_from_is_live(self):
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.models.payment_provider.'
                'braintree.BraintreeGateway',
                return_value='gateway',
            ) as gateway_mock,
            patch(
                'odoo.addons.braintree_payment_gateway.models.payment_provider.'
                'braintree.Configuration',
                return_value='configuration',
            ) as configuration_mock,
        ):
            self.braintree._get_braintree_gateway()
        self.assertEqual(
            configuration_mock.call_args.kwargs['environment'],
            braintree.Environment.Sandbox,
        )
        gateway_mock.assert_called_once_with('configuration')

        configuration_mock.reset_mock()
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.models.payment_provider.'
                'braintree.BraintreeGateway',
                return_value='gateway',
            ),
            patch(
                'odoo.addons.braintree_payment_gateway.models.payment_provider.'
                'braintree.Configuration',
                return_value='configuration',
            ) as prod_conf_mock,
            patch.object(type(self.braintree), '_verify_braintree_credentials'),
        ):
            self.braintree.write({'is_live': True})
            self.braintree._get_braintree_gateway()
        self.assertEqual(
            prod_conf_mock.call_args.kwargs['environment'],
            braintree.Environment.Production,
        )

    def test_verify_braintree_credentials_skips_when_incomplete(self):
        incomplete = self._prepare_provider('braintree')
        incomplete.write({'merchant_id': False, 'public_key': False, 'private_key': False})
        with patch(
            'odoo.addons.braintree_payment_gateway.models.payment_provider.'
            'braintree.BraintreeGateway',
        ) as gateway_mock:
            incomplete._verify_braintree_credentials()
        gateway_mock.assert_not_called()

    def test_verify_braintree_credentials_raises_validation_error_on_failure(self):
        def _raise_auth_error():
            msg = 'bad credentials'
            raise AuthenticationError(msg)

        gateway = SimpleNamespace(client_token=SimpleNamespace(generate=_raise_auth_error))
        with patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway):
            with self.assertRaisesRegex(ValidationError, 'Invalid Braintree credentials'):
                self.braintree._verify_braintree_credentials()

    def test_write_verifies_credentials_when_sensitive_fields_change(self):
        with patch.object(
            type(self.braintree), '_verify_braintree_credentials', autospec=True,
        ) as verify_mock:
            self.braintree.write({'public_key': 'new-public-key'})
        verify_mock.assert_called_once_with(self.braintree)
