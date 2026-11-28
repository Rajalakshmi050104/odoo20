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

from braintree.exceptions.authentication_error import AuthenticationError
from braintree.exceptions.authorization_error import AuthorizationError

from odoo.http import Response
from odoo.tests import tagged

from odoo.addons.braintree_payment_gateway.controllers.braintree_payment_gateway import (
    BraintreeController,
)
from odoo.addons.payment.tests.common import PaymentCommon


class FakeClientToken:

    def __init__(self):
        self.params = None

    def generate(self, params=None):
        self.params = params
        return 'client-token'


class FakeGateway:

    def __init__(self):
        self.client_token = FakeClientToken()
        self.transaction = SimpleNamespace(sale=self.sale)
        self.sale_data = None
        self.sale_result = SimpleNamespace(
            is_success=True,
            transaction=SimpleNamespace(id='bt-transaction'),
            message='',
            errors=None,
        )

    def sale(self, sale_data):
        self.sale_data = sale_data
        return self.sale_result


@tagged('post_install', '-at_install')
class TestBraintreeController(PaymentCommon):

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
        cls.provider = cls.braintree
        cls.payment_method = cls.env.ref(
            'braintree_payment_gateway.payment_method_braintree',
        )
        cls.payment_method_id = cls.payment_method.id
        cls.payment_method_code = cls.payment_method.code
        cls.currency = cls.currency_usd
        cls.amount = 42.5
        cls.reference = 'BT-CTRL-REF'
        cls.controller = BraintreeController()

    def setUp(self):
        super().setUp()
        self.startPatcher(
            patch(
                'odoo.addons.payment.utils.generate_access_token',
                new=self._generate_test_access_token,
            ),
        )

    def _token_for(self, tx):
        return self._generate_test_access_token(tx.reference, tx.partner_id.id)

    def test_send_otp_stores_code_and_sends_email(self):
        tx = self._create_transaction('direct')
        tx.partner_id.email = 'customer@example.com'
        sent_mails = []

        class FakeMail:
            def __init__(self, values):
                self.values = values

            def send(self):
                sent_mails.append(self.values)

        def _fake_mail_create(vals):
            return FakeMail(vals)

        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(
                type(self.env['mail.mail']),
                'create',
                side_effect=_fake_mail_create,
            ),
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.secrets.randbelow',
                return_value=23456,
            ),
        ):
            result = self.controller.braintree_send_otp(
                tx.reference, access_token=self._token_for(tx),
            )
        self.assertDictEqual(result, {'status': True})
        self.assertEqual(tx.braintree_otp, '123456')
        self.assertFalse(tx.braintree_otp_verified)
        self.assertEqual(len(sent_mails), 1)
        self.assertEqual(sent_mails[0]['email_to'], 'customer@example.com')

    def test_send_otp_rejects_missing_or_invalid_access_token(self):
        tx = self._create_transaction('direct')
        fake_request = SimpleNamespace(env=self.env)
        with patch(
            'odoo.addons.braintree_payment_gateway.controllers.'
            'braintree_payment_gateway.request',
            fake_request,
        ):
            missing_res = self.controller.braintree_send_otp('missing-reference')
            bad_tok_res = self.controller.braintree_send_otp(tx.reference, access_token='bad')
        self.assertFalse(missing_res['status'])
        self.assertIn('not found', missing_res['error'].lower())
        self.assertFalse(bad_tok_res['status'])
        self.assertIn('access token', bad_tok_res['error'].lower())

    def test_verify_otp_accepts_once_and_prevents_replay(self):
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({
            'braintree_otp': '654321',
            'braintree_otp_verified': False,
        })
        fake_request = SimpleNamespace(env=self.env)
        token = self._token_for(tx)
        with patch(
            'odoo.addons.braintree_payment_gateway.controllers.'
            'braintree_payment_gateway.request',
            fake_request,
        ):
            bad_res = self.controller.braintree_verify_otp(tx.reference, '000000', access_token=token)
            ok_res = self.controller.braintree_verify_otp(tx.reference, '654321', access_token=token)
            replay_res = self.controller.braintree_verify_otp(tx.reference, '654321', access_token=token)
        self.assertFalse(bad_res['status'])
        self.assertDictEqual(ok_res, {'status': True})
        self.assertTrue(tx.braintree_otp_verified)
        self.assertFalse(tx.braintree_otp)
        self.assertFalse(replay_res['status'])

    def test_get_token_generates_client_token_with_merchant_account(self):
        tx = self._create_transaction('direct')
        gateway = FakeGateway()
        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
        ):
            result = self.controller.braintree_get_token(
                self.braintree.id,
                self.currency_usd.id,
                tx.reference,
                access_token=self._token_for(tx),
            )
        self.assertTrue(result['status'])
        self.assertEqual(result['token'], 'client-token')
        self.assertEqual(result['merchant_account_id'], 'default-merchant')
        self.assertEqual(gateway.client_token.params, {
            'merchant_account_id': 'default-merchant',
        })

    def test_get_token_handles_braintree_error(self):
        tx = self._create_transaction('direct')

        def _raise_bt_error(params=None):
            msg = 'invalid key'
            raise AuthenticationError(msg)

        gateway = SimpleNamespace(client_token=SimpleNamespace(generate=_raise_bt_error))
        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
        ):
            result = self.controller.braintree_get_token(
                self.braintree.id,
                self.currency_usd.id,
                tx.reference,
                access_token=self._token_for(tx),
            )
        self.assertFalse(result['status'])
        self.assertIn('invalid key', result['error'])

    def test_process_payment_requires_otp_verification(self):
        tx = self._create_transaction('direct')
        fake_request = SimpleNamespace(env=self.env)
        with patch(
            'odoo.addons.braintree_payment_gateway.controllers.'
            'braintree_payment_gateway.request',
            fake_request,
        ):
            result = self.controller.braintree_process_payment(
                {'nonce': 'fake-nonce'},
                {'reference': tx.reference},
                access_token=self._token_for(tx),
            )
        self.assertFalse(result['success'])
        self.assertIn('OTP verification is required', result['error'])

    def test_process_payment_sends_sale_and_processes_success(self):
        self._disable_process_patcher()
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({'braintree_otp_verified': True})
        gateway = FakeGateway()
        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
            patch.object(type(tx), '_try_post_process', autospec=True) as post_process_mock,
        ):
            result = self.controller.braintree_process_payment(
                {'nonce': 'fake-nonce'},
                {'reference': tx.reference},
                access_token=self._token_for(tx),
            )
        self.assertTrue(result['success'])
        self.assertEqual(result['redirect_url'], '/payment/status')
        self.assertEqual(gateway.sale_data['payment_method_nonce'], 'fake-nonce')
        self.assertEqual(gateway.sale_data['merchant_account_id'], 'default-merchant')
        self.assertEqual(tx.state, 'done')
        self.assertEqual(tx.provider_reference, 'bt-transaction')
        post_process_mock.assert_called_once_with(tx)

    def test_process_payment_handles_failed_sale(self):
        self._disable_process_patcher()
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({'braintree_otp_verified': True})
        gateway = FakeGateway()
        gateway.sale_result = SimpleNamespace(
            is_success=False,
            transaction=None,
            message='Do Not Honor',
            errors=SimpleNamespace(deep_errors=[SimpleNamespace(message='Insufficient funds')]),
        )
        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
        ):
            result = self.controller.braintree_process_payment(
                {'nonce': 'fake-nonce'},
                {'reference': tx.reference},
                access_token=self._token_for(tx),
            )
        self.assertFalse(result['success'])
        self.assertEqual(tx.state, 'error')
        self.assertIn('Do Not Honor', result['error'])
        self.assertIn('Insufficient funds', result['error'])

    def test_process_payment_handles_empty_authorization_error(self):
        self._disable_process_patcher()
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({'braintree_otp_verified': True})

        def _raise_authz(_sale_data):
            raise AuthorizationError(None)

        gateway = SimpleNamespace(transaction=SimpleNamespace(sale=_raise_authz))
        fake_request = SimpleNamespace(env=self.env)
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
        ):
            result = self.controller.braintree_process_payment(
                {'nonce': 'fake-nonce'},
                {'reference': tx.reference},
                access_token=self._token_for(tx),
            )
        self.assertFalse(result['success'])
        self.assertEqual(tx.state, 'error')
        self.assertNotEqual(result['error'], 'None')
        self.assertIn('Merchant Account ID', result['error'])

    def test_process_payment_returns_error_when_reference_missing(self):
        fake_request = SimpleNamespace(env=self.env)
        with patch(
            'odoo.addons.braintree_payment_gateway.controllers.'
            'braintree_payment_gateway.request',
            fake_request,
        ):
            result = self.controller.braintree_process_payment(
                {'nonce': 'fake-nonce'},
                {},
            )
        self.assertFalse(result['success'])
        self.assertIn('Missing transaction reference', result['error'])

    def test_webhook_ping(self):
        fake_request = SimpleNamespace(
            env=self.env,
            make_response=lambda body, *a, **kw: Response(body, status=kw.get('status', 200)),
        )
        with patch(
            'odoo.addons.braintree_payment_gateway.controllers.'
            'braintree_payment_gateway.request',
            fake_request,
        ):
            resp = self.controller.braintree_webhook()
        self.assertEqual(resp.status_code, 200)

    def test_webhook_with_signature(self):
        fake_notification = SimpleNamespace(kind='check', timestamp='2026-11-20')
        gateway = SimpleNamespace(
            webhook_notification=SimpleNamespace(parse=lambda sig, pay: fake_notification),
        )
        fake_request = SimpleNamespace(
            env=self.env,
            make_response=lambda body, *a, **kw: Response(body, status=kw.get('status', 200)),
        )
        with (
            patch(
                'odoo.addons.braintree_payment_gateway.controllers.'
                'braintree_payment_gateway.request',
                fake_request,
            ),
            patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway),
        ):
            resp = self.controller.braintree_webhook(
                bt_signature='sig',
                bt_payload='payload',
            )
        self.assertEqual(resp.status_code, 200)
