import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from update import *
class TestCollector(unittest.TestCase):
    def setUp(self):
        self.html=(ROOT/'tests/fixture47.html').read_text(encoding='utf-8'); self.url=detail_url('20261125170119381')
    def test_discover(self):
        html='''<table><tr><td><a onclick="selectDoc('20261125170119381');">2026년 감염병 표본감시 주간소식지 47주차</a></td></tr><tr><td><a href="?q_bbsDocNo=20261119172118068">2026년 감염병 표본감시 주간소식지 46주차</a></td></tr><tr><td>2026년 48주차 다른 질환</td></tr></table>'''
        self.assertEqual(discover(html)[0],((2026,47),self.url))
    def test_parse(self):
        r=parse(self.html,self.url,(2026,47));v=r['values'];self.assertEqual(r['revised'],'2026-11-27');self.assertEqual(v['flu_adm']['previous'],930);self.assertEqual(v['viral_total']['last_year'],1603);self.assertEqual(v['gi_total']['previous'],464);self.assertEqual(v['noro']['value'],125);self.assertEqual(v['noro']['change'],19);self.assertTrue(v['noro']['approx']);self.assertEqual(v['rhino_adm']['value'],392);self.assertEqual(v['rsv_pcr']['value'],5.9);self.assertNotIn('rsv_adm',v);self.assertEqual(v['hfmd_child']['value'],5.9);self.assertEqual(period(2026,47),('2026-11-15','2026-11-21'))
    def test_reject_wrong_week(self):
        with self.assertRaises(ValueError):parse(self.html,self.url,(2026,48))
    def test_reject_missing(self):
        with self.assertRaises(ValueError):parse(self.html.replace('엔테로바이러스감염증 환자는 7명','엔테로바이러스감염증 환자는 확인되지 않음'),self.url)
    def test_reject_missing_listing_id(self):
        with self.assertRaises(ValueError):discover('<table><tr><td>2026년 감염병 표본감시 주간소식지 47주차</td></tr></table>')
    def test_reject_contradiction(self):
        with self.assertRaises(ValueError):parse(self.html.replace('수는 970명','수는 900명'),self.url)
    def test_merge(self):
        r=parse(self.html,self.url);old={'values':{'rsv_adm':{'value':214,'source':'https://kdca.go.kr/bbs/kdca/42/313647/artclView.do','approx':False}}};self.assertEqual(merge(old,r)['values']['rsv_adm']['value'],214)
if __name__=='__main__':unittest.main()
