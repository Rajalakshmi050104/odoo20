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


class HrEmployee(models.Model):
    """Inherit hr.employee to add WPS identification and banking fields."""
    _inherit = 'hr.employee'

    labour_card_number = fields.Char(string="Employee Card Number", size=14,
                                     help="Labour card number of the employee.")
    salary_card_number = fields.Char(string="Salary Card Number/Account Number",
                                     size=16,
                                     help="Salary card number or bank account number"
                                          " of the employee.")
    agent_id = fields.Many2one('wps.bank', string="Agent/Bank",
                               help="Designated WPS routing agent or bank ID of the employee.")

    def write(self, vals):
        """Ensure labour card and salary card numbers are zero-padded on write."""
        if vals.get('labour_card_number') and len(vals['labour_card_number']) < 14:
            vals['labour_card_number'] = vals['labour_card_number'].zfill(14)
        if vals.get('salary_card_number') and len(vals['salary_card_number']) < 16:
            vals['salary_card_number'] = vals['salary_card_number'].zfill(16)
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        """Ensure labour card and salary card numbers are zero-padded on create."""
        for vals in vals_list:
            if vals.get('labour_card_number') and len(vals['labour_card_number']) < 14:
                vals['labour_card_number'] = vals['labour_card_number'].zfill(14)
            if vals.get('salary_card_number') and len(vals['salary_card_number']) < 16:
                vals['salary_card_number'] = vals['salary_card_number'].zfill(16)
        return super().create(vals_list)
