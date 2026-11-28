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
from odoo import fields, models


class BraintreeMerchantAccount(models.Model):
    """Store currency-specific Braintree Merchant Account IDs."""

    _name = 'braintree.merchant.account'
    _description = 'Braintree Merchant Account'
    _rec_name = 'merchant_account_id'

    merchant_account_id = fields.Char(
        string="Merchant Account ID",
        required=True,
        help="Braintree merchant account ID used for this currency.",
    )
    currency_id = fields.Many2one(
        'res.currency',
        required=True,
        help="Currency associated with this Braintree merchant account.",
    )
    provider_id = fields.Many2one(
        'payment.provider',
        string="Payment Provider",
        required=True,
        ondelete='cascade',
        help="Braintree payment provider to which this mapping belongs.",
    )

    _unique_currency_per_provider = models.Constraint(
        'unique(currency_id, provider_id)',
        'A merchant account mapping for this currency already exists for this provider.',
    )
