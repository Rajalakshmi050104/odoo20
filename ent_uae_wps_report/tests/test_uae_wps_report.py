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
from datetime import date
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError


@tagged('post_install', '-at_install')
class TestWpsBank(TransactionCase):
    """Test routing_code padding on wps.bank"""

    def test_routing_code_padded_on_create(self):
        bank = self.env['wps.bank'].create({
            'name': 'Test Bank',
            'routing_code': '123',
        })
        self.assertEqual(bank.routing_code, '000000123')

    def test_routing_code_not_padded_when_already_full_length(self):
        bank = self.env['wps.bank'].create({
            'name': 'Test Bank Full',
            'routing_code': '123456789',
        })
        self.assertEqual(bank.routing_code, '123456789')

    def test_routing_code_padded_on_write(self):
        bank = self.env['wps.bank'].create({
            'name': 'Test Bank Write',
            'routing_code': '123456789',
        })
        bank.write({'routing_code': '55'})
        self.assertEqual(bank.routing_code, '000000055')

    def test_write_without_routing_code_does_not_error(self):
        bank = self.env['wps.bank'].create({
            'name': 'Test Bank No Route',
            'routing_code': '123456789',
        })
        # Should not raise
        bank.write({'name': 'Updated Name'})
        self.assertEqual(bank.name, 'Updated Name')
        self.assertEqual(bank.routing_code, '123456789')


@tagged('post_install', '-at_install')
class TestResCompany(TransactionCase):
    """Test employer_id and company_registry padding on res.company"""

    def test_employer_id_padded_on_create(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Employer',
            'employer_id': '99',
        })
        self.assertEqual(company.employer_id, '0' * 11 + '99')

    def test_company_registry_padded_on_create(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Registry',
            'company_registry': '55',
        })
        self.assertEqual(company.company_registry, '0' * 11 + '55')

    def test_employer_id_padded_on_write(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Write Emp',
            'employer_id': '0000000000099',
        })
        company.write({'employer_id': '7'})
        self.assertEqual(company.employer_id, '0' * 12 + '7')

    def test_company_registry_padded_on_write(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Write Reg',
            'company_registry': '0000000000055',
        })
        company.write({'company_registry': '8'})
        self.assertEqual(company.company_registry, '0' * 12 + '8')

    def test_falsy_employer_id_becomes_false(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Falsy Emp',
            'employer_id': '0000000000099',
        })
        company.write({'employer_id': False})
        self.assertFalse(company.employer_id)

    def test_falsy_company_registry_becomes_false(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Falsy Reg',
            'company_registry': '0000000000055',
        })
        company.write({'company_registry': False})
        self.assertFalse(company.company_registry)

    def test_write_without_target_fields_does_not_error(self):
        company = self.env['res.company'].create({
            'name': 'Test Co Safe Write',
            'employer_id': '0000000000099',
            'company_registry': '0000000000055',
        })
        company.write({'name': 'Updated Company Name'})
        self.assertEqual(company.name, 'Updated Company Name')
        self.assertEqual(company.employer_id, '0000000000099')
        self.assertEqual(company.company_registry, '0000000000055')


@tagged('post_install', '-at_install')
class TestHrEmployee(TransactionCase):
    """Test labour_card_number / salary_card_number padding + agent_id"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bank = cls.env['wps.bank'].create({
            'name': 'Employee Test Bank',
            'routing_code': '12345',
        })

    def test_labour_and_salary_card_padded_on_create(self):
        employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'labour_card_number': '123',
            'salary_card_number': '456',
            'agent_id': self.bank.id,
        })
        self.assertEqual(employee.labour_card_number, '0' * 11 + '123')
        self.assertEqual(employee.salary_card_number, '0' * 13 + '456')
        self.assertEqual(employee.agent_id, self.bank)

    def test_labour_and_salary_card_padded_on_write(self):
        employee = self.env['hr.employee'].create({
            'name': 'Test Employee Write',
            'labour_card_number': '00000000000123',
            'salary_card_number': '0000000000000456',
            'agent_id': self.bank.id,
        })
        employee.write({
            'labour_card_number': '99',
            'salary_card_number': '88',
        })
        self.assertEqual(employee.labour_card_number, '0' * 12 + '99')
        self.assertEqual(employee.salary_card_number, '0' * 14 + '88')

    def test_already_full_length_not_changed(self):
        employee = self.env['hr.employee'].create({
            'name': 'Full Length Emp',
            'labour_card_number': '12345678901234',
            'salary_card_number': '1234567890123456',
            'agent_id': self.bank.id,
        })
        self.assertEqual(employee.labour_card_number, '12345678901234')
        self.assertEqual(employee.salary_card_number, '1234567890123456')


@tagged('post_install', '-at_install')
class TestHrWpsWizard(TransactionCase):
    """Basic tests for the WPS wizard"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bank = cls.env['wps.bank'].create({
            'name': 'WPS Test Bank',
            'routing_code': '98765',
        })
        # Ensure company has required data for the wizard
        cls.env.company.write({
            'company_registry': '123',
            'employer_id': '456',
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'WPS Employee',
            'labour_card_number': '111',
            'salary_card_number': '222',
            'agent_id': cls.bank.id,
        })

    def test_wizard_onchange_dates(self):
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 1, 1),
            'end_date': date(2026, 1, 31),
        })
        wizard._onchange_date()
        self.assertEqual(wizard.days, 31)
        self.assertEqual(wizard.salary_month, '01')

    def test_wizard_missing_company_registry_raises(self):
        self.env.company.company_registry = False
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 2, 1),
            'end_date': date(2026, 2, 28),
        })
        with self.assertRaises(UserError):
            wizard.action_print_xlsx()

    def test_wizard_different_months_raises(self):
        self.env.company.company_registry = '123'
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 1, 1),
            'end_date': date(2026, 2, 28),
        })
        with self.assertRaises(UserError):
            wizard.action_print_xlsx()

    def test_wizard_missing_employer_id_raises(self):
        self.env.company.write({
            'company_registry': '123',
            'employer_id': False,
        })
        self.env.user.tz = 'Asia/Dubai'
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 3, 1),
            'end_date': date(2026, 3, 31),
        })
        with self.assertRaises(UserError):
            wizard.action_print_xlsx()

    def test_wizard_no_payslips_raises(self):
        self.env.company.write({
            'company_registry': '123',
            'employer_id': '456',
        })
        self.env.user.tz = 'Asia/Dubai'
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 4, 1),
            'end_date': date(2026, 4, 30),
        })
        with self.assertRaises(UserError):
            wizard.action_print_xlsx()

    def test_wizard_get_days_and_leaves(self):
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 5, 1),
            'end_date': date(2026, 5, 31),
        })
        days = wizard.get_days(999999)
        self.assertEqual(days, 0)
        leaves = wizard.get_leaves(self.employee.id, date(2026, 5, 1), date(2026, 5, 31))
        self.assertEqual(leaves, 0)

    def test_wizard_action_print_xlsx_and_report_success(self):
        self.env.company.write({
            'company_registry': '1234567890123',
            'employer_id': '1234567890123',
        })
        self.env['res.partner.bank'].create({
            'account_number': 'AE123456789012345678901',
            'partner_id': self.env.company.partner_id.id,
            'clearing_number': '987654321',
        })
        self.env.user.tz = 'Asia/Dubai'
        structure_type = self.env['hr.payroll.structure.type'].search([], limit=1)
        if not structure_type:
            structure_type = self.env['hr.payroll.structure.type'].create({
                'name': 'Default Structure Type',
            })
        structure = self.env['hr.payroll.structure'].search([], limit=1)
        if not structure:
            structure = self.env['hr.payroll.structure'].create({
                'name': 'Default Structure',
                'type_id': structure_type.id,
            })
        contract = self.env['hr.version'].create({
            'name': 'Test Contract',
            'employee_id': self.employee.id,
            'contract_date_start': date(2026, 1, 1),
            'date_version': date(2026, 1, 1),
            'wage': 5000,
        })
        payslip = self.env['hr.payslip'].create({
            'name': 'May Payslip',
            'employee_id': self.employee.id,
            'date_from': date(2026, 5, 1),
            'date_to': date(2026, 5, 31),
            'struct_id': structure.id,
            'version_id': contract.id,
            'state': 'validated',
        })
        salary_rule = self.env['hr.salary.rule'].search([('code', '=', 'NET')], limit=1)
        if not salary_rule:
            salary_rule = self.env['hr.salary.rule'].create({
                'name': 'Net Salary',
                'code': 'NET',
                'sequence': 200,
                'struct_ids': [(4, structure.id)],
            })
        self.env.cr.execute("""
            INSERT INTO hr_payslip_line (slip_id, employee_id, salary_rule_id, version_id, code, amount, total, sequence)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (payslip.id, self.employee.id, salary_rule.id, contract.id, 'NET', 5000.0, 5000.0, 200))
        wizard = self.env['hr.wps'].create({
            'start_date': date(2026, 5, 1),
            'end_date': date(2026, 5, 31),
        })
        action = wizard.action_print_xlsx()
        self.assertEqual(action.get('type'), 'ir.actions.report')
        self.assertEqual(action.get('report_type'), 'wps_xlsx')

        class DummyResponse:
            def __init__(self):
                class DummyStream:
                    def __init__(self):
                        self.data = b''

                    def write(self, b):  # pylint: disable=method-required-super
                        self.data += b
                self.stream = DummyStream()

        response = DummyResponse()
        options = {
            'start_date': date(2026, 5, 1),
            'end_date': date(2026, 5, 31),
            'date': '2026-05-31 12:00:00',
        }
        wizard.get_xlsx_report(options, response)
        self.assertTrue(len(response.stream.data) > 0)
        self.assertTrue(response.stream.data.startswith(b'PK'))
