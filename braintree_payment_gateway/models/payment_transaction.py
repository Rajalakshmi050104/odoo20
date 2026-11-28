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
import warnings

from requests.exceptions import RequestException

from odoo import fields, models

from odoo.addons.payment import utils as payment_utils

with warnings.catch_warnings():
    warnings.filterwarnings('ignore', category=DeprecationWarning, module=r'braintree\..*')
    from braintree.exceptions.braintree_error import BraintreeError


class PaymentTransaction(models.Model):
    """Extend payment.transaction with Braintree OTP verification and update handling."""

    _inherit = 'payment.transaction'

    braintree_otp = fields.Char(
        string="Braintree OTP",
        copy=False,
        readonly=True,
        groups='base.group_system',
        help="One-time verification code sent to the customer for Braintree payment confirmation.",
    )
    braintree_otp_verified = fields.Boolean(
        string="Braintree OTP Verified",
        default=False,
        copy=False,
        readonly=True,
        groups='base.group_system',
        help="Whether the customer has verified the OTP for this Braintree transaction.",
    )

    def _get_specific_processing_values(self, processing_values):
        """Include a signed access token for authenticating Braintree RPC requests."""
        if self.provider_code != 'braintree':
            return super()._get_specific_processing_values(processing_values)
        return {
            'access_token': payment_utils.generate_access_token(
                processing_values['reference'], processing_values['partner_id'], env=self.env,
            ),
        }

    def _extract_amount_data(self, payment_data):
        """Extract amount and currency code reported by Braintree processing data."""
        if self.provider_code != 'braintree':
            return super()._extract_amount_data(payment_data)
        return {
            'amount': payment_data.get('amount'),
            'currency_code': payment_data.get('currency_code'),
        }

    def _apply_updates(self, payment_data):
        """Update transaction state and provider reference from Braintree processing data."""
        if self.provider_code != 'braintree':
            super()._apply_updates(payment_data)
            return

        transaction_id = payment_data.get('transaction_id')
        if transaction_id:
            self.provider_reference = transaction_id
        elif not self.provider_reference:
            self.provider_reference = payment_data.get('reference')

        if payment_data.get('status') is True:
            self._set_done()
        else:
            error_msg = payment_data.get('error') or self.env._("Invalid payment status.")
            self._set_error(f"Braintree: {error_msg}")

    def _send_refund_request(self):
        """Override of `payment` to send a refund request to Braintree."""
        if self.provider_code != 'braintree':
            return super()._send_refund_request()

        gateway = self.provider_id._get_braintree_gateway()
        refund_amount = -self.amount if self.operation == 'refund' else self.amount
        try:
            source_tx = self.source_transaction_id or self
            result = gateway.transaction.refund(source_tx.provider_reference, str(refund_amount))
            if result.is_success:
                payment_data = {
                    'reference': self.reference,
                    'transaction_id': result.transaction.id if result.transaction else False,
                    'status': True,
                    'amount': refund_amount,
                    'currency_code': self.currency_id.name,
                }
                self._record(payment_data)
            else:
                self.with_context(payment_safe_write=True)._set_error(f"Braintree: {result.message}")
        except (BraintreeError, RequestException, OSError, ValueError, TypeError) as e:
            self.with_context(payment_safe_write=True)._set_error(f"Braintree: {e!s}")
