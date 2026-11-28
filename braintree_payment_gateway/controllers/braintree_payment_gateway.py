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
import logging
import secrets
import warnings

from markupsafe import escape
from requests.exceptions import RequestException

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.payment import utils as payment_utils

with warnings.catch_warnings():
    warnings.filterwarnings('ignore', category=DeprecationWarning, module=r'braintree\..*')
    from braintree.exceptions.braintree_error import BraintreeError

_logger = logging.getLogger(__name__)


class BraintreeController(http.Controller):
    """Handle Braintree client token generation, OTP verification, and payment capture."""

    def _get_verified_transaction(self, reference, access_token):
        """Look up a Braintree transaction by reference and validate its signed access token."""
        if not reference:
            return None, request.env._("Missing transaction reference.")
        tx_sudo = request.env['payment.transaction'].sudo().search(
            [('reference', '=', reference), ('provider_code', '=', 'braintree')],
            limit=1,
        )
        if not tx_sudo:
            return None, request.env._("Transaction not found.")
        if not access_token or not payment_utils.check_access_token(
            access_token, tx_sudo.reference, tx_sudo.partner_id.id,
        ):
            return None, request.env._("Invalid transaction access token.")
        return tx_sudo, None

    @http.route('/payment/braintree/send_otp', type='jsonrpc', auth='public')
    def braintree_send_otp(self, reference, email=None, access_token=None):
        """Generate a 6-digit OTP on the transaction and email it to the customer."""
        tx_sudo, error = self._get_verified_transaction(reference, access_token)
        if error:
            return {'status': False, 'error': error}

        recipient_email = (email or tx_sudo.partner_id.email or '').strip()
        if not recipient_email or '@' not in recipient_email:
            return {
                'status': False,
                'error': request.env._("Please provide a valid email address to receive the OTP."),
            }

        otp = f"{secrets.randbelow(900000) + 100000}"
        tx_sudo.with_context(payment_safe_write=True).write({
            'braintree_otp': otp,
            'braintree_otp_verified': False,
        })

        escaped_ref = escape(tx_sudo.reference)
        escaped_otp = escape(otp)
        subject = request.env._("Payment Verification Code")
        body_html = (
            '<div style="font-family: Arial, sans-serif; padding: 20px; border: 1px solid #ddd;'
            ' border-radius: 8px;">'
            '<h2 style="color: #333;">Verification Code</h2>'
            '<p>Hello,</p>'
            f'<p>Your verification code for payment reference <b>{escaped_ref}</b> is:</p>'
            '<div style="font-size: 24px; font-weight: bold; color: #0d6efd; padding: 10px;'
            f' background: #f8f9fa; display: inline-block; border-radius: 4px;">{escaped_otp}</div>'
            '<p style="margin-top: 20px; color: #666; font-size: 12px;">'
            'If you did not request this code, please ignore this email.</p>'
            '</div>'
        )
        try:
            mail = request.env['mail.mail'].sudo().create({
                'subject': subject,
                'body_html': body_html,
                'email_to': recipient_email,
            })
            mail.send()
        except (UserError, OSError, ValueError):
            _logger.exception("Failed to send Braintree OTP email for transaction %s.", tx_sudo.reference)
            return {
                'status': False,
                'error': request.env._("Failed to send verification email. Please try again."),
            }

        return {'status': True}

    @http.route('/payment/braintree/verify_otp', type='jsonrpc', auth='public')
    def braintree_verify_otp(self, reference, otp, access_token=None):
        """Verify the submitted 6-digit OTP against the code stored on the transaction."""
        tx_sudo, error = self._get_verified_transaction(reference, access_token)
        if error:
            return {'status': False, 'error': error}

        submitted_otp = str(otp or '').strip()
        if tx_sudo.braintree_otp and submitted_otp and secrets.compare_digest(
            tx_sudo.braintree_otp, submitted_otp,
        ):
            tx_sudo.with_context(payment_safe_write=True).write({
                'braintree_otp_verified': True,
                'braintree_otp': False,
            })
            return {'status': True}

        return {
            'status': False,
            'error': request.env._("Invalid OTP code. Please check and try again."),
        }

    @http.route('/payment/braintree/get_token', type='jsonrpc', auth='public')
    def braintree_get_token(
        self,
        provider_id=None,
        currency_id=None,
        reference=None,
        access_token=None,
        acquirer_id=None,
        **kwargs,
    ):
        """Generate a Braintree client token for the Drop-in UI of a verified transaction."""
        target_provider_id = provider_id if provider_id is not None else acquirer_id
        if target_provider_id is None:
            target_provider_id = kwargs.get('provider_id') or kwargs.get('acquirer_id')

        tx_sudo, error = self._get_verified_transaction(reference, access_token)
        if error:
            return {'status': False, 'error': error}

        try:
            raw_provider_id = (
                target_provider_id[0]
                if isinstance(target_provider_id, list)
                else target_provider_id
            )
            provider_id_val = int(raw_provider_id)
        except (ValueError, TypeError, IndexError):
            return {'status': False, 'error': request.env._("Invalid payment provider ID.")}

        provider_sudo = request.env['payment.provider'].sudo().browse(provider_id_val).exists()
        if not provider_sudo or provider_sudo != tx_sudo.provider_id:
            return {'status': False, 'error': request.env._("Payment provider not found.")}

        if currency_id:
            try:
                raw_currency_id = currency_id[0] if isinstance(currency_id, list) else currency_id
                currency = request.env['res.currency'].sudo().browse(int(raw_currency_id)).exists()
            except (ValueError, TypeError, IndexError):
                currency = tx_sudo.currency_id
        else:
            currency = tx_sudo.currency_id

        currency = currency or request.env.company.currency_id
        merchant_acct = provider_sudo.get_merchant_account_for_currency(currency.name)
        params = {'merchant_account_id': merchant_acct} if merchant_acct else {}

        try:
            gateway = provider_sudo._get_braintree_gateway()
            token = gateway.client_token.generate(params)
        except (
            BraintreeError,
            RequestException,
            OSError,
            ValueError,
            TypeError,
        ) as err:
            message = provider_sudo._format_braintree_error(err)
            _logger.warning("Failed to generate Braintree client token: %s", message)
            return {'status': False, 'error': message}

        return {
            'status': True,
            'token': token,
            'merchant_account_id': merchant_acct or False,
            'partner_email': tx_sudo.partner_id.email or '',
        }

    @http.route('/payment/braintree/process_payment', type='jsonrpc', auth='public')
    def braintree_process_payment(self, payload, data, access_token=None):
        """Submit the Braintree sale request and process the resulting Odoo transaction."""
        reference = (data or {}).get('reference')
        tx_sudo, error = self._get_verified_transaction(reference, access_token)
        if error:
            return {'success': False, 'error': error}

        if tx_sudo.state == 'done':
            return {'success': True, 'redirect_url': '/payment/status'}
        if tx_sudo.state not in ('draft', 'error'):
            return {
                'success': False,
                'error': request.env._("Transaction cannot be processed in its current state."),
            }
        if not tx_sudo.braintree_otp_verified:
            return {
                'success': False,
                'error': request.env._("OTP verification is required before completing payment."),
            }

        nonce = (payload or {}).get('nonce')
        if not nonce:
            return {'success': False, 'error': request.env._("Missing payment method nonce.")}

        provider_sudo = tx_sudo.provider_id
        partner = tx_sudo.partner_id
        currency = tx_sudo.currency_id
        merchant_acct = provider_sudo.get_merchant_account_for_currency(currency.name)

        name_parts = partner.name.split() if partner.name else []
        sale_data = {
            'amount': f"{float(tx_sudo.amount):.2f}",
            'order_id': tx_sudo.reference,
            'payment_method_nonce': nonce,
            'customer': {
                'first_name': name_parts[0] if name_parts else 'Guest',
                'last_name': ' '.join(name_parts[1:]) if len(name_parts) > 1 else '',
                'email': partner.email or '',
                'phone': partner.phone or '',
            },
            'options': {
                'submit_for_settlement': True,
                'three_d_secure': {'required': True},
            },
        }
        if merchant_acct:
            sale_data['merchant_account_id'] = merchant_acct

        try:
            gateway = provider_sudo._get_braintree_gateway()
            result = gateway.transaction.sale(sale_data)
        except (
            BraintreeError,
            RequestException,
            OSError,
            ValueError,
            TypeError,
        ) as err:
            message = provider_sudo._format_braintree_error(err)
            _logger.warning("Braintree sale API call failed for %s: %s", tx_sudo.reference, message)
            if tx_sudo.state != 'error':
                tx_sudo.with_context(payment_safe_write=True)._set_error(message)
            return {'success': False, 'error': message}

        processing_data = {
            'reference': tx_sudo.reference,
            'amount': tx_sudo.amount,
            'currency_code': currency.name,
            'status': bool(result.is_success),
            'transaction_id': (
                result.transaction.id if result.is_success and result.transaction else False
            ),
        }

        if not result.is_success:
            error_msg = result.message or request.env._("Braintree transaction failed.")
            if getattr(result, 'errors', None) and getattr(result.errors, 'deep_errors', None):
                deep_errors = [err_obj.message for err_obj in result.errors.deep_errors]
                if deep_errors:
                    error_msg = f"{error_msg} Detail: {'; '.join(deep_errors)}"
            processing_data['error'] = error_msg

        tx_sudo.with_context(payment_safe_write=True)._process(processing_data)

        if result.is_success and tx_sudo.state in ('done', 'authorized'):
            tx_sudo._try_post_process()
            return {'success': True, 'redirect_url': '/payment/status'}

        return {'success': False, 'error': tx_sudo.state_message or processing_data.get('error')}

    @http.route('/payment/braintree/webhook', type='http', auth='public', methods=['POST', 'GET'], csrf=False)
    def braintree_webhook(self, **post):
        """Handle incoming Braintree webhook notifications.

        Parses webhook signatures and notification payloads sent by Braintree,
        and logs or processes transaction notifications accordingly.
        """
        bt_signature = post.get('bt_signature')
        bt_payload = post.get('bt_payload')

        if not bt_signature or not bt_payload:
            _logger.info("Braintree webhook ping received.")
            return request.make_response("OK", headers=[('Content-Type', 'text/plain')])

        provider = request.env['payment.provider'].sudo().search(
            [('code', '=', 'braintree')], limit=1,
        )
        if not provider:
            _logger.warning("Braintree provider not found to parse webhook.")
            return request.make_response("Provider not found", status=404)

        try:
            gateway = provider._get_braintree_gateway()
            notification = gateway.webhook_notification.parse(bt_signature, bt_payload)
            _logger.info(
                "Braintree webhook notification parsed: kind=%s, timestamp=%s",
                getattr(notification, 'kind', 'unknown'),
                getattr(notification, 'timestamp', None),
            )
        except (BraintreeError, RequestException, OSError, ValueError, TypeError, AttributeError) as err:
            _logger.warning("Failed to parse Braintree webhook notification: %s", err)
            return request.make_response("Invalid webhook signature", status=400)

        return request.make_response("OK", headers=[('Content-Type', 'text/plain')])
