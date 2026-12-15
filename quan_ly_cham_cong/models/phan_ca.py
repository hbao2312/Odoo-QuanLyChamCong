from odoo import api, fields, models
from odoo.exceptions import ValidationError
from .nghiep_vu import khoang_ngay_hop_le


class PhanCa(models.Model):
    _name = 'quan.ly.phan.ca'
    _description = 'Lịch phân ca theo ngày'
    _rec_name = 'employee_id'
    _order = 'tu_ngay desc, id desc'

    employee_id = fields.Many2one('hr.employee', string='Nhân viên', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True, index=True)
    ca_lam_viec_id = fields.Many2one('quan.ly.ca.lam.viec', string='Ca làm việc', required=True, ondelete='restrict')
    tu_ngay = fields.Date(string='Từ ngày', required=True, index=True)
    den_ngay = fields.Date(string='Đến ngày')
    ghi_chu = fields.Text(string='Ghi chú')

    @api.model
    def _khoa_nhan_vien(self, ids):
        # Cùng một nhân viên chỉ được kiểm tra/ghi lịch bởi một giao dịch tại một thời điểm.
        ids = sorted(set(ids))
        if ids:
            self.env.cr.execute('SELECT id FROM hr_employee WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(ids)])

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(['employee_id', 'ca_lam_viec_id'])
        vals_list = [{**defaults, **v} for v in vals_list]
        for v in vals_list:
            self._kiem_tra_ca_con_dung(v.get('ca_lam_viec_id'))
        self._khoa_nhan_vien([v['employee_id'] for v in vals_list if v.get('employee_id')])
        return super().create(vals_list)

    @api.model
    def _kiem_tra_ca_con_dung(self, ca_id):
        ca = self.env['quan.ly.ca.lam.viec'].browse(ca_id).exists()
        if not ca or not ca.active:
            raise ValidationError('Không phân công ca đã lưu trữ hoặc không tồn tại.')

    def write(self, vals):
        self._khoa_nhan_vien(self.employee_id.ids + ([vals['employee_id']] if vals.get('employee_id') else []))
        for r in self:
            if 'ca_lam_viec_id' in vals and vals['ca_lam_viec_id'] != r.ca_lam_viec_id.id:
                self._kiem_tra_ca_con_dung(vals['ca_lam_viec_id'])
            used = self.env['hr.attendance'].sudo().search([('phan_ca_id', '=', r.id)], order='ngay_ca desc', limit=1)
            if used:
                if (any(k in vals and vals[k] != r[k].id for k in ('employee_id', 'ca_lam_viec_id'))
                        or ('tu_ngay' in vals and fields.Date.to_date(vals['tu_ngay']) != r.tu_ngay)):
                    raise ValidationError('Lịch đã có chấm công, không đổi nhân viên, ca hoặc ngày bắt đầu.')
                if vals.get('den_ngay') and fields.Date.to_date(vals['den_ngay']) < used.ngay_ca:
                    raise ValidationError('Ngày kết thúc không được trước lượt chấm công đã áp dụng lịch này.')
        return super().write(vals)

    @api.constrains('employee_id', 'ca_lam_viec_id', 'tu_ngay', 'den_ngay')
    def _kiem_tra_lich(self):
        for r in self:
            if not khoang_ngay_hop_le(r.tu_ngay, r.den_ngay):
                raise ValidationError('Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.')
            if r.ca_lam_viec_id.company_id and r.ca_lam_viec_id.company_id != r.company_id:
                raise ValidationError('Ca và nhân viên phải thuộc cùng công ty.')
            trung = self.sudo().search_count([
                ('id', '!=', r.id), ('employee_id', '=', r.employee_id.id),
                ('tu_ngay', '<=', r.den_ngay or fields.Date.to_date('9999-12-31')),
                '|', ('den_ngay', '=', False), ('den_ngay', '>=', r.tu_ngay),
            ])
            if trung:
                raise ValidationError('Nhân viên đã có lịch trong khoảng ngày này. Hãy kết thúc lịch cũ trước khi tạo lịch mới.')
