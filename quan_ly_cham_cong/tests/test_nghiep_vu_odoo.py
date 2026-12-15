"""Chạy trên database thử nghiệm Odoo 20; không chạy trên dữ liệu đang sử dụng."""
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import ValidationError, AccessError
from odoo import fields
from datetime import timedelta


@tagged('post_install', '-at_install')
class TestNghiepVu(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ca = cls.env['quan.ly.ca.lam.viec'].create({'name':'Ca kiểm thử', 'gio_bat_dau':8, 'gio_ket_thuc':17})
        cls.nv = cls.env['hr.employee'].create({'name':'Nhân viên kiểm thử', 'ca_lam_viec_id':cls.ca.id})
        cls.ngay = fields.Date.to_date('2024-01-15')
        cls.lich = cls.env['quan.ly.phan.ca'].create({'employee_id':cls.nv.id,'ca_lam_viec_id':cls.ca.id,'tu_ngay':cls.ngay})

    def _cham_cong(self):
        return self.env['hr.attendance'].create({'employee_id':self.nv.id,'check_in':'2024-01-15 02:00:00','check_out':'2024-01-15 09:00:00'})

    def test_ca_sai(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.ca.write({'gio_ket_thuc':7})

    def test_lich_trung(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.lich.copy()

    def test_snapshot_khong_doi(self):
        a=self._cham_cong()
        truoc=(a.ten_ca_snapshot,a.bat_dau_ca,a.ket_thuc_ca)
        self.ca.write({'name':'Tên mới','gio_bat_dau':9})
        self.nv.write({'ca_lam_viec_id':False})
        a.invalidate_recordset()
        self.assertEqual(truoc,(a.ten_ca_snapshot,a.bat_dau_ca,a.ket_thuc_ca))

    def test_cam_sua_snapshot(self):
        a=self._cham_cong()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            a.write({'ten_ca_snapshot':'Giả mạo'})

    def test_gio_ra_da_dong_phai_qua_duyet(self):
        a=self._cham_cong()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            a.write({'check_out':'2024-01-15 10:00:00'})

    def test_khong_xoa_ca_da_dung(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.ca.unlink()

    def test_khong_suy_doan_ca_qua_khu(self):
        self.lich.unlink()
        a=self._cham_cong()
        self.assertEqual(a.trang_thai_ca,'no_shift')
        self.assertFalse(a.ten_ca_snapshot)

    def test_khong_ghi_tuong_lai(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['hr.attendance'].create({'employee_id':self.nv.id,'check_in':fields.Datetime.now()+timedelta(days=1)})

    def test_khong_gia_mao_trang_thai_duyet(self):
        a=self._cham_cong()
        r=self.env['quan.ly.dieu.chinh'].create({'attendance_id':a.id,'gio_vao_moi':a.check_in,'gio_ra_moi':a.check_out,'ly_do':'Kiểm thử','state':'approved'})
        self.assertEqual(r.state,'pending')
        with self.assertRaises(AccessError), self.cr.savepoint():
            r.write({'state':'approved'})

    def test_ket_thuc_lich_ca_luu_tru(self):
        self.ca.active = False
        self.lich.write({'den_ngay': self.ngay})
        self.assertEqual(self.lich.den_ngay, self.ngay)

    def test_cam_tao_lich_ca_luu_tru(self):
        self.ca.active = False
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.lich.copy({'tu_ngay': self.ngay + timedelta(days=10)})

    def test_mui_gio_va_so_phut(self):
        self.nv.resource_id.tz = 'UTC'
        a = self._cham_cong()
        self.assertEqual(a.mui_gio_snapshot, 'Asia/Ho_Chi_Minh')
        self.assertEqual(a.phut_di_tre, 60)
        self.assertEqual(a.phut_ve_som, 60)

    def test_cam_dieu_chinh_qua_ngay(self):
        a = self._cham_cong()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['quan.ly.dieu.chinh'].create({
                'attendance_id': a.id, 'gio_vao_moi': a.check_in,
                'gio_ra_moi': a.check_out + timedelta(days=1), 'ly_do': 'Kiểm thử'})
