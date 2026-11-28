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

from odoo.tests import tagged

from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment.tests.common import PaymentCommon


@tagged('post_install', '-at_install')
class TestPaymentTransaction(PaymentCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.braintree = cls._prepare_provider('braintree')
        cls.provider = cls.braintree
        cls.payment_method = cls.env.ref(
            'braintree_payment_gateway.payment_method_braintree',
        )
        cls.payment_method_id = cls.payment_method.id
        cls.payment_method_code = cls.payment_method.code
        cls.currency = cls.currency_usd
        cls.amount = 42.5
        cls.reference = 'BT-TEST-REF'

    def test_specific_processing_values_returns_valid_access_token(self):
        tx = self._create_transaction('direct')
        values = tx._get_specific_processing_values({
            'reference': tx.reference,
            'partner_id': tx.partner_id.id,
        })
        self.assertIn('access_token', values)
        self.assertEqual(
            values['access_token'],
            payment_utils.generate_access_token(
                tx.reference, tx.partner_id.id, env=self.env,
            ),
        )

    def test_extract_amount_data_returns_braintree_amount_and_currency(self):
        tx = self._create_transaction('direct')
        self.assertDictEqual(
            tx._extract_amount_data({
                'amount': '42.50',
                'currency_code': 'USD',
            }),
            {
                'amount': '42.50',
                'currency_code': 'USD',
            },
        )

    def test_apply_updates_sets_done_for_success_status(self):
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True)._apply_updates({
            'status': True,
            'transaction_id': 'bt-success',
            'reference': tx.reference,
        })
        self.assertEqual(tx.state, 'done')
        self.assertEqual(tx.provider_reference, 'bt-success')

    def test_apply_updates_uses_reference_when_transaction_id_missing(self):
        tx = self._create_transaction('direct')
        with patch.object(type(tx), '_set_done', autospec=True) as set_done_mock:
            tx.with_context(payment_safe_write=True)._apply_updates({
                'status': True,
                'reference': 'fallback-ref',
            })
        set_done_mock.assert_called_once_with(tx)
        self.assertEqual(tx.provider_reference, 'fallback-ref')

    def test_apply_updates_sets_error_for_failed_status(self):
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True)._apply_updates({
            'status': False,
            'error': 'Card declined',
            'reference': tx.reference,
        })
        self.assertEqual(tx.state, 'error')
        self.assertIn('Card declined', tx.state_message)

    def test_non_braintree_tx_delegates_to_super(self):
        tx = self._create_transaction(
            'direct',
            reference='DUMMY-FALLBACK-REF',
            provider_id=self.dummy_provider.id,
            provider_code=self.dummy_provider.code,
            payment_method_id=self.dummy_payment_method.id,
        )
        self.assertDictEqual(
            tx._get_specific_processing_values({
                'reference': tx.reference,
                'partner_id': tx.partner_id.id,
            }),
            {},
        )
        self.assertDictEqual(tx._extract_amount_data({'amount': '10.00', 'currency_code': 'USD'}), {})
        tx.with_context(payment_safe_write=True)._apply_updates({'status': True})
        self.assertEqual(tx.state, 'draft')

    def test_send_refund_request_success(self):
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({'provider_reference': 'bt-tx-123'})
        fake_result = SimpleNamespace(
            is_success=True,
            transaction=SimpleNamespace(id='bt-refund-456'),
        )
        gateway = SimpleNamespace(
            transaction=SimpleNamespace(refund=lambda ref, amt: fake_result),
        )
        with patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway):
            tx._send_refund_request()
        payment_data = self.env['payment.data'].search([('transaction_id', '=', tx.id)], limit=1)
        self.assertTrue(payment_data)
        self.assertEqual(payment_data.payload.get('transaction_id'), 'bt-refund-456')
        self.assertEqual(payment_data.payload.get('reference'), tx.reference)
        self.assertTrue(payment_data.payload.get('status'))

    def test_send_refund_request_failure(self):
        tx = self._create_transaction('direct')
        tx.with_context(payment_safe_write=True).write({'provider_reference': 'bt-tx-123'})
        fake_result = SimpleNamespace(
            is_success=False,
            message='Transaction already refunded',
            transaction=None,
        )
        gateway = SimpleNamespace(
            transaction=SimpleNamespace(refund=lambda ref, amt: fake_result),
        )
        with patch.object(type(self.braintree), '_get_braintree_gateway', return_value=gateway):
            tx._send_refund_request()
        self.assertEqual(tx.state, 'error')
        self.assertIn('Transaction already refunded', tx.state_message)
