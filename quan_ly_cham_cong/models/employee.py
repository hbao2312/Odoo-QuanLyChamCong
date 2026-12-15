from odoo.exceptions import ValidationError
from odoo import models, fields, api


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    ca_lam_viec_id = fields.Many2one(
        'quan.ly.ca.lam.viec',
        string='Ca làm việc'
    )
    @api.constrains('ca_lam_viec_id', 'company_id')
    def _kiem_tra_cong_ty_ca(self):
        for r in self:
            ca = r.ca_lam_viec_id
            if ca and ca.company_id and ca.company_id != r.company_id:
                raise ValidationError('Ca mặc định phải thuộc cùng công ty với nhân viên.')
