"""Rate-limited, robots-aware HTTP. Credentials/response bodies never enter logs."""
import time
from urllib.parse import urlsplit, urljoin
from urllib.robotparser import RobotFileParser
import requests

UA = 'rnd-notice-monitor/1.1 (+https://github.com/rptymict-cyber/rnd-notice-monitor)'

class FetchError(Exception):
    pass

class Client:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': UA, 'Accept-Language': 'ko-KR'})
        self.last = 0
        self.robots = {}
        self.events = []

    def request(self, url, params=None, delay=2.1):
        time.sleep(max(0, delay - (time.monotonic() - self.last)))
        try:
            r = self.session.get(url, params=params, timeout=(10, 25), allow_redirects=False)
            if not r.encoding or r.encoding.lower() == 'iso-8859-1':
                r.encoding = r.apparent_encoding
            return r
        except requests.RequestException:
            # Exceptions can contain authenticated URLs. Never expose their text.
            raise FetchError('네트워크 연결 실패 또는 시간 초과') from None
        finally:
            self.last = time.monotonic()

    def policy(self, url):
        p = urlsplit(url)
        if p.scheme not in ('https', 'http') or p.username or p.password:
            raise FetchError('지원하지 않는 URL')
        base = f'{p.scheme}://{p.netloc}'
        if base not in self.robots:
            ru = base + '/robots.txt'
            r = self.request(ru)
            # Follow a small number of public robots redirects; never a proxy.
            for _ in range(3):
                if not r.is_redirect:
                    break
                ru = urljoin(ru, r.headers.get('Location', ''))
                if urlsplit(ru).scheme != 'https' or urlsplit(ru).hostname != p.hostname:
                    raise FetchError('robots.txt 외부 리다이렉트: 확인 필요')
                r = self.request(ru)
            rp = RobotFileParser()
            if r.status_code == 200 and ('<html' not in r.text[:500].lower()):
                rp.parse(r.text.splitlines())
                note = '규칙 확인'
            elif (r.status_code == 400 and p.hostname == 'apis.data.go.kr'
                  and 'NO_OPENAPI_SERVICE_ERROR' in r.text):
                # This gateway routes /robots.txt as an unknown API, rather than
                # publishing a robots resource (RFC9309 section2.3.1.3, 4xx).
                # Scope access to the documented, user-approved API only.
                rp.parse(['User-agent: *', 'Allow: /1721000/msitannouncementinfo/', 'Disallow: /'])
                note = '공식 API 게이트웨이 robots 미제공(HTTP400·서비스 없음)'
            elif r.status_code in (404, 410):
                rp.parse(['User-agent: *', 'Allow: /'])
                note = '규칙 파일 없음'
            else:
                self.events.append({'kind': 'robots', 'http_code': r.status_code, 'allowed': False, 'reason': '규칙 확인 불가'})
                raise FetchError('robots.txt 확인 불가: 본문 접근 보류')
            self.robots[base] = (rp, r.status_code, note)
        rp, code, note = self.robots[base]
        allowed = rp.can_fetch(UA, url)
        self.events.append({'kind': 'robots', 'http_code': code, 'allowed': allowed, 'reason': note})
        if not allowed:
            raise FetchError('robots.txt 접근 금지: 우회하지 않음')
        return max(2.1, rp.crawl_delay(UA) or 0, rp.crawl_delay('*') or 0)

    def get(self, url, params=None):
        for _ in range(5):
            delay = self.policy(url)
            r = self.request(url, params=params, delay=delay)
            self.events.append({'kind': 'content', 'http_code': r.status_code})
            if r.is_redirect:
                target = urljoin(url, r.headers.get('Location', ''))
                # Never forward an API key or a private RSS query across redirects.
                if params or urlsplit(url).query and urlsplit(target).hostname != urlsplit(url).hostname:
                    raise FetchError('인증 URL 리다이렉트: 연결 확인 필요')
                url, params = target, None
                continue
            if r.status_code != 200:
                raise FetchError(f'HTTP {r.status_code}')
            return r.text
        raise FetchError('리다이렉트 횟수 초과')
