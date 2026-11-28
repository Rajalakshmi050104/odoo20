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
import io
import json
import pytz
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL, json_default

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    import xlsxwriter


class HrWps(models.TransientModel):
    """Transient model to configure and generate the UAE WPS Salary Information File (SIF)."""
    _name = 'hr.wps'
    _description = "HR WPS Wizard"

    report_file = fields.Char(help="Binary file name for the generated WPS report.")
    name = fields.Char(string="File Name")
    start_date = fields.Date(required=True, help="Start date of the salary period for report filtering.")
    end_date = fields.Date(required=True, help="End date of the salary period for report filtering.")
    days = fields.Integer(string="Days of Payment", readonly=True, store=True,
                          help="Total number of payment days calculated for the selected period.")
    salary_month = fields.Selection([('01', 'January'),
                                     ('02', 'February'),
                                     ('03', 'March'),
                                     ('04', 'April'),
                                     ('05', 'May'),
                                     ('06', 'June'),
                                     ('07', 'July'),
                                     ('08', 'August'),
                                     ('09', 'September'),
                                     ('10', 'October'),
                                     ('11', 'November'),
                                     ('12', 'December')
                                     ], string="Month of Salary", readonly=True,
                                    help="Two-digit month code representing the salary pay period.")

    @api.onchange('start_date', 'end_date')
    def _onchange_date(self):
        """Update days and salary month when start_date or end_date changes."""
        if self.start_date and self.end_date:
            self.days = (self.end_date - self.start_date).days + 1
            if self.start_date.month == self.end_date.month:
                self.salary_month = f"{self.start_date.month:02d}"

    def action_print_xlsx(self):
        """Validate requirements and return download action for the WPS SIF XLSX report."""
        company = self.env.company
        if not company.company_registry:
            raise UserError(self.env._('Please set the Company Registry number first.'))
        slips_to_validate = self.env['hr.payslip'].search([
            ('date_from', '>=', self.start_date),
            ('date_to', '<=', self.end_date),
            ('state', 'in', ['validated', 'paid', 'done']),
        ])
        users = slips_to_validate.mapped('employee_id')
        missing_labour = users.filtered(lambda e: not e.labour_card_number)
        missing_salary = users.filtered(lambda e: not e.salary_card_number)
        missing_agent = users.filtered(lambda e: not e.agent_id)
        if missing_labour:
            raise UserError(self.env._('Please set the Labour Card Number for: %s',
                            ', '.join(missing_labour.mapped('name'))))
        if missing_salary:
            raise UserError(self.env._('Please set the Salary Card Number / Account Number for: %s',
                            ', '.join(missing_salary.mapped('name'))))
        if missing_agent:
            raise UserError(self.env._('Please set the Agent/Bank for: %s',
                            ', '.join(missing_agent.mapped('name'))))
        user = self.env.user
        if not user.tz:
            raise UserError(self.env._('Please set a timezone for the current user.'))
        if self.start_date and self.end_date:
            if (self.start_date.month != self.end_date.month or
                    self.start_date.year != self.end_date.year):
                raise UserError(self.env._('The start date and end date must be within the same month.'))
        slips = self.get_data(self.start_date, self.end_date)
        if not slips:
            raise UserError(self.env._('There are no payslips created for the selected month.'))
        if not company.employer_id:
            raise UserError(self.env._('Please configure the Company Employer ID in Company settings.'))
        if not company.bank_ids:
            raise UserError(self.env._('Please configure your company bank account in the Accounting dashboard.'))

        if user.tz:
            t_z = pytz.timezone(user.tz) or pytz.utc
            c_date = pytz.utc.localize(datetime.now()).astimezone(t_z)
            time = pytz.utc.localize(datetime.now()).astimezone(t_z)
        else:
            c_date = datetime.now()
            time = datetime.now()

        self.name = company.employer_id + c_date.strftime("%y%m%d%H%M%S")
        self.report_file = company.employer_id + c_date.strftime("%y%m%d%H%M%S")
        datas = {
            'context': self.env.context,
            'date': c_date,
            'time': time,
            'start_date': self.start_date,
            'end_date': self.end_date,
        }
        return {
            'type': 'ir.actions.report',
            'data': {'model': 'hr.wps',
                     'options': json.dumps(datas,
                                           default=json_default),
                     'output_format': 'xlsx',
                     'report_name': 'UAE WPS Report'
                     },
            'report_type': 'wps_xlsx'
        }

    def get_data(self, start, end):
        """Fetch employee payroll and banking data for the specified date range."""
        self.env.flush_all()
        slips_ids = self.env['hr.payslip'].search([
            ('date_from', '>=', start),
            ('date_to', '<=', end),
            ('state', 'in', ['validated', 'paid', 'done']),
        ]).sorted('id')
        if not slips_ids:
            return False

        unique_slips = self.env['hr.payslip']
        seen_emp_ids = set()
        for rec in slips_ids:
            if rec.employee_id.id not in seen_emp_ids:
                seen_emp_ids.add(rec.employee_id.id)
                unique_slips |= rec
        slips_ids = unique_slips

        if not slips_ids:
            return False

        query = SQL(
            """
            SELECT hr_employee.id,
                   hr_employee.labour_card_number,
                   hr_employee.salary_card_number,
                   hr_employee.agent_id,
                   hr_payslip_line.amount,
                   hr_payslip_line.slip_id
              FROM hr_employee
              JOIN hr_payslip_line ON hr_employee.id = hr_payslip_line.employee_id
             WHERE hr_payslip_line.code = 'NET'
               AND hr_payslip_line.slip_id IN %s
            """,
            tuple(slips_ids.ids),
        )
        self.env.cr.execute(query)
        data = self.env.cr.fetchall()
        return data

    def get_days(self, slip_id):
        """Calculate total worked days for the specified payslip."""
        days = self.env['hr.payslip.worked_days'].search([('payslip_id', '=',
                                                           slip_id)])
        total_days = sum(rec.number_of_days for rec in days)
        return total_days

    def get_leaves(self, emp_id, start, end):
        """Calculate unpaid leave days for the specified employee and date range."""
        domain = [
            ('employee_id', '=', emp_id),
            ('date_from', '>=', start),
            ('date_to', '<=', end),
            ('state', '=', 'validate'),
        ]
        if 'hr.work.entry.type' in self.env:
            unpaid_type = self.env['hr.work.entry.type'].search([('name', 'ilike', 'unpaid')], limit=1)
            if unpaid_type:
                domain.append(('work_entry_type_id', '=', unpaid_type.id))
        elif 'hr.leave.type' in self.env:
            unpaid_type = self.env['hr.leave.type'].search([('name', 'ilike', 'unpaid')], limit=1)
            if unpaid_type:
                domain.append(('holiday_status_id', '=', unpaid_type.id))
        leaves = self.env['hr.leave'].search(domain)
        return int(sum(leaves.mapped('number_of_days')))

    def get_xlsx_report(self, lines, response):
        """Write UAE WPS payroll records and summary data to the XLSX worksheet."""
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        format0 = workbook.add_format({'font_size': 10, 'align': 'center',
                                       'bold': False})
        format1 = workbook.add_format(
            {'font_size': 10, 'align': 'center', 'bold': True})
        sheet = workbook.add_worksheet('SIF Report')
        dat = self.get_data(lines['start_date'], lines['end_date'])
        if not dat:
            raise UserError(self.env._('There are no payslips created for this month.'))
        dat = [list(data) for data in dat]
        for data in dat:
            bank = self.env['wps.bank'].browse(data[3])
            data[3] = bank.routing_code or ''
        count = 0
        v_sum = 0
        sheet.set_column(0, 0, 6)
        sheet.set_column(1, 1, 16)
        sheet.set_column(2, 2, 16)
        sheet.set_column(3, 3, 16)
        sheet.set_column(4, 4, 12)
        sheet.set_column(5, 5, 12)
        sheet.set_column(6, 6, 14)
        sheet.set_column(7, 7, 12)
        sheet.set_column(8, 8, 10)
        sheet.set_column(9, 9, 8)
        sheet.write(count, 0, '', format1)
        sheet.write(count, 1, 'Labour Card Number', format1)
        sheet.write(count, 2, 'Agent ID (Routing Code)', format1)
        sheet.write(count, 3, 'Salary Card Number', format1)
        sheet.write(count, 4, 'Start Date', format1)
        sheet.write(count, 5, 'End Date', format1)
        sheet.write(count, 6, 'Working Days', format1)
        sheet.write(count, 7, 'Amount', format1)
        sheet.write(count, 8, 'Currency', format1)
        sheet.write(count, 9, 'Leaves', format1)
        for idx, row in enumerate(dat):
            days = self.get_days(row[5])
            leaves = self.get_leaves(row[0], lines['start_date'], lines['end_date'])
            sheet.write(idx + 1, 0, 'EDR', format0)
            sheet.write(idx + 1, 1, row[1] or '', format0)
            sheet.write(idx + 1, 2, row[3] or '', format0)
            sheet.write(idx + 1, 3, row[2] or '', format0)
            sheet.write(idx + 1, 4, str(lines['start_date']), format0)
            sheet.write(idx + 1, 5, str(lines['end_date']), format0)
            sheet.write(idx + 1, 6, str(int(days)).zfill(4), format0)
            v_sum += int(row[4])
            sheet.write(idx + 1, 7, row[4], format0)
            sheet.write(idx + 1, 8, 'AED', format0)
            sheet.write(idx + 1, 9, leaves, format0)
        row_pos = len(dat) + 1
        company = self.env.company
        sheet.set_column(1, 1, 14)
        sheet.set_column(2, 2, 12)
        sheet.set_column(3, 3, 16)
        sheet.set_column(4, 4, 9)
        sheet.set_column(5, 5, 9)

        bank_account = company.bank_ids[:1]
        routing_code = (
            getattr(bank_account, 'clearing_number', False)
            or (getattr(bank_account, 'bank_id', False) and getattr(bank_account.bank_id, 'routing_code', False))
            or getattr(bank_account, 'routing_code', False)
            or ''
        )

        date_val = str(lines['date'])
        if ' ' in date_val:
            date_parts = date_val.split(' ')
            date_str = date_parts[0]
            time_parts = date_parts[1].split(':')
            time_str = time_parts[0] + time_parts[1] if len(time_parts) >= 2 else "0000"
        elif 'T' in date_val:
            date_parts = date_val.split('T')
            date_str = date_parts[0]
            time_parts = date_parts[1].split(':')
            time_str = time_parts[0] + time_parts[1] if len(time_parts) >= 2 else "0000"
        else:
            date_str = date_val
            time_str = datetime.now().strftime("%H%M")

        month_parts = str(lines['end_date']).split('-')
        month_year = f"{month_parts[1]}{month_parts[0]}" if len(month_parts) >= 2 else ""
        emp_count = len(dat)

        sheet.write(row_pos, 0, 'SCR', format0)
        sheet.write(row_pos, 1, company.company_registry or '', format0)
        sheet.write(row_pos, 2, routing_code, format0)
        sheet.write(row_pos, 3, date_str, format0)
        sheet.write(row_pos, 4, time_str, format0)
        sheet.write(row_pos, 5, month_year, format0)
        sheet.write(row_pos, 6, emp_count, format0)
        sheet.write(row_pos, 7, v_sum, format0)
        sheet.write(row_pos, 8, 'AED', format0)
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
