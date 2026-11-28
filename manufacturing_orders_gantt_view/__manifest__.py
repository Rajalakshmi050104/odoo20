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
{
    'name': "Manufacturing Orders Gantt View",
    'version': '20.0.1.0.0',
    'category': 'Manufacturing',
    'summary': """Gantt View for Manufacturing Orders""",
    'author': 'Cybrosys Techno Solutions',
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': 'https://www.cybrosys.com',
    'depends': ['web', 'mrp'],
    'data': [
        'views/manufacturing_order_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            "manufacturing_orders_gantt_view/static/src/lib/vis-timeline/vis-timeline-graph2d.js",
            "manufacturing_orders_gantt_view/static/src/lib/vis-timeline/vis-timeline-graph2d.css",
            "manufacturing_orders_gantt_view/static/src/scss/gantt.scss",
            "manufacturing_orders_gantt_view/static/src/js/GanttController.js",
            "manufacturing_orders_gantt_view/static/src/js/GanttRenderer.js",
            "manufacturing_orders_gantt_view/static/src/js/GanttView.js",
            "manufacturing_orders_gantt_view/static/src/xml/gantt_view.xml",
        ],
    },
    'images': ['static/description/banner.jpg'],
    'license': 'OPL-1',
    'uninstall_hook': 'uninstall_hook',
}
