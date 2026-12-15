from datetime import timedelta
from .nghiep_vu import cung_ngay_lam_viec
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class DieuChinh(models.Model):
    _name = 'quan.ly.dieu.chinh'
    _description = 'Yêu cầu điều chỉnh chấm công'
    _rec_name = 'attendance_id'
    _order = 'create_date desc, id desc'

    attendance_id = fields.Many2one('hr.attendance', string='Lượt chấm công', required=True, ondelete='restrict')
    employee_id = fields.Many2one(related='attendance_id.employee_id', store=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True)
    gio_vao_cu = fields.Datetime(string='Giờ vào cũ', readonly=True)
    gio_ra_cu = fields.Datetime(string='Giờ ra cũ', readonly=True)
    gio_vao_moi = fields.Datetime(string='Giờ vào đề nghị', required=True)
    gio_ra_moi = fields.Datetime(string='Giờ ra đề nghị', required=True)
    ly_do = fields.Text(string='Lý do', required=True)
    state = fields.Selection([('pending', 'Chờ duyệt'), ('approved', 'Đã duyệt'), ('rejected', 'Từ chối')], default='pending', required=True, readonly=True, index=True)
    nguoi_duyet_id = fields.Many2one('res.users', string='Người xử lý', readonly=True)
    ngay_duyet = fields.Datetime(string='Thời điểm xử lý', readonly=True)
    phan_hoi = fields.Text(string='Phản hồi quản lý')
    co_quyen_duyet = fields.Boolean(compute='_compute_quyen_duyet')

    @api.depends_context('uid')
    def _compute_quyen_duyet(self):
        value = self.env.user.has_group('hr_attendance.group_hr_attendance_manager')
        for r in self:
            r.co_quyen_duyet = value

    @api.model_create_multi
    def create(self, vals_list):
        clean = []
        manager = self.env.user.has_group('hr_attendance.group_hr_attendance_manager')
        for vals in vals_list:
            v = {k: vals[k] for k in ('attendance_id', 'gio_vao_moi', 'gio_ra_moi', 'ly_do') if k in vals}
            attendance = self.env['hr.attendance'].browse(v.get('attendance_id')).exists()
            if not attendance:
                raise ValidationError('Vui lòng chọn lượt chấm công tồn tại.')
            attendance.check_access('read')
            if not manager and attendance.employee_id.user_id != self.env.user:
                raise AccessError('Bạn chỉ được gửi yêu cầu cho chấm công của mình.')
            v.update(gio_vao_cu=attendance.check_in, gio_ra_cu=attendance.check_out, state='pending')
            clean.append(v)
        return super().create(clean)

    @api.constrains('gio_vao_moi', 'gio_ra_moi', 'ly_do')
    def _kiem_tra(self):
        for r in self:
            if not r.ly_do or not r.ly_do.strip():
                raise ValidationError('Cần nhập lý do điều chỉnh.')
            if not r.gio_vao_moi or not r.gio_ra_moi or r.gio_ra_moi <= r.gio_vao_moi:
                raise ValidationError('Giờ ra phải sau giờ vào.')
            if r.gio_ra_moi > fields.Datetime.now() + timedelta(minutes=1):
                raise ValidationError('Không điều chỉnh sang thời điểm tương lai.')
            a = r.attendance_id
            if not cung_ngay_lam_viec(a.check_in, r.gio_vao_moi, r.gio_ra_moi,
                                      a.mui_gio_snapshot or 'Asia/Ho_Chi_Minh'):
                raise ValidationError('Giờ vào và giờ ra phải cùng ngày làm việc ban đầu.')

    def write(self, vals):
        if set(vals) - {'phan_hoi'}:
            raise AccessError('Yêu cầu đã gửi không được sửa. Việc duyệt phải qua nút xử lý.')
        if self:
            self._khoa_yeu_cau()
        return super().write(vals)

    def unlink(self):
        raise AccessError('Không xóa yêu cầu điều chỉnh để giữ lịch sử xử lý.')

    def _kiem_tra_quyen_duyet(self):
        if not self.env.user.has_group('hr_attendance.group_hr_attendance_manager'):
            raise AccessError('Chỉ quản lý chấm công được xử lý yêu cầu.')
        self.check_access('write')

    def _khoa_yeu_cau(self):
        self._kiem_tra_quyen_duyet()
        self.env.cr.execute('SELECT id FROM quan_ly_dieu_chinh WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(sorted(self.ids))])
        self.invalidate_recordset(['state'])
        if any(r.state != 'pending' for r in self):
            raise ValidationError('Yêu cầu đã được xử lý.')

    def action_duyet(self):
        if not self:
            return True
        self._khoa_yeu_cau()
        for r in self.sorted('id'):
            if r.create_uid == self.env.user:
                raise ValidationError('Người gửi không được tự duyệt. Cần một quản lý khác kiểm tra.')
            a = r.attendance_id
            self.env.cr.execute('SELECT id FROM hr_attendance WHERE id = %s FOR UPDATE', [a.id])
            a.invalidate_recordset(['check_in', 'check_out'])
            if a.check_in != r.gio_vao_cu or a.check_out != r.gio_ra_cu:
                raise ValidationError('Lượt chấm công đã thay đổi sau khi gửi yêu cầu. Hãy từ chối và tạo yêu cầu mới.')
            a._ap_dung_dieu_chinh(r.gio_vao_moi, r.gio_ra_moi)
            super(DieuChinh, r).write({'state': 'approved', 'nguoi_duyet_id': self.env.uid, 'ngay_duyet': fields.Datetime.now()})
        return True

    def action_tu_choi(self):
        if not self:
            return True
        self._khoa_yeu_cau()
        for r in self:
            if not r.phan_hoi or not r.phan_hoi.strip():
                raise ValidationError('Vui lòng nhập phản hồi khi từ chối.')
            super(DieuChinh, r).write({'state': 'rejected', 'nguoi_duyet_id': self.env.uid, 'ngay_duyet': fields.Datetime.now()})
        return True
