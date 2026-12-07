import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sources import rda,iris
from relevance import classify_relevance
from domain import make_item
from collect import run
from net import FetchError
from contextlib import redirect_stdout
from io import StringIO

TITLE='2027년도 농촌진흥청 농업과학기술 연구개발사업 신규과제 1차공모'
LIST='''<div class="total_page">전체 <b>1</b>건</div><li>농촌진흥청 &gt; 농촌진흥청
<a onclick="f_bsnsAncmBtinSituListForm_view('025097','ancmIng'); return false;">'''+TITLE+'''</a>
공고일자 : 2026-12-07</li>'''
DETAIL='''<li class="write"><strong>소관부처</strong><span>농촌진흥청</span></li>
<li class="write"><strong>공고명</strong><span>'''+TITLE+'''</span></li>
<li class="write"><strong>공고일자</strong><span>2026-12-07</span></li>
<li class="write"><strong>접수기간</strong><span>2026-12-07 ~ 2027-01-05</span></li>
<div class="tb_contents"><div class="se-contents">농촌진흥청에서는 국가전략 산업으로 농업 연구개발 신규과제를 공모합니다.</div></div>'''

class FakeClient:
    def __init__(self,lookup):self.lookup=lookup;self.events=[];self.calls=[]
    def get(self,url):
        self.calls.append(url)
        return self.lookup(url)

class CoverageTests(unittest.TestCase):
    def test_real_call_header_dates_and_umbrella_protection(self):
        rows,total=iris.parse_list(LIST)
        self.assertEqual((total,len(rows)),(1,1))
        row=rows[0];row.update(iris.parse_detail(DETAIL))
        item=make_item(row,iris.SPEC)
        self.assertEqual((item['start'],item['date']),('2026-12-07','2027-01-05'))
        self.assertEqual(item['post_id'],'www.iris.go.kr/contents/retrieveBsnsAncmView.do:ancmId=025097')
        result=classify_relevance(item)
        self.assertEqual(result['relevant'],'check')
        self.assertTrue(result['coverage_priority'])

    def test_preannouncement_not_hidden_without_specific_keywords(self):
        for title in [TITLE.replace('1차공모','공모 사전예고'),'2027년 농업 연구개발사업 시행계획','농업 연구개발 통합 공고']:
            self.assertEqual(classify_relevance({'title':title})['relevant'],'check')
        self.assertFalse(classify_relevance({'title':'농업 연구개발 신규과제 용역 입찰'})['relevant'])
        self.assertFalse(classify_relevance({'title':'의료 연구개발 신규과제 공모'})['coverage_priority'])

    def test_list_reports_structure_breaks_and_wrong_agency(self):
        with self.assertRaises(FetchError):iris.parse_list('<html>오류</html>')
        with self.assertRaises(FetchError):iris.parse_list('<div class="total_page">1건</div>')
        self.assertEqual(iris.parse_list('<div class="total_page">0건</div>'),([],0))
        with self.assertRaises(FetchError):iris.parse_detail(DETAIL.replace('농촌진흥청','다른 기관'))

    def test_iris_partial_failure_retains_discovered_call(self):
        def lookup(url):
            if 'ancmPre' in url:raise FetchError('접수예정 실패')
            return DETAIL if 'retrieveBsnsAncmView' in url else LIST
        rows,meta=iris.collect(FakeClient(lookup))
        self.assertEqual(len(rows),1)
        self.assertTrue(meta['partial_failure'])
        self.assertEqual(rows[0]['application_range'],'2026-12-07 ~ 2027-01-05')

    def test_rda_update_count_links_and_real_pagination(self):
        def lookup(url):
            page='2' if 'currPage=2' in url else '1'
            return f'<tr><td><a href="/board/board.do?prgId=nei_ancmttEntry&dataNo={100+int(page)}&mode=updateCnt">농업 연구개발 신규과제 {page}차공모</a></td><td>2026-12-07</td></tr>'+('<a href="?currPage=2">2</a>' if page=='1' else '')
        rows,meta=rda.collect(FakeClient(lookup))
        self.assertEqual((len(rows),meta['pages_checked']),(2,2))
        self.assertFalse(meta['partial_failure'])
        self.assertEqual(rows[0]['published'],'2026-12-07')

    def test_repeated_rda_pages_warn_instead_of_false_coverage(self):
        def lookup(url):return f'<a href="/board/board.do?dataNo=101&mode=updateCnt&currPage={2 if "currPage=2" in url else 1}">농업 연구개발 신규과제 공모</a><a href="?currPage=2">2</a>'
        rows,meta=rda.collect(FakeClient(lookup))
        self.assertEqual(len(rows),1)
        self.assertTrue(meta['partial_failure'])

    def test_collector_audits_discovered_records_saved(self):
        def lookup(url):return DETAIL if 'retrieveBsnsAncmView' in url else '<div class="total_page">0건</div>' if 'ancmPre' in url else LIST
        db={'items':[]}
        with redirect_stdout(StringIO()):run(db,client=FakeClient(lookup),adapters=[iris])
        self.assertEqual(len(db['items']),1)
        self.assertEqual(db['sources'][0]['missing_candidates'],0)
        self.assertTrue(db['items'][0]['coverage_priority'])
