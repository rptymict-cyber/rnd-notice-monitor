from .common import public
SPEC=dict(id='keit',name='한국산업기술기획평가원(KEIT)',org='한국산업기술기획평가원',url='https://itech.keit.re.kr/bsnsancm/retrieveSprtBsnsAncmList.do',link_re=r'Ancm.*(?:View|Detail)|(?:View|Detail).*Ancm',selectors=['.view_cont','.board_view'],note='공개 게시판 시범 연결; 동적 목록은 확인 필요')
def collect(client):return public(client,SPEC)
