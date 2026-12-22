"""SQLite DDL owned by the database layer.

The statements are unchanged from the original study server.  AI tables are
appended by the existing AI schema fragment, preserving the current database
initialization order and migration behavior.
"""
from interview_forge.db.ai_schema import AI_DB_SCHEMA

SCHEMA = """
CREATE TABLE IF NOT EXISTS study_events (
    id INTEGER PRIMARY KEY,
    problem_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('view', 'complete')),
    studied_at TEXT NOT NULL,
    study_date TEXT NOT NULL,
    round_no INTEGER,
    source TEXT NOT NULL DEFAULT 'learning-site',
    CHECK ((action = 'complete' AND round_no IS NOT NULL) OR
           (action = 'view' AND round_no IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_problem_round
    ON study_events(problem_id, round_no) WHERE action = 'complete';
CREATE INDEX IF NOT EXISTS ix_study_date ON study_events(study_date DESC);
CREATE INDEX IF NOT EXISTS ix_problem_activity ON study_events(problem_id, studied_at DESC);
CREATE TABLE IF NOT EXISTS content_events (
    id INTEGER PRIMARY KEY,
    module_id TEXT NOT NULL,
    content_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('view', 'complete')),
    studied_at TEXT NOT NULL,
    study_date TEXT NOT NULL,
    round_no INTEGER,
    CHECK ((action = 'complete' AND round_no IS NOT NULL) OR
           (action = 'view' AND round_no IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_content_round
    ON content_events(content_id, round_no) WHERE action = 'complete';
CREATE INDEX IF NOT EXISTS ix_content_date ON content_events(study_date DESC);
CREATE INDEX IF NOT EXISTS ix_content_activity ON content_events(content_id, studied_at DESC);
CREATE TABLE IF NOT EXISTS supplement_review_languages (
    content_id TEXT NOT NULL, study_date TEXT NOT NULL, language TEXT NOT NULL,
    PRIMARY KEY(content_id, study_date, language)
);
CREATE TABLE IF NOT EXISTS supplement_submissions (
    lc_id INTEGER PRIMARY KEY, content_id TEXT NOT NULL, status TEXT NOT NULL,
    language TEXT NOT NULL, submitted_at TEXT NOT NULL, runtime_ms INTEGER, memory_kb INTEGER
);
CREATE TABLE IF NOT EXISTS supplement_plan_pins (
    content_id TEXT PRIMARY KEY, for_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS library_reading_position (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    content_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_cards (
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    stability REAL NOT NULL,
    difficulty REAL NOT NULL,
    due_date TEXT NOT NULL,
    last_reviewed_at TEXT NOT NULL,
    scheduled_days INTEGER NOT NULL,
    reps INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    scheduler TEXT NOT NULL DEFAULT 'fsrs-4.5',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (target_type, target_id)
);
CREATE INDEX IF NOT EXISTS ix_review_cards_due ON review_cards(due_date, target_type);
-- Prefer a native chapter card once it exists, including in the forecast.
CREATE VIEW IF NOT EXISTS learning_review_cards AS
    SELECT * FROM review_cards
    WHERE NOT (target_type = 'problem' AND target_id BETWEEN '9001' AND '9010' AND length(target_id) = 4)
    UNION ALL
    SELECT 'content', 'ai-handwriting:' || target_id, stability, difficulty, due_date,
           last_reviewed_at, scheduled_days, reps, lapses, scheduler, updated_at
    FROM review_cards AS old
    WHERE target_type = 'problem' AND target_id BETWEEN '9001' AND '9010' AND length(target_id) = 4
      AND NOT EXISTS (SELECT 1 FROM review_cards WHERE target_type = 'content'
                      AND target_id = 'ai-handwriting:' || old.target_id);
CREATE TABLE IF NOT EXISTS review_logs (
    id INTEGER PRIMARY KEY,
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
    rating_name TEXT NOT NULL CHECK (rating_name IN ('again', 'hard', 'good', 'easy')),
    reviewed_at TEXT NOT NULL,
    elapsed_days INTEGER NOT NULL,
    previous_stability REAL,
    next_stability REAL NOT NULL,
    previous_difficulty REAL,
    next_difficulty REAL NOT NULL,
    scheduled_days INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'leetcode_ac'))
);
CREATE INDEX IF NOT EXISTS ix_review_logs_target ON review_logs(target_type, target_id, id DESC);
CREATE TABLE IF NOT EXISTS marks (
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    mark TEXT NOT NULL CHECK (mark IN ('mastered', 'reviewing', 'weak')),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (target_type, target_id)
);
-- 收藏：题目（problem）与书架章节（content）共用一张表。
-- module_id 冗余存储：收藏中心要按「来自哪个模块」筛选（如只看 hot100），
-- 每次查询再回表解析模块归属代价高，写入时一并记下来更直接。
CREATE TABLE IF NOT EXISTS favorites (
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    module_id TEXT NOT NULL DEFAULT '',
    module_title TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    PRIMARY KEY (target_type, target_id)
);
CREATE INDEX IF NOT EXISTS ix_favorites_created ON favorites(created_at DESC);
CREATE INDEX IF NOT EXISTS ix_favorites_module ON favorites(module_id, created_at DESC);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS acm_submissions (
    id INTEGER PRIMARY KEY,
    problem_key TEXT NOT NULL,
    language TEXT NOT NULL,
    code TEXT NOT NULL,
    accepted INTEGER NOT NULL CHECK (accepted IN (0,1)),
    submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS acm_submissions_progress ON acm_submissions(problem_key, accepted);

CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY,
    problem_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ac', 'wa')),
    lang TEXT NOT NULL DEFAULT '',
    runtime_ms INTEGER,
    memory_kb INTEGER,
    submitted_at TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'bookmarklet', 'extension', 'sync')),
    lc_id INTEGER
);
CREATE INDEX IF NOT EXISTS ix_submissions_problem ON submissions(problem_id, submitted_at DESC);
-- User-facing learning projections. The provider ledger and native judge receipts
-- retain their own identities. Existing receipts participate without a backfill.
CREATE VIEW IF NOT EXISTS hot100_learning_submissions AS
    SELECT id, problem_id, status, lang, runtime_ms, memory_kb, submitted_at, source FROM submissions
    UNION ALL
    SELECT -id, CAST(substr(problem_key, 8) AS INTEGER), CASE accepted WHEN 1 THEN 'ac' ELSE 'wa' END,
           language, NULL, NULL, strftime('%Y-%m-%dT%H:%M:%S', submitted_at, '+8 hours') || '+08:00', 'acm'
    FROM acm_submissions WHERE problem_key GLOB 'hot100-*';
-- Keep the original union available for submission history, including on
-- databases where that view already exists. Only current problems count.
CREATE VIEW IF NOT EXISTS hot100_current_submissions AS
    SELECT * FROM hot100_learning_submissions WHERE problem_id NOT BETWEEN 9001 AND 9010;
CREATE VIEW IF NOT EXISTS hot100_study_events AS
    SELECT * FROM study_events WHERE problem_id NOT BETWEEN 9001 AND 9010;

-- A manual round can also have an AC receipt. Merge both with chapter
-- completions by business day, without copying attempts or changing the ledger.
CREATE VIEW IF NOT EXISTS library_events AS
    WITH handwriting AS (
        SELECT id, 'ai-handwriting:' || problem_id AS content_id, action, studied_at,
               COALESCE(date(studied_at, '+8 hours'), study_date) AS study_date
        FROM study_events WHERE problem_id BETWEEN 9001 AND 9010
        UNION ALL
        SELECT id, 'ai-handwriting:' || problem_id, 'complete', submitted_at, date(submitted_at, '+8 hours')
        FROM hot100_learning_submissions WHERE problem_id BETWEEN 9001 AND 9010 AND status = 'ac'
        UNION ALL
        SELECT id, replace(content_id, 'hot100:', 'ai-handwriting:'), action, studied_at, study_date
        FROM content_events WHERE module_id = 'ai-handwriting'
            OR (module_id = 'hot100' AND length(content_id) = 11 AND content_id BETWEEN 'hot100:9001' AND 'hot100:9010')
    )
    SELECT id, module_id, content_id, action, studied_at, study_date, round_no
    FROM content_events WHERE module_id <> 'ai-handwriting'
        AND NOT (module_id = 'hot100' AND length(content_id) = 11 AND content_id BETWEEN 'hot100:9001' AND 'hot100:9010')
    UNION ALL
    SELECT id, 'ai-handwriting', content_id, action, studied_at, study_date, NULL
    FROM handwriting WHERE action = 'view'
    UNION ALL
    SELECT MAX(id), 'ai-handwriting', content_id, 'complete', MAX(studied_at), study_date,
           ROW_NUMBER() OVER (PARTITION BY content_id ORDER BY study_date)
    FROM handwriting WHERE action = 'complete' AND study_date IS NOT NULL
    GROUP BY content_id, study_date;
CREATE VIEW IF NOT EXISTS hot200_learning_submissions AS
    SELECT content_id, status, language, submitted_at FROM supplement_submissions
    UNION ALL
    SELECT printf('hot200-extra:%04d', CAST(substr(problem_key, 8) AS INTEGER)),
           CASE accepted WHEN 1 THEN 'ac' ELSE 'wa' END, language,
           strftime('%Y-%m-%dT%H:%M:%S', submitted_at, '+8 hours') || '+08:00'
    FROM acm_submissions WHERE problem_key GLOB 'hot200-*';
CREATE TABLE IF NOT EXISTS plan_pins (
    problem_id INTEGER PRIMARY KEY,
    for_date TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mock_exam_records (
    id INTEGER PRIMARY KEY,
    exam_at TEXT NOT NULL,
    exam_date TEXT NOT NULL,
    problem_count INTEGER NOT NULL,
    scope TEXT NOT NULL DEFAULT 'all',
    scope_label TEXT NOT NULL DEFAULT '',
    repeated_count INTEGER NOT NULL DEFAULT 0,
    category TEXT NOT NULL DEFAULT '',
    difficulty TEXT NOT NULL DEFAULT '',
    problem_ids TEXT NOT NULL DEFAULT '[]',
    used_seconds INTEGER,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_mock_exam_date ON mock_exam_records(exam_date);
CREATE TABLE IF NOT EXISTS study_duration (
    id INTEGER PRIMARY KEY,
    study_date TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    module_id TEXT,
    seconds INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_study_duration_target
    ON study_duration(study_date, target_type, target_id);
CREATE INDEX IF NOT EXISTS ix_study_duration_date ON study_duration(study_date);
CREATE TABLE IF NOT EXISTS search_events (
    id INTEGER PRIMARY KEY,
    keyword TEXT NOT NULL,
    searched_at TEXT NOT NULL,
    search_date TEXT NOT NULL,
    result_count INTEGER,
    source TEXT NOT NULL DEFAULT 'global'
);
CREATE INDEX IF NOT EXISTS ix_search_events_date ON search_events(search_date);
CREATE INDEX IF NOT EXISTS ix_search_events_keyword ON search_events(keyword);
CREATE TABLE IF NOT EXISTS daily_summary (
    summary_date TEXT PRIMARY KEY,
    view_count INTEGER NOT NULL DEFAULT 0,
    complete_count INTEGER NOT NULL DEFAULT 0,
    problem_count INTEGER NOT NULL DEFAULT 0,
    content_count INTEGER NOT NULL DEFAULT 0,
    submission_count INTEGER NOT NULL DEFAULT 0,
    review_count INTEGER NOT NULL DEFAULT 0,
    study_seconds INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_latest_activity (
    activity_date TEXT PRIMARY KEY,
    latest_at TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('problem', 'content')),
    target_id TEXT NOT NULL,
    target_title TEXT NOT NULL DEFAULT '',
    module_id TEXT
);
CREATE INDEX IF NOT EXISTS ix_daily_latest_at ON daily_latest_activity(latest_at DESC);
CREATE TABLE IF NOT EXISTS credentials (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
""" + AI_DB_SCHEMA
