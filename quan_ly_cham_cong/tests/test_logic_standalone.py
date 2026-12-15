import unittest
import importlib.util
from pathlib import Path
from datetime import date, datetime
spec=importlib.util.spec_from_file_location('nghiep_vu',Path(__file__).parents[1]/'models/nghiep_vu.py')
n=importlib.util.module_from_spec(spec);spec.loader.exec_module(n)
class TestLogic(unittest.TestCase):
    def test_dung_gio(self):
        b=datetime(2024,1,1,8);k=datetime(2024,1,1,17)
        self.assertEqual(n.tinh_phut(b,k,b,k),(0,0,0,0))
    def test_tre_ve_som(self):
        self.assertEqual(n.tinh_phut(datetime(2024,1,1,8,10),datetime(2024,1,1,16,45),datetime(2024,1,1,8),datetime(2024,1,1,17)),(0,10,15,0))
    def test_som_ve_tre(self):
        self.assertEqual(n.tinh_phut(datetime(2024,1,1,7,45),datetime(2024,1,1,17,30),datetime(2024,1,1,8),datetime(2024,1,1,17)),(15,0,0,30))
    def test_chua_ra(self):
        b=datetime(2024,1,1,8);k=datetime(2024,1,1,17)
        self.assertEqual(n.tinh_phut(b,None,b,k),(0,0,0,0))
    def test_khong_ca(self):
        self.assertEqual(n.tinh_phut(datetime(2024,1,1,8),None,None,None),(0,0,0,0))
    def test_giay_le(self):
        b=datetime(2024,1,1,8);k=datetime(2024,1,1,17)
        self.assertEqual(n.tinh_phut(datetime(2024,1,1,8,0,30),k,b,k),(0,0.5,0,0))
    def test_ngay_sai(self):
        self.assertFalse(n.khoang_ngay_hop_le(date(2024,2,1),date(2024,1,1)))
    def test_mot_ngay(self):
        self.assertTrue(n.khoang_ngay_hop_le(date(2024,1,1),date(2024,1,1)))
    def test_khong_ket_thuc(self):
        self.assertTrue(n.khoang_ngay_hop_le(date(2024,1,1),None))
    def test_thieu_ngay(self):
        self.assertFalse(n.khoang_ngay_hop_le(None,None))
    def test_cung_ngay_viet_nam(self):
        self.assertTrue(n.cung_ngay_lam_viec(datetime(2024,1,1,23), datetime(2024,1,2,1), datetime(2024,1,2,10)))
    def test_qua_ngay_viet_nam(self):
        self.assertFalse(n.cung_ngay_lam_viec(datetime(2024,1,1,1), datetime(2024,1,1,2), datetime(2024,1,1,17)))
    def test_thieu_gio_dieu_chinh(self):
        self.assertFalse(n.cung_ngay_lam_viec(datetime(2024,1,1,1), None, None))
    def test_mui_gio_lich_su(self):
        self.assertTrue(n.cung_ngay_lam_viec(datetime(2024,1,1,1), datetime(2024,1,1,2), datetime(2024,1,1,17), 'UTC'))
if __name__=='__main__':unittest.main(verbosity=2)
