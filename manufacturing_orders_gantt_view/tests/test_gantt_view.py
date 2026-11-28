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
from datetime import datetime, timedelta
from lxml import etree

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .. import uninstall_hook


@tagged('post_install', '-at_install')
class TestGanttView(TransactionCase):
    """Test suite verifying Gantt view integration and bar data on mrp.production."""

    def test_01_ir_actions_act_window_view_gantt(self):
        """Test if 'gantt' is added to view_mode in ir.actions.act_window.view"""
        selection = self.env['ir.actions.act_window.view']._fields[
            'view_mode'
        ].selection
        self.assertIn(
            ('gantt', 'Gantt'),
            selection,
            "Gantt should be present in the view_mode selection of "
            "ir.actions.act_window.view",
        )

    def test_02_ir_ui_view_gantt(self):
        """Test if 'gantt' is added to type selection in ir.ui.view"""
        selection = self.env['ir.ui.view']._fields['type'].selection
        self.assertIn(
            ('gantt', 'Gantt'),
            selection,
            "Gantt should be present in the type selection of ir.ui.view",
        )

    def test_03_get_view_info(self):
        """Test _get_view_info on ir.ui.view to ensure icons have no KeyErrors"""
        view_info = self.env['ir.ui.view']._get_view_info()

        # Verify gantt is present and has the correct icon
        self.assertIn(
            'gantt',
            view_info,
            "Gantt should be successfully added to the view info dictionary",
        )
        self.assertEqual(
            view_info['gantt']['icon'],
            'view_timeline',
            "The Gantt view icon should be 'view_timeline'",
        )

        # Verify fallback logic works for ALL view types (KeyError prevention)
        selection = self.env['ir.ui.view'].fields_get(['type'])['type']['selection']
        for view_type, _name in selection:
            self.assertIn(
                view_type,
                view_info,
                f"View type '{view_type}' should be handled in view info",
            )
            self.assertIn(
                'icon',
                view_info[view_type],
                f"View type '{view_type}' should have a fallback icon assigned",
            )

    def test_04_mrp_production_gantt_view(self):
        """Test manufacturing order gantt view definition and action"""
        action = self.env.ref('mrp.mrp_production_action')
        self.assertIn(
            'gantt',
            action.view_mode,
            "Gantt mode should be added to mrp_production_action view_mode",
        )
        view = self.env.ref(
            'manufacturing_orders_gantt_view.mrp_production_view_gantt',
        )
        self.assertEqual(view.model, 'mrp.production')
        self.assertEqual(view.type, 'gantt')
        views_data = self.env['mrp.production'].get_views([(view.id, 'gantt')])
        self.assertIn('views', views_data)
        self.assertIn('gantt', views_data['views'])

    def test_05_gantt_arch_parser_attributes_and_bar_rendering(self):
        """Test gantt arch attributes and record data extraction for rendering bars"""
        view = self.env.ref(
            'manufacturing_orders_gantt_view.mrp_production_view_gantt',
        )
        arch_xml = etree.fromstring(view.arch)
        self.assertEqual(arch_xml.tag, 'gantt')

        # Arch parser attribute checks (date_start, date_stop, default_group_by)
        start_date_field = arch_xml.get('date_start')
        end_date_field = arch_xml.get('date_stop') or arch_xml.get('date_end')
        default_group_field = arch_xml.get('default_group_by') or arch_xml.get(
            'group_by',
        )

        self.assertEqual(
            start_date_field,
            'date_start',
            "Gantt arch must map start date to 'date_start'",
        )
        self.assertEqual(
            end_date_field,
            'date_finished',
            "Gantt arch must map stop/end date to 'date_finished'",
        )
        self.assertEqual(
            default_group_field,
            'product_id',
            "Gantt arch must map group_by to 'product_id'",
        )

        # Create test product and manufacturing order
        product = self.env['product.product'].create({
            'name': 'Test Gantt Product',
            'type': 'consu',
        })
        now = datetime.now()
        tomorrow = now + timedelta(days=1)

        mo = self.env['mrp.production'].create({
            'product_id': product.id,
            'product_qty': 1.0,
            'date_start': now,
            'date_finished': tomorrow,
        })

        # Simulate task bar generation as in GanttRenderer.CreateTasks
        vals = {
            'name': mo.name,
            start_date_field: mo[start_date_field],
            end_date_field: mo[end_date_field],
            default_group_field: mo[default_group_field],
        }

        task_start = vals[start_date_field]
        task_end = vals[end_date_field]
        task_group = vals[default_group_field].id if vals[default_group_field] else None

        self.assertTrue(task_start, "Task start date must not be None")
        self.assertTrue(task_end, "Task end date must not be None")
        self.assertGreaterEqual(
            task_end,
            task_start,
            "Task end date must be greater than or equal to start date",
        )
        self.assertEqual(task_group, product.id, "Task group ID must match product_id")

        # Test fallback when date_finished is absent
        mo_no_end = self.env['mrp.production'].create({
            'product_id': product.id,
            'product_qty': 1.0,
            'date_start': now,
        })
        fallback_start = mo_no_end[start_date_field]
        fallback_end = mo_no_end[end_date_field] or (fallback_start + timedelta(days=1))
        self.assertTrue(fallback_start)
        self.assertTrue(fallback_end)
        self.assertGreater(fallback_end, fallback_start)

    def test_06_uninstall_hook(self):
        """Test uninstall_hook resets mrp.production action view_mode."""
        uninstall_hook(self.env)
        action = self.env.ref('mrp.mrp_production_action')
        self.assertNotIn('gantt', action.view_mode)
