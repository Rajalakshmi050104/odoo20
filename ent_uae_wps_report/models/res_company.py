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


class ResCompany(models.Model):
    """Inherit res.company to add UAE WPS employer identification fields."""
    _inherit = 'res.company'

    company_registry = fields.Char(help="Company Registry Number for UAE WPS reporting.")
    employer_id = fields.Char(string="Employer ID", help="Company Employer ID for MoHRE identification.")

    def write(self, vals):
        """Ensure company registry and employer ID are zero-padded to 13 digits on write."""
        if 'company_registry' in vals:
            vals['company_registry'] = (
                vals['company_registry'].zfill(13) if vals['company_registry'] else False
            )
        if 'employer_id' in vals:
            vals['employer_id'] = (
                vals['employer_id'].zfill(13) if vals['employer_id'] else False
            )
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        """Ensure company registry and employer ID are zero-padded to 13 digits on create."""
        for vals in vals_list:
            if 'company_registry' in vals:
                vals['company_registry'] = (
                    vals['company_registry'].zfill(13) if vals['company_registry'] else False
                )
            if 'employer_id' in vals:
                vals['employer_id'] = (
                    vals['employer_id'].zfill(13) if vals['employer_id'] else False
                )
        return super().create(vals_list)
