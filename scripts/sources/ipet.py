from .common import public
SPEC=dict(id='ipet',name='농림식품기술기획평가원(IPET)',org='농림식품기술기획평가원',url='https://www.ipet.re.kr/',link_re=r'board|Board|view|View',selectors=['.board_view','.view_cont'])
def collect(client):return public(client,SPEC)
