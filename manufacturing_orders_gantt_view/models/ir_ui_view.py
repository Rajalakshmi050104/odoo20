# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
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
#############################################################################
from odoo import fields, models


class View(models.Model):
    """The View class adds fields to 'ir.ui.view'."""
    _inherit = 'ir.ui.view'

    type = fields.Selection(
        selection_add=[('gantt', 'Gantt')],
        string="Gantt",
        help="Gantt view type selection.")

    def _get_view_info(self):
        res = super()._get_view_info()
        res.update({
            'gantt': {'icon': 'view_timeline'},
        })
        # Handle any missing icons for all selection types to prevent KeyError
        # in Odoo 20. This is especially needed for types like 'cohort',
        # 'map', 'dashboard', 'grid' if their modules are partially missing
        # or not properly registered in Community.
        for view_type, _name in self.fields_get(['type'])['type']['selection']:
            if view_type not in res:
                res[view_type] = {'icon': 'visibility'}
        return res
