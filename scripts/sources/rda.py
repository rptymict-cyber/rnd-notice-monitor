from .common import public
SPEC=dict(id='rda',name='농촌진흥청',org='농촌진흥청',url='https://www.rda.go.kr/main/mainPage.do',link_re=r'mode=view',selectors=['#contents.g-description-area'],note='공개 HTML 시범 연결; 메인 노출 공고 범위')
def collect(client):return public(client,SPEC)
