from .common import public
SPEC=dict(id='koat',name='한국농업기술진흥원(KOAT)',org='한국농업기술진흥원',url='https://www.koat.or.kr/',link_re=r'/board/[^/]+/\d+/view',selectors=['.board-view-content','.board_view_con','.view_cont','.board_view','.board-view'])
def collect(client):return public(client,SPEC)
