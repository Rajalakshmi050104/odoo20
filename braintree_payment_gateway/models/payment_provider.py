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

from odoo import api, fields, models
from odoo.exceptions import ValidationError

with warnings.catch_warnings():
    warnings.filterwarnings('ignore', category=DeprecationWarning, module=r'braintree\..*')
    import braintree
    from braintree.exceptions.braintree_error import BraintreeError


class PaymentProvider(models.Model):
    """Extend payment.provider with Braintree credentials and multi-currency settings."""

    _inherit = 'payment.provider'

    code = fields.Selection(
        selection_add=[('braintree', "Braintree")],
        ondelete={'braintree': 'set default'},
        help="Technical code identifying this payment provider.",
    )
    merchant_id = fields.Char(
        string="Merchant ID",
        required_if_provider='braintree',
        copy=False,
        groups='base.group_system',
        help="Merchant ID provided in your Braintree account.",
    )
    public_key = fields.Char(
        required_if_provider='braintree',
        copy=False,
        groups='base.group_system',
        help="API public key provided in your Braintree account.",
    )
    private_key = fields.Char(
        required_if_provider='braintree',
        copy=False,
        groups='base.group_system',
        help="API private key provided in your Braintree account.",
    )
    is_multi_currency_enabled = fields.Boolean(
        string="Enable Multi-Currency",
        default=False,
        help="Enable currency-specific Braintree merchant account mappings.",
    )
    default_merchant_account_id = fields.Char(
        string="Default Merchant Account ID",
        help="Fallback Braintree merchant account ID used when no currency mapping matches.",
    )
    merchant_account_ids = fields.One2many(
        'braintree.merchant.account',
        'provider_id',
        string="Merchant Accounts",
        help="Currency-to-merchant-account mappings for Braintree transactions.",
    )

    @api.constrains('is_multi_currency_enabled', 'merchant_account_ids', 'default_merchant_account_id')
    def _check_braintree_multi_currency_config(self):
        """Ensure a default or currency-specific merchant account exists when multi-currency is enabled."""
        for provider in self:
            if (
                provider.code == 'braintree'
                and provider.is_multi_currency_enabled
                and not provider.default_merchant_account_id
                and not provider.merchant_account_ids
            ):
                raise ValidationError(
                    self.env._(
                        "You must provide a Default Merchant Account ID or at least one Merchant "
                        "Account mapping when Multi-Currency is enabled.",
                    ),
                )

    def _compute_feature_support_fields(self):
        """Disable unsupported optional features on Braintree providers."""
        res = super()._compute_feature_support_fields()
        self.filtered(lambda p: p.code == 'braintree').update({
            'support_express_checkout': False,
            'support_manual_capture': None,
            'support_refund': 'none',
            'support_tokenization': False,
        })
        return res

    def _get_default_payment_method_codes(self):
        """Return the default payment method codes activated with Braintree."""
        self.ensure_one()
        if self.code != 'braintree':
            return super()._get_default_payment_method_codes()
        return {'braintree'}

    def _get_reset_values(self):
        """Return credential values cleared when resetting a Braintree provider."""
        self.ensure_one()
        if self.code != 'braintree':
            return super()._get_reset_values()
        return {
            'merchant_id': False,
            'public_key': False,
            'private_key': False,
        }

    def write(self, vals):
        """Verify Braintree API credentials whenever key fields or live mode change."""
        res = super().write(vals)
        if any(k in vals for k in ('merchant_id', 'public_key', 'private_key', 'is_live')):
            for provider in self.filtered(lambda p: p.code == 'braintree'):
                provider._verify_braintree_credentials()
        return res

    def _get_braintree_gateway(self):
        """Build and return a configured BraintreeGateway client for this provider."""
        self.ensure_one()
        environment = (
            braintree.Environment.Production
            if self.is_live
            else braintree.Environment.Sandbox
        )
        return braintree.BraintreeGateway(
            braintree.Configuration(
                environment=environment,
                merchant_id=self.merchant_id,
                public_key=self.public_key,
                private_key=self.private_key,
            ),
        )

    def _verify_braintree_credentials(self):
        """Validate Braintree credentials by requesting a test client token."""
        self.ensure_one()
        if not (self.merchant_id and self.public_key and self.private_key):
            return
        try:
            gateway = self._get_braintree_gateway()
            gateway.client_token.generate()
        except (
            BraintreeError,
            RequestException,
            OSError,
            ValueError,
            TypeError,
        ) as err:
            raise ValidationError(
                self.env._(
                    "Invalid Braintree credentials for %(name)s: %(error)s",
                    name=self.name,
                    error=self._format_braintree_error(err),
                ),
            ) from err

    def _format_braintree_error(self, err):
        """Return a readable error message for a Braintree SDK or network exception."""
        self.ensure_one()
        message = str(err).strip() if err is not None else ''
        if message and message != 'None':
            return message
        fallback_messages = {
            'AuthenticationError': self.env._(
                "Braintree authentication failed. Check your Merchant ID, Public Key, and Private Key.",
            ),
            'AuthorizationError': self.env._(
                "Braintree authorization failed. Check your API permissions and Merchant Account ID.",
            ),
            'NotFoundError': self.env._(
                "Braintree record or merchant account was not found.",
            ),
            'RequestTimeoutError': self.env._("Braintree request timed out. Please try again."),
            'GatewayTimeoutError': self.env._("Braintree gateway timed out. Please try again."),
            'ServiceUnavailableError': self.env._(
                "Braintree service is temporarily unavailable. Please try again.",
            ),
        }
        return fallback_messages.get(
            type(err).__name__,
            self.env._("Braintree request failed (%(exc)s).", exc=type(err).__name__),
        )

    def get_merchant_account_for_currency(self, currency_name):
        """Return the matching Braintree merchant account ID for the given currency code."""
        self.ensure_one()
        if not self.is_multi_currency_enabled or not currency_name:
            return self.default_merchant_account_id or False

        account = self.merchant_account_ids.filtered(
            lambda mapping: mapping.currency_id.name == currency_name,
        )
        if account:
            return account[0].merchant_account_id
        return self.default_merchant_account_id or False
