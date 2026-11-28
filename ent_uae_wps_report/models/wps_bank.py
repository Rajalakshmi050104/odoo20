################################################################################
#
#    A part of OpenHRMS Project <https://www.openhrms.com>
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>).
#    Author: Cybrosys Techno Solutions (odoo@cybrosys.com)
#
#    This program is under the terms of the Odoo Proprietary License v1.0
#    (OPL-1)
#    It is forbidden to publish, distribute, sublicense, or sell copies of the
#    Software or modified copies of the Software.
#
#    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
#    IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
#    DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
#    OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE
#    USE OR OTHER DEALINGS IN THE SOFTWARE.
#
################################################################################
from odoo import api, fields, models


class WpsBank(models.Model):
    """WPS bank model for UAE routing and identification."""

    _name = 'wps.bank'
    _description = 'WPS Bank'

    name = fields.Char(required=True)
    bic = fields.Char(string="Bank Identifier Code", size=64)
    routing_code = fields.Char(
        size=9,
        required=True,
        help="Nine-digit bank routing code for UAE WPS transfers.",
    )
    active = fields.Boolean(default=True)

    def write(self, vals):
        """Ensure routing code is zero-padded to 9 digits on write."""
        if vals.get('routing_code'):
            vals['routing_code'] = vals['routing_code'].zfill(9)
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        """Ensure routing code is zero-padded to 9 digits on create."""
        for vals in vals_list:
            if vals.get('routing_code'):
                vals['routing_code'] = vals['routing_code'].zfill(9)
        return super().create(vals_list)
