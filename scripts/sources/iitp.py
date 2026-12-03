from .common import public
SPEC=dict(id='iitp',name='정보통신기획평가원(IITP)',org='정보통신기획평가원',url='https://www.iitp.kr/',link_re=r'board|Board|view|View',selectors=['.board_view','.view_cont'])
def collect(client):return public(client,SPEC)
