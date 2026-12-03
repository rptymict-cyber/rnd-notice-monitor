import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from relevance import classify_relevance

SAMPLES = [
    ('농기계 전동화 기술개발 공고', True), ('자율주행 트랙터 실증 모집', True),
    ('농업로봇 기술개발 신규지원', True), ('스마트팜 혁신기술 공고', True),
    ('피지컬 AI 기술개발 공모', True), ('Physical AI 실증 공고', True),
    ('농업용 드론 실증 공고', True), ('RTK 센서 융합 기술개발', True),
    ('ISOBUS TIM 기술개발', True), ('노지 스마트 농업 공모', True),
    ('농기계 채용 공고', False), ('스마트팜 입찰 공고', False),
    ('인공지능 기술개발 공고', False), ('AI 기술개발 공고', False),
    ('위성 기술개발 공고', False), ('드론 실증 공고', False),
    ('TIM 기술개발 공고', False), ('AIM PRAISE 기술개발 공고', False),
    ('GNSSX RTK2 기술개발 공고', False), ('의료 신약 연구개발 공고', False)
]


class RelevanceTests(unittest.TestCase):
    def test_twenty_titles(self):
        for title, expected in SAMPLES:
            with self.subTest(title=title):
                self.assertIs(classify_relevance({'title': title})['relevant'], expected)

    def test_exceptions_and_score(self):
        self.assertEqual(classify_relevance({'title': '연구개발 통합공고'})['relevant'], 'check')
        self.assertEqual(classify_relevance({'title': '신규사업 수요조사'})['relevant'], 'check')
        self.assertIs(classify_relevance({'title': '의료 채용', 'manual': True})['relevant'], True)
        item = classify_relevance({'title': '공고', 'summary': '농업로봇 연구개발'})
        self.assertIs(item['relevant'], True)
        self.assertEqual(item['relevance_score'], 4)  # strong field + weak robotics, body 2 each
        self.assertIs(classify_relevance({'title': 'AI 인공지능 기술개발'})['relevant'], False)
        self.assertIs(classify_relevance({'title': '센서 센서 연구개발'})['relevant'], False)
        self.assertIs(classify_relevance({'title': 'TIM 센서 기술개발'})['relevant'], False)
        self.assertIs(classify_relevance({'title': '관리기관 연구개발 공고'})['relevant'], False)
