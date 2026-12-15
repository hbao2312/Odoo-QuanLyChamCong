from datetime import datetime, time, timedelta

import pytz

from odoo import models, fields, api
from odoo.exceptions import ValidationError, AccessError
from .nghiep_vu import tinh_phut, cung_ngay_lam_viec

MUI_GIO_CA = "Asia/Ho_Chi_Minh"


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    phan_ca_id = fields.Many2one('quan.ly.phan.ca', string='Lịch phân ca áp dụng', readonly=True, copy=False, ondelete='restrict')

    # =========================
    # THÔNG TIN CA ĐƯỢC LƯU LẠI
    # =========================

    ca_lam_viec_id = fields.Many2one(
        'quan.ly.ca.lam.viec',
        string='Ca lúc chấm công',
        readonly=True,
        copy=False,
        ondelete='restrict'
    )

    ten_ca_snapshot = fields.Char(
        string='Tên ca đã lưu',
        readonly=True,
        copy=False
    )

    gio_bat_dau_snapshot = fields.Float(
        string='Giờ bắt đầu đã lưu',
        readonly=True,
        copy=False
    )

    gio_ket_thuc_snapshot = fields.Float(
        string='Giờ kết thúc đã lưu',
        readonly=True,
        copy=False
    )

    mui_gio_snapshot = fields.Char(
        string='Múi giờ ca',
        readonly=True,
        copy=False
    )

    ngay_ca = fields.Date(
        string='Ngày làm việc',
        readonly=True,
        copy=False
    )

    bat_dau_ca = fields.Datetime(
        string='Bắt đầu ca chuẩn',
        readonly=True,
        copy=False
    )

    ket_thuc_ca = fields.Datetime(
        string='Kết thúc ca chuẩn',
        readonly=True,
        copy=False
    )

    trang_thai_ca = fields.Selection(
        [
            ('saved', 'Đã lưu ca'),
            ('no_shift', 'Chưa có ca khi chấm công'),
            ('legacy', 'Dữ liệu cũ chưa lưu ca'),
        ],
        string='Trạng thái lưu ca',
        default='legacy',
        readonly=True,
        copy=False
    )

    # =========================
    # KẾT QUẢ CHẤM CÔNG
    # =========================

    phut_di_som = fields.Float(
        string='Đi sớm (phút)',
        compute='_compute_thoi_gian_cham_cong', store=True
    )

    phut_di_tre = fields.Float(
        string='Đi trễ (phút)',
        compute='_compute_thoi_gian_cham_cong', store=True
    )

    phut_ve_som = fields.Float(
        string='Về sớm (phút)',
        compute='_compute_thoi_gian_cham_cong', store=True
    )

    phut_ve_tre = fields.Float(
        string='Về trễ (phút)',
        compute='_compute_thoi_gian_cham_cong', store=True
    )

    ket_qua_cham_cong = fields.Char(
        string='Kết quả',
        compute='_compute_thoi_gian_cham_cong', store=True
    )

    _cac_truong_luu_ca = frozenset({
        'phan_ca_id',
        'ca_lam_viec_id',
        'ten_ca_snapshot',
        'gio_bat_dau_snapshot',
        'gio_ket_thuc_snapshot',
        'mui_gio_snapshot',
        'ngay_ca',
        'bat_dau_ca',
        'ket_thuc_ca',
        'trang_thai_ca',
    })

    # =========================
    # LẤY CA TẠI LÚC CHẤM CÔNG
    # =========================

    def _lay_du_lieu_ca(self):
        self.ensure_one()

        # Chỉ dùng sudo để đọc ca của nhân viên.
        nhan_vien = self.employee_id.sudo()
        ten_mui_gio = MUI_GIO_CA
        ngay = pytz.utc.localize(self.check_in).astimezone(pytz.timezone(ten_mui_gio)).date()
        lich = self.env['quan.ly.phan.ca'].sudo().search([
            ('employee_id', '=', nhan_vien.id), ('tu_ngay', '<=', ngay),
            '|', ('den_ngay', '=', False), ('den_ngay', '>=', ngay),
        ], limit=2)
        if len(lich) > 1:
            raise ValidationError('Có nhiều lịch phân ca trùng nhau. Liên hệ quản lý để xử lý.')
        hom_nay = pytz.utc.localize(fields.Datetime.now()).astimezone(pytz.timezone(ten_mui_gio)).date()
        # Không suy đoán ca lịch sử từ ca mặc định hiện tại khi nhập chấm công quá khứ.
        ca = lich.ca_lam_viec_id if lich else (
            nhan_vien.ca_lam_viec_id if ngay == hom_nay else self.env['quan.ly.ca.lam.viec'])
        if ca and (not ca.active or (ca.company_id and ca.company_id != nhan_vien.company_id)):
            raise ValidationError('Ca đã lưu trữ hoặc không thuộc công ty của nhân viên.')

        if not ca:
            return {'trang_thai_ca': 'no_shift', 'ngay_ca': ngay, 'mui_gio_snapshot': ten_mui_gio}

        # Kiểm tra cả các ca đã tồn tại trước khi cập nhật.
        if not 0 <= ca.gio_bat_dau < ca.gio_ket_thuc < 24:
            raise ValidationError(
                'Ca làm việc không hợp lệ. '
                'Chỉ hỗ trợ ca bắt đầu và kết thúc trong ngày.'
            )

        ten_mui_gio = MUI_GIO_CA
        mui_gio = pytz.timezone(ten_mui_gio)

        # Chuyển giờ vào UTC sang giờ địa phương.
        gio_vao_dia_phuong = pytz.utc.localize(
            self.check_in
        ).astimezone(mui_gio)

        ngay_lam_viec = gio_vao_dia_phuong.date()

        # Hai mốc chuẩn cùng thuộc ngày làm việc.
        bat_dau = (
            datetime.combine(ngay_lam_viec, time())
            + timedelta(hours=ca.gio_bat_dau)
        )

        ket_thuc = (
            datetime.combine(ngay_lam_viec, time())
            + timedelta(hours=ca.gio_ket_thuc)
        )

        # Đổi về UTC trước khi lưu vào Odoo.
        try:
            bat_dau_utc = (
                mui_gio.localize(bat_dau, is_dst=None)
                .astimezone(pytz.utc)
                .replace(tzinfo=None)
            )

            ket_thuc_utc = (
                mui_gio.localize(ket_thuc, is_dst=None)
                .astimezone(pytz.utc)
                .replace(tzinfo=None)
            )
        except (
            pytz.AmbiguousTimeError,
            pytz.NonExistentTimeError
        ) as loi:
            raise ValidationError(
                'Giờ ca không xác định do thay đổi giờ mùa hè.'
            ) from loi

        return {
            'phan_ca_id': lich.id,
            'ca_lam_viec_id': ca.id,
            'ten_ca_snapshot': ca.name,
            'gio_bat_dau_snapshot': ca.gio_bat_dau,
            'gio_ket_thuc_snapshot': ca.gio_ket_thuc,
            'mui_gio_snapshot': ten_mui_gio,
            'ngay_ca': ngay_lam_viec,
            'bat_dau_ca': bat_dau_utc,
            'ket_thuc_ca': ket_thuc_utc,
            'trang_thai_ca': 'saved',
        }

    # =========================
    # TẠO LƯỢT CHẤM CÔNG
    # =========================

    @api.model_create_multi
    def create(self, vals_list):
        # Thông tin ca phải được lấy từ máy chủ,
        # không nhận bản lưu ca do bên ngoài truyền vào.
        du_lieu_sach = [
            {
                ten: gia_tri
                for ten, gia_tri in vals.items()
                if ten not in self._cac_truong_luu_ca
            }
            for vals in vals_list
        ]

        danh_sach = super().create(du_lieu_sach)

        for ban_ghi in danh_sach:
            du_lieu_ca = ban_ghi._lay_du_lieu_ca()
            super(HrAttendance, ban_ghi).write(du_lieu_ca)

        return danh_sach

    # =========================
    # BẢO VỆ THÔNG TIN ĐÃ LƯU
    # =========================

    def write(self, vals):
        if self._cac_truong_luu_ca.intersection(vals):
            raise ValidationError(
                'Không được sửa thông tin ca đã lưu '
                'của lượt chấm công.'
            )

        for ban_ghi in self:
            if ('check_out' in vals and ban_ghi.check_out
                    and fields.Datetime.to_datetime(vals['check_out']) != ban_ghi.check_out):
                raise ValidationError('Giờ ra đã ghi nhận. Hãy gửi yêu cầu điều chỉnh để lưu lịch sử thay đổi.')
            if (
                'employee_id' in vals
                and vals['employee_id'] != ban_ghi.employee_id.id
            ):
                raise ValidationError(
                    'Không đổi nhân viên của lượt chấm công. '
                    'Hãy tạo bản ghi thay thế nếu nhập sai.'
                )

            if (
                'check_in' in vals
                and fields.Datetime.to_datetime(vals['check_in'])
                != ban_ghi.check_in
            ):
                raise ValidationError(
                    'Không đổi giờ vào đã ghi nhận. '
                    'Hãy gửi yêu cầu điều chỉnh chấm công.'
                )

        return super().write(vals)

    # =========================
    # TÍNH KẾT QUẢ CHẤM CÔNG
    # =========================

    @api.depends(
        'check_in',
        'check_out',
        'bat_dau_ca',
        'ket_thuc_ca',
        'trang_thai_ca'
    )
    def _compute_thoi_gian_cham_cong(self):
        for ban_ghi in self:
            ban_ghi.phut_di_som = 0
            ban_ghi.phut_di_tre = 0
            ban_ghi.phut_ve_som = 0
            ban_ghi.phut_ve_tre = 0

            if ban_ghi.trang_thai_ca == 'no_shift':
                ban_ghi.ket_qua_cham_cong = (
                    'Chưa có ca khi chấm công'
                )
                continue

            if (
                ban_ghi.trang_thai_ca != 'saved'
                or not ban_ghi.bat_dau_ca
                or not ban_ghi.ket_thuc_ca
            ):
                ban_ghi.ket_qua_cham_cong = (
                    'Dữ liệu cũ chưa lưu ca; chưa thể đánh giá'
                )
                continue

            (ban_ghi.phut_di_som, ban_ghi.phut_di_tre,
             ban_ghi.phut_ve_som, ban_ghi.phut_ve_tre) = tinh_phut(
                ban_ghi.check_in, ban_ghi.check_out, ban_ghi.bat_dau_ca, ban_ghi.ket_thuc_ca)
            ket_qua = []

            # So sánh giờ vào với mốc bắt đầu đã lưu.
            if ban_ghi.check_in:
                lech_phut = (
                    ban_ghi.check_in - ban_ghi.bat_dau_ca
                ).total_seconds() / 60

                if lech_phut < 0:
                    ket_qua.append('Đi sớm')

                elif lech_phut > 0:
                    ket_qua.append('Đi trễ')

            # So sánh giờ ra với mốc kết thúc đã lưu.
            if ban_ghi.check_out:
                lech_phut = (
                    ban_ghi.check_out - ban_ghi.ket_thuc_ca
                ).total_seconds() / 60

                if lech_phut < 0:
                    ket_qua.append('Về sớm')

                elif lech_phut > 0:
                    ket_qua.append('Về trễ')
            else:
                ket_qua.append('Chưa chấm công ra')

            ban_ghi.ket_qua_cham_cong = (
                ', '.join(ket_qua) if ket_qua else 'Đúng giờ'
            )
    def _ap_dung_dieu_chinh(self, gio_vao, gio_ra):
        """Chỉ gọi từ quy trình duyệt; không nhận cờ bỏ kiểm tra từ context/RPC."""
        self.ensure_one()
        if not self.env.user.has_group('hr_attendance.group_hr_attendance_manager'):
            raise AccessError('Chỉ quản lý chấm công được duyệt điều chỉnh.')
        self.check_access('write')
        # Giữ nguyên ca đã lưu; không cho đổi ngày vì không biết ca lịch sử của ngày khác.
        gio_vao = fields.Datetime.to_datetime(gio_vao)
        gio_ra = fields.Datetime.to_datetime(gio_ra)
        if not gio_vao or not gio_ra or gio_ra <= gio_vao:
            raise ValidationError('Giờ ra phải sau giờ vào.')
        if gio_ra > fields.Datetime.now() + timedelta(minutes=1):
            raise ValidationError('Không điều chỉnh sang thời điểm tương lai.')
        if not cung_ngay_lam_viec(self.check_in, gio_vao, gio_ra,
                                  self.mui_gio_snapshot or MUI_GIO_CA):
            raise ValidationError('Chỉ điều chỉnh giờ trong cùng ngày làm việc.')
        return super(HrAttendance, self).write({'check_in': gio_vao, 'check_out': gio_ra})

    def action_yeu_cau_dieu_chinh(self):
        self.ensure_one()
        self.check_access('read')
        return {
            'type': 'ir.actions.act_window', 'name': 'Yêu cầu điều chỉnh',
            'res_model': 'quan.ly.dieu.chinh', 'view_mode': 'form', 'target': 'current',
            'context': {'default_attendance_id': self.id,
                        'default_gio_vao_moi': self.check_in,
                        'default_gio_ra_moi': self.check_out},
        }

    @api.constrains('check_in', 'check_out')
    def _kiem_tra_thoi_diem(self):
        moc = fields.Datetime.now() + timedelta(minutes=1)
        for r in self:
            if (r.check_in and r.check_in > moc) or (r.check_out and r.check_out > moc):
                raise ValidationError('Không ghi nhận giờ chấm công trong tương lai.')
