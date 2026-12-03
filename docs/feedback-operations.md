# 의견 게시판 운영

- 공유 주소: https://rndnoticemonitor.pages.dev/
- 공고 JSON과 의견 DB는 별개입니다. 재배포·수집 실행이 의견을 초기화하지 않습니다.
- 글은 로그인 없이 공개됩니다. 닉네임은 본인 인증이 아닙니다. 비공개 자료·연락처·키를 쓰지 마세요.
- 제안은 자동으로 키워드 사전에 반영되지 않습니다.
- DB: Cloudflare D1 `rnd-notice-feedback`, Pages binding `FEEDBACK_DB`.
- Functions는 `/api/*`에서만 실행합니다. 기존 GitHub Pages 게시판도 같은 서버를 이용합니다.
- 서버는 입력 길이, JSON 요청 출처, 파라미터 바인딩, 10분당 5건 제한을 적용합니다. 동일 회사 네트워크에서는 제한을 공유할 수 있습니다. 완전한 스팸 차단이나 영구 보존 보장은 아닙니다.

## 소유자 관리

Cloudflare 계정 로그인 → Storage & databases → D1 → rnd-notice-feedback → Explore Data 또는 Console.
공개 API로는 글 상태 변경·삭제를 할 수 없습니다. 관리자는 실제 글 ID를 확인한 뒤 다음처럼 상태를 바꾸거나 숨길 수 있습니다.

```sql
SELECT id, title, status, hidden, created_at FROM feedback ORDER BY created_at DESC;
UPDATE feedback SET status = '반영 예정' WHERE id = '확인한 글 ID';
UPDATE feedback SET hidden = 1 WHERE id = '확인한 글 ID';
```

`hidden=1`은 복구 가능한 숨김이며 DB에서 지우지 않습니다. 다시 공개하려면 `hidden=0`으로 설정합니다.
관리용 Cloudflare 계정이나 인증정보를 게시판에 공유하지 마세요. 서비스/계정/DB 삭제 및 제공자 장애로 데이터가 사라질 수 있으므로 중요한 의견은 소유자가 주기적으로 내보내 보관하세요.
