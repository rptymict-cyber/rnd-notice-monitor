import os
from bs4 import BeautifulSoup
from net import FetchError
SPEC=dict(id='msit',name='과학기술정보통신부 사업공고 API',org='과학기술정보통신부',secret='DATA_GO_KR_KEY',selectors=[])
URL='https://apis.data.go.kr/1721000/msitannouncementinfo/businessAnnouncMentList'
def parse(text):
    soup=BeautifulSoup(text,'xml');code=soup.find('resultCode')
    if code and code.text.strip() not in ('00','0','0000'):raise FetchError('API 인증 또는 응답 오류: 활용신청 확인 필요')
    if not soup.find('body'):raise FetchError('사업공고 API 응답 형식 확인 필요')
    rows=[]
    for node in soup.find_all('item'):
        def val(*names):return next((node.find(n).get_text(' ',strip=True) for n in names if node.find(n)),'')
        rows.append(dict(title=val('subject','title'),link=val('viewUrl','url'),published=val('pressDt','regDate','register','date')))
    if soup.find_all('item') and not any(r['title'] and r['link'] for r in rows):raise FetchError('API 필드 매핑 확인 필요')
    return rows
def collect(client):
    rows=parse(client.get(URL,dict(ServiceKey=os.environ['DATA_GO_KR_KEY'],pageNo='1',numOfRows='50',returnType='xml')))
    return rows,dict(raw_count=len(rows),note='공식 API 목록 수신; 접수 일정은 공식 원문에서 확인')
