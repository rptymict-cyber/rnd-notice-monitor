"""Integration against local Wrangler + real persisted D1 SQLite, opt-in only."""
import json
import os
import unittest
import urllib.request
import urllib.error
import uuid

BASE = os.environ.get('FEEDBACK_TEST_URL')
ORIGIN = 'https://rndnoticemonitor.pages.dev'


@unittest.skipUnless(BASE, 'Set FEEDBACK_TEST_URL to a local Wrangler server')
class FeedbackHTTPTests(unittest.TestCase):
    def request(self, method='GET', value=None, origin=ORIGIN, client=None):
        headers={'Origin':origin, 'Content-Type':'application/json', 'CF-Connecting-IP':client or str(uuid.uuid4())}
        req=urllib.request.Request(BASE, data=json.dumps(value).encode() if value is not None else None, headers=headers, method=method)
        try: response=urllib.request.urlopen(req,timeout=10)
        except urllib.error.HTTPError as error: response=error
        raw=response.read()
        return response.status, json.loads(raw) if raw else {}, response.headers

    def value(self):
        return dict(id=str(uuid.uuid4()),category='관심 키워드',nickname='테스트',title='농업용 드론',keywords='정밀방제',body='<img src=x onerror=alert(1)> 일반 텍스트')

    def test_persisted_readback_and_idempotent_retry(self):
        value=self.value()
        code,data,_=self.request('POST',value)
        self.assertEqual(code,201)
        self.assertEqual(data['item']['status'],'검토 중')
        code,data,_=self.request('POST',value)
        self.assertEqual(code,200)
        _,listing,headers=self.request()  # separate HTTP client / no cookie
        self.assertEqual(sum(i['id']==value['id'] for i in listing['items']),1)
        self.assertNotIn('client_hash',listing['items'][0])
        self.assertEqual(headers['Cache-Control'],'no-store')

    def test_invalid_lengths_and_types(self):
        for key,bad in [('title',''),('body','a'*1501),('category','invalid'),('id','-'*36),('nickname',[])]:
            value=self.value();value[key]=bad
            self.assertEqual(self.request('POST',value)[0],400)

    def test_block_foreign_origin_and_missing_origin(self):
        self.assertEqual(self.request('POST',self.value(),origin='https://untrusted.example')[0],403)
        self.assertEqual(self.request('POST',self.value(),origin='')[0],403)

    def test_rate_limit(self):
        client=str(uuid.uuid4())
        self.assertEqual([self.request('POST',self.value(),client=client)[0] for _ in range(6)],[201]*5+[429])

    def test_method_and_cross_origin_read(self):
        self.assertEqual(self.request('DELETE')[0],405)
        code,_,headers=self.request(origin='https://rptymict-cyber.github.io')
        self.assertEqual(code,200)
        self.assertEqual(headers['Access-Control-Allow-Origin'],'https://rptymict-cyber.github.io')

    def test_client_cannot_set_status(self):
        value=self.value();value['status']='반영 완료'
        _,data,_=self.request('POST',value)
        self.assertEqual(data['item']['status'],'검토 중')
