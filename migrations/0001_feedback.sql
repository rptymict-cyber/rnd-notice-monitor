CREATE TABLE IF NOT EXISTS feedback (
 id TEXT PRIMARY KEY,
 category TEXT NOT NULL,
 nickname TEXT NOT NULL,
 title TEXT NOT NULL,
 keywords TEXT NOT NULL DEFAULT '',
 body TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT '검토 중' CHECK(status IN ('검토 중','반영 예정','반영 완료','보류')),
 created_at TEXT NOT NULL,
 client_hash TEXT NOT NULL,
 hidden INTEGER NOT NULL DEFAULT 0 CHECK(hidden IN (0,1))
);
CREATE INDEX IF NOT EXISTS feedback_public_date ON feedback(hidden,created_at DESC);
CREATE INDEX IF NOT EXISTS feedback_rate ON feedback(client_hash,created_at);
