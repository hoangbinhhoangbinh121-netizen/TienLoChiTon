-- V1.1.0 Vạn Vật Khai Đạo. Chỉ thêm bảng, không sửa/xóa dữ liệu cũ.
-- Các bảng gắn user_id/owner_id KHÔNG tham chiếu players: dữ liệu theo tài khoản, còn nguyên sau luân hồi.
CREATE TABLE IF NOT EXISTS spirits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    ref TEXT NOT NULL,
    name TEXT NOT NULL,
    stage INTEGER NOT NULL DEFAULT 0 CHECK (stage BETWEEN 0 AND 6),
    exp INTEGER NOT NULL DEFAULT 0 CHECK (exp >= 0),
    personality TEXT NOT NULL,
    mood INTEGER NOT NULL DEFAULT 60,
    bond INTEGER NOT NULL DEFAULT 0,
    goal TEXT,
    goal_progress INTEGER NOT NULL DEFAULT 0,
    goals_done INTEGER NOT NULL DEFAULT 0,
    evolve_bonus INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 0,
    memory TEXT NOT NULL DEFAULT '[]',
    last_talk_day TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    UNIQUE (owner_id, kind, ref)
);
CREATE TABLE IF NOT EXISTS chronicle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    user_id INTEGER,
    epoch INTEGER NOT NULL DEFAULT 1,
    data TEXT NOT NULL DEFAULT '{}',
    ts INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chronicle_kind ON chronicle(kind, id);
CREATE TABLE IF NOT EXISTS heaven_firsts (
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    ts INTEGER NOT NULL,
    PRIMARY KEY (kind, key)
);
CREATE TABLE IF NOT EXISTS heaven_metrics (
    law TEXT PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0,
    epoch_value INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS heaven_contrib (
    user_id INTEGER NOT NULL,
    epoch INTEGER NOT NULL,
    points INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, epoch)
);
CREATE TABLE IF NOT EXISTS heaven_quests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    day_key TEXT NOT NULL,
    destiny TEXT NOT NULL,
    progress INTEGER NOT NULL DEFAULT 0,
    target INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at INTEGER NOT NULL,
    UNIQUE (user_id, day_key)
);
CREATE TABLE IF NOT EXISTS custom_realms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_id INTEGER NOT NULL,
    creator_name TEXT NOT NULL,
    name TEXT NOT NULL,
    name_norm TEXT NOT NULL UNIQUE,
    dao_id TEXT NOT NULL,
    direction TEXT NOT NULL,
    rule TEXT NOT NULL,
    condition TEXT NOT NULL,
    symbol TEXT NOT NULL,
    base_realm INTEGER NOT NULL,
    power TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'research',
    progress INTEGER NOT NULL DEFAULT 0,
    is_open INTEGER NOT NULL DEFAULT 1,
    last_research INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    recognized_at INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS custom_realm_practice (
    user_id INTEGER NOT NULL,
    realm_id INTEGER NOT NULL REFERENCES custom_realms(id),
    level INTEGER NOT NULL DEFAULT 1 CHECK (level BETWEEN 1 AND 9),
    exp INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 0,
    last_ts INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, realm_id)
);
CREATE TABLE IF NOT EXISTS doctrines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    name_norm TEXT NOT NULL UNIQUE,
    founder_id INTEGER NOT NULL,
    founder_name TEXT NOT NULL,
    dao_id TEXT NOT NULL,
    thesis TEXT NOT NULL,
    prestige INTEGER NOT NULL DEFAULT 0,
    recruiting INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active',
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS doctrine_members (
    user_id INTEGER PRIMARY KEY,
    doctrine_id INTEGER NOT NULL REFERENCES doctrines(id),
    role TEXT NOT NULL DEFAULT 'mon_do',
    contribution INTEGER NOT NULL DEFAULT 0,
    joined_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_doctrine_members ON doctrine_members(doctrine_id);
CREATE TABLE IF NOT EXISTS doctrine_techniques (
    doctrine_id INTEGER NOT NULL REFERENCES doctrines(id),
    technique_id TEXT NOT NULL,
    added_by INTEGER NOT NULL,
    ts INTEGER NOT NULL,
    PRIMARY KEY (doctrine_id, technique_id)
);
CREATE TABLE IF NOT EXISTS usage_limits (
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    ts INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS timeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    timeline_id TEXT NOT NULL,
    step INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    ending TEXT,
    started_at INTEGER NOT NULL,
    finished_at INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_timeline_active ON timeline_runs(user_id) WHERE status='active';
CREATE TABLE IF NOT EXISTS karma_seals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    other_kind TEXT NOT NULL,
    other_id TEXT NOT NULL,
    weight INTEGER NOT NULL DEFAULT 0,
    life_no INTEGER NOT NULL DEFAULT 1,
    due INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    created_at INTEGER NOT NULL,
    closed_at INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_karma_open ON karma_seals(user_id, kind, other_kind, other_id) WHERE status='open';
CREATE TABLE IF NOT EXISTS library_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    author_id INTEGER NOT NULL,
    author_name TEXT NOT NULL,
    life_no INTEGER NOT NULL DEFAULT 1,
    category TEXT NOT NULL,
    ref TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'published',
    votes INTEGER NOT NULL DEFAULT 0,
    studies INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    UNIQUE (author_id, category, ref)
);
CREATE INDEX IF NOT EXISTS idx_library_cat ON library_entries(status, category, votes);
CREATE TABLE IF NOT EXISTS library_votes (
    entry_id INTEGER NOT NULL REFERENCES library_entries(id),
    user_id INTEGER NOT NULL,
    PRIMARY KEY (entry_id, user_id)
);
CREATE TABLE IF NOT EXISTS knowledge (
    user_id INTEGER PRIMARY KEY,
    points INTEGER NOT NULL DEFAULT 0 CHECK (points >= 0),
    total INTEGER NOT NULL DEFAULT 0
);
