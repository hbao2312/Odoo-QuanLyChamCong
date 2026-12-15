import math

from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CaLamViec(models.Model):
    _name = 'quan.ly.ca.lam.viec'
    _description = 'Quản lý ca làm việc'

    active = fields.Boolean(string='Đang sử dụng', default=True)
    company_id = fields.Many2one('res.company', string='Công ty', default=lambda self: self.env.company)

    name = fields.Char(
        string='Tên ca',
        required=True
    )

    gio_bat_dau = fields.Float(
        string='Giờ bắt đầu',
        required=True
    )

    gio_ket_thuc = fields.Float(
        string='Giờ kết thúc',
        required=True
    )

    mo_ta = fields.Text(
        string='Mô tả'
    )

    @api.constrains('gio_bat_dau', 'gio_ket_thuc')
    def _kiem_tra_gio_ca(self):
        for ca in self:
            for gio in (ca.gio_bat_dau, ca.gio_ket_thuc):
                if not math.isfinite(gio) or not 0 <= gio < 24:
                    raise ValidationError(
                        'Giờ phải từ 0 đến dưới 24. '
                        'Ví dụ: 8.5 là 08:30.'
                    )

            if ca.gio_ket_thuc <= ca.gio_bat_dau:
                raise ValidationError(
                    'Giờ kết thúc phải lớn hơn giờ bắt đầu. '
                    'Hệ thống chỉ hỗ trợ ca trong ngày.'
                )
    @api.constrains('name')
    def _kiem_tra_ten(self):
        for ca in self:
            if not ca.name or not ca.name.strip():
                raise ValidationError('Tên ca không được chỉ chứa khoảng trắng.')

    def write(self, vals):
        if 'company_id' in vals:
            for ca in self:
                if vals['company_id'] != ca.company_id.id:
                    used = self.env['hr.employee'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])
                    used += self.env['quan.ly.phan.ca'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])
                    used += self.env['hr.attendance'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])
                    if used:
                        raise ValidationError('Ca đã được sử dụng, không được đổi công ty.')
        return super().write(vals)

    def unlink(self):
        for ca in self:
            if (self.env['hr.employee'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])
                    or self.env['quan.ly.phan.ca'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])
                    or self.env['hr.attendance'].sudo().search_count([('ca_lam_viec_id', '=', ca.id)])):
                raise ValidationError('Ca đã được sử dụng. Hãy lưu trữ thay vì xóa.')
        return super().unlink()
