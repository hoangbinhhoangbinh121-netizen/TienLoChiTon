# Database schema — Thái Sơ Đạo Giới

Nguồn chuẩn: `migrations/001_init.sql` (áp dụng tự động bởi `bot/core/migrations.py`, ghi nhận trong `schema_migrations`; migration chỉ thêm, không bao giờ xóa dữ liệu người chơi).

Quy ước:
- SQLite WAL, `foreign_keys=ON`, một kết nối ghi tuần tự (`BEGIN IMMEDIATE`) + một kết nối đọc.
- Số dư tiền tệ & tu vi lưu dạng **TEXT số nguyên thập phân** (`bot/core/bignum.py`) → không dùng float, không giới hạn 64-bit.
- Bảng lịch sử nhận thưởng (`reward_transactions`, `giftcode_redemptions`, `compensation_claims`, `welfare_claims`, `mail_claims`) **không** cascade theo `players` → luân hồi không làm mất lịch sử, không nhận lại thưởng.
- `reward_transactions.idempotency_key` UNIQUE: chống cấp trùng. `event_outbox` + `event_handled`: event bền vững, xử lý idempotent sau restart.

Tổng số bảng: **64** (+ `schema_migrations` do trình chạy migration tạo).

### accounts
- `user_id` INTEGER PRIMARY KEY
- `first_seen` INTEGER NOT NULL
- `newbie_claimed` INTEGER NOT NULL DEFAULT 0
- `lives` INTEGER NOT NULL DEFAULT 0
- `last_root_reroll` INTEGER NOT NULL DEFAULT 0

### players
- `player_id` INTEGER PRIMARY KEY REFERENCES accounts(user_id)
- `dao_hieu` TEXT NOT NULL
- `dao_hieu_norm` TEXT NOT NULL UNIQUE
- `origin` TEXT NOT NULL
- `orientation` TEXT NOT NULL
- `start_region` TEXT NOT NULL
- `current_region` TEXT NOT NULL
- `active_title` TEXT
- `life_no` INTEGER NOT NULL DEFAULT 1
- `karma` INTEGER NOT NULL DEFAULT 0
- `created_at` INTEGER NOT NULL
- `last_active` INTEGER NOT NULL
- `home_guild` INTEGER
- `settings` TEXT NOT NULL DEFAULT '{}'
- `inheritance` TEXT NOT NULL DEFAULT '{}'

### player_stats
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `can_co` INTEGER NOT NULL DEFAULT 10,
- `linh_luc` INTEGER NOT NULL DEFAULT 50
- `than_hon` INTEGER NOT NULL DEFAULT 10
- `the_chat` INTEGER NOT NULL DEFAULT 10
- `ngo_tinh` INTEGER NOT NULL DEFAULT 5
- `khi_van` INTEGER NOT NULL DEFAULT 5
- `dao_tam` INTEGER NOT NULL DEFAULT 10
- `impurity` INTEGER NOT NULL DEFAULT 30,
- `fatigue` INTEGER NOT NULL DEFAULT 0,
- `fatigue_ts` INTEGER NOT NULL DEFAULT 0
- `cam_ngo` INTEGER NOT NULL DEFAULT 0,
- `dao_luc` TEXT NOT NULL DEFAULT '0',
- `breakthrough_bonus` INTEGER NOT NULL DEFAULT 0

### player_realms
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `realm_idx` INTEGER NOT NULL DEFAULT 0
- `sub_stage` INTEGER NOT NULL DEFAULT 0
- `limit_breaks` INTEGER NOT NULL DEFAULT 0
- `trials_done` TEXT NOT NULL DEFAULT '[]'
- `fail_count` INTEGER NOT NULL DEFAULT 0
- `last_breakthrough_ts` INTEGER NOT NULL DEFAULT 0
- `highest_realm` INTEGER NOT NULL DEFAULT 0

### player_cultivation
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `tu_vi` TEXT NOT NULL DEFAULT '0'
- `total_tu_vi` TEXT NOT NULL DEFAULT '0'
- `last_cultivate_ts` INTEGER NOT NULL DEFAULT 0
- `sessions` INTEGER NOT NULL DEFAULT 0
- `closed_mode` TEXT
- `closed_start` INTEGER
- `closed_hours` INTEGER
- `last_ngodao_ts` INTEGER NOT NULL DEFAULT 0
- `last_explore_ts` INTEGER NOT NULL DEFAULT 0

### player_buffs
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `buff_key` TEXT NOT NULL
- `pct` INTEGER NOT NULL
- `expires_at` INTEGER NOT NULL
- `source` TEXT NOT NULL

### player_meridians
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `meridian_idx` INTEGER NOT NULL
- `level` INTEGER NOT NULL DEFAULT 0
- `progress` INTEGER NOT NULL DEFAULT 0

### player_talents
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `root_id` TEXT NOT NULL
- `root_purity` INTEGER NOT NULL
- `body_id` TEXT NOT NULL
- `mutation_id` TEXT
- `root_affinity` TEXT NOT NULL DEFAULT '{}'
- `last_change_ts` INTEGER NOT NULL DEFAULT 0
- `history` TEXT NOT NULL DEFAULT '[]'

### player_dao_seeds
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `name` TEXT NOT NULL
- `stage` INTEGER NOT NULL DEFAULT 0
- `growth` INTEGER NOT NULL DEFAULT 0
- `stability` INTEGER NOT NULL DEFAULT 60
- `branches` TEXT NOT NULL DEFAULT '{}'
- `fusion` TEXT
- `history` TEXT NOT NULL DEFAULT '[]'

### player_daos
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `dao_id` TEXT NOT NULL
- `level` INTEGER NOT NULL DEFAULT 0
- `exp` INTEGER NOT NULL DEFAULT 0
- `is_main` INTEGER NOT NULL DEFAULT 0

### player_dao_fragments
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `dao_id` TEXT NOT NULL
- `count` INTEGER NOT NULL DEFAULT 0 CHECK (count >= 0)
- `combined_total` INTEGER NOT NULL DEFAULT 0

### custom_techniques
- `technique_id` TEXT PRIMARY KEY
- `creator_id` INTEGER NOT NULL
- `name` TEXT NOT NULL
- `data` TEXT NOT NULL
- `created_at` INTEGER NOT NULL

### player_techniques
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `technique_id` TEXT NOT NULL
- `mastery` INTEGER NOT NULL DEFAULT 0
- `stage` INTEGER NOT NULL DEFAULT 0
- `is_main` INTEGER NOT NULL DEFAULT 0
- `flaw_fixed` INTEGER NOT NULL DEFAULT 0
- `learned_at` INTEGER NOT NULL

### player_skills
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `skill_id` TEXT NOT NULL
- `level` INTEGER NOT NULL DEFAULT 1
- `slot` INTEGER

### player_inventory
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `item_id` TEXT NOT NULL
- `qty` INTEGER NOT NULL CHECK (qty >= 0)
- `locked` INTEGER NOT NULL DEFAULT 0

### player_currencies
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `currency` TEXT NOT NULL
- `amount` TEXT NOT NULL DEFAULT '0'

### item_instances
- `instance_id` TEXT PRIMARY KEY
- `item_id` TEXT NOT NULL
- `owner_id` INTEGER REFERENCES players(player_id)
- `level` INTEGER NOT NULL DEFAULT 0
- `inscriptions` TEXT NOT NULL DEFAULT '[]'
- `sentience` INTEGER NOT NULL DEFAULT 0
- `memory` TEXT NOT NULL DEFAULT '[]'
- `locked` INTEGER NOT NULL DEFAULT 0
- `inheritable` INTEGER NOT NULL DEFAULT 0
- `origin` TEXT NOT NULL
- `created_at` INTEGER NOT NULL
- `destroyed` INTEGER NOT NULL DEFAULT 0

### player_artifacts
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `slot` TEXT NOT NULL
- `instance_id` TEXT NOT NULL UNIQUE REFERENCES item_instances(instance_id)

### player_beasts
- `beast_uid` INTEGER PRIMARY KEY AUTOINCREMENT
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `species_id` TEXT NOT NULL
- `nickname` TEXT
- `level` INTEGER NOT NULL DEFAULT 1
- `exp` INTEGER NOT NULL DEFAULT 0
- `bond` INTEGER NOT NULL DEFAULT 0
- `bloodline` INTEGER NOT NULL DEFAULT 0
- `personality` TEXT NOT NULL
- `skills` TEXT NOT NULL DEFAULT '[]'
- `active` INTEGER NOT NULL DEFAULT 0
- `in_inner_world` INTEGER NOT NULL DEFAULT 0
- `obtained_at` INTEGER NOT NULL

### inner_worlds
- `player_id` INTEGER PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE
- `stage` INTEGER NOT NULL DEFAULT 0
- `area` INTEGER NOT NULL DEFAULT 1
- `balance` INTEGER NOT NULL DEFAULT 0
- `terrains` TEXT NOT NULL DEFAULT '{}'
- `laws` TEXT NOT NULL DEFAULT '[]'
- `last_harvest_ts` INTEGER NOT NULL DEFAULT 0
- `civilization` INTEGER NOT NULL DEFAULT 0

### inner_world_buildings
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `building_id` TEXT NOT NULL
- `level` INTEGER NOT NULL DEFAULT 1

### player_professions
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `profession_id` TEXT NOT NULL
- `level` INTEGER NOT NULL DEFAULT 1
- `exp` INTEGER NOT NULL DEFAULT 0
- `specs` TEXT NOT NULL DEFAULT '[]'
- `crafted` INTEGER NOT NULL DEFAULT 0

### player_regions
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `region_id` TEXT NOT NULL
- `discovered_at` INTEGER NOT NULL
- `explore_count` INTEGER NOT NULL DEFAULT 0

### player_titles
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `title_id` TEXT NOT NULL
- `obtained_at` INTEGER NOT NULL

### player_counters
- `player_id` INTEGER NOT NULL
- `counter` TEXT NOT NULL
- `value` INTEGER NOT NULL DEFAULT 0

### player_past_lives
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `user_id` INTEGER NOT NULL REFERENCES accounts(user_id)
- `life_no` INTEGER NOT NULL
- `dao_hieu` TEXT NOT NULL
- `snapshot` TEXT NOT NULL
- `dao_qua` INTEGER NOT NULL DEFAULT 0
- `ended_at` INTEGER NOT NULL

### world_regions
- `region_id` TEXT PRIMARY KEY
- `development` INTEGER NOT NULL DEFAULT 0
- `community_progress` TEXT NOT NULL DEFAULT '0'
- `weather` TEXT
- `weather_until` INTEGER NOT NULL DEFAULT 0

### world_events
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `event_key` TEXT NOT NULL
- `region_id` TEXT
- `start_ts` INTEGER NOT NULL
- `end_ts` INTEGER NOT NULL
- `data` TEXT NOT NULL DEFAULT '{}'

### world_state
- `key` TEXT PRIMARY KEY
- `value` TEXT NOT NULL

### npcs
- `npc_id` TEXT PRIMARY KEY
- `realm_idx` INTEGER NOT NULL
- `region_id` TEXT NOT NULL
- `state` TEXT NOT NULL DEFAULT 'idle'
- `mood` INTEGER NOT NULL DEFAULT 50
- `wealth` TEXT NOT NULL DEFAULT '1000'
- `progress` INTEGER NOT NULL DEFAULT 0
- `goal` TEXT NOT NULL
- `sect_id` INTEGER
- `inventory` TEXT NOT NULL DEFAULT '{}'
- `reputation` INTEGER NOT NULL DEFAULT 0
- `last_tick` INTEGER NOT NULL DEFAULT 0
- `log` TEXT NOT NULL DEFAULT '[]'

### npc_memories
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `npc_id` TEXT NOT NULL REFERENCES npcs(npc_id)
- `player_id` INTEGER
- `kind` TEXT NOT NULL
- `content` TEXT NOT NULL
- `ts` INTEGER NOT NULL

### npc_relationships
- `npc_id` TEXT NOT NULL REFERENCES npcs(npc_id)
- `other_kind` TEXT NOT NULL,
- `other_id` TEXT NOT NULL
- `favor` INTEGER NOT NULL DEFAULT 0
- `last_interaction` INTEGER NOT NULL DEFAULT 0

### sects
- `sect_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `name` TEXT NOT NULL
- `name_norm` TEXT NOT NULL UNIQUE
- `leader_id` INTEGER NOT NULL
- `level` INTEGER NOT NULL DEFAULT 1
- `linh_mach` INTEGER NOT NULL DEFAULT 1
- `buildings` TEXT NOT NULL DEFAULT '{}'
- `reputation` INTEGER NOT NULL DEFAULT 0
- `description` TEXT NOT NULL DEFAULT ''
- `recruiting` INTEGER NOT NULL DEFAULT 1
- `created_at` INTEGER NOT NULL
- `disbanded` INTEGER NOT NULL DEFAULT 0

### sect_members
- `sect_id` INTEGER NOT NULL REFERENCES sects(sect_id)
- `player_id` INTEGER NOT NULL UNIQUE REFERENCES players(player_id) ON DELETE CASCADE
- `role` TEXT NOT NULL DEFAULT 'de_tu'
- `contribution` INTEGER NOT NULL DEFAULT 0
- `joined_at` INTEGER NOT NULL

### sect_applications
- `sect_id` INTEGER NOT NULL REFERENCES sects(sect_id)
- `player_id` INTEGER NOT NULL
- `created_at` INTEGER NOT NULL

### sect_treasury
- `sect_id` INTEGER NOT NULL REFERENCES sects(sect_id)
- `asset` TEXT NOT NULL,
- `amount` TEXT NOT NULL DEFAULT '0'

### sect_treasury_logs
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `sect_id` INTEGER NOT NULL
- `player_id` INTEGER NOT NULL
- `action` TEXT NOT NULL
- `asset` TEXT NOT NULL
- `amount` TEXT NOT NULL
- `ts` INTEGER NOT NULL

### sect_library
- `sect_id` INTEGER NOT NULL REFERENCES sects(sect_id)
- `technique_id` TEXT NOT NULL
- `donated_by` INTEGER NOT NULL
- `ts` INTEGER NOT NULL

### sect_relations
- `sect_a` INTEGER NOT NULL
- `sect_b` INTEGER NOT NULL
- `relation` TEXT NOT NULL,
- `since` INTEGER NOT NULL

### sect_logs
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `sect_id` INTEGER NOT NULL
- `text` TEXT NOT NULL
- `ts` INTEGER NOT NULL

### quests
- `quest_id` TEXT PRIMARY KEY
- `category` TEXT NOT NULL
- `data` TEXT NOT NULL

### player_quests
- `player_id` INTEGER NOT NULL REFERENCES players(player_id) ON DELETE CASCADE
- `quest_id` TEXT NOT NULL
- `period_key` TEXT NOT NULL
- `progress` TEXT NOT NULL DEFAULT '[]'
- `status` TEXT NOT NULL DEFAULT 'active',
- `updated_at` INTEGER NOT NULL

### achievements
- `achievement_id` TEXT PRIMARY KEY
- `data` TEXT NOT NULL

### player_achievements
- `player_id` INTEGER NOT NULL
- `achievement_id` TEXT NOT NULL
- `obtained_at` INTEGER NOT NULL
- `life_no` INTEGER NOT NULL DEFAULT 1

### giftcodes
- `code_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `code` TEXT NOT NULL UNIQUE
- `name` TEXT NOT NULL
- `description` TEXT NOT NULL DEFAULT ''
- `kind` TEXT NOT NULL
- `rewards` TEXT NOT NULL
- `start_ts` INTEGER NOT NULL DEFAULT 0
- `end_ts` INTEGER NOT NULL DEFAULT 0,
- `total_limit` INTEGER NOT NULL DEFAULT 0,
- `per_user_limit` INTEGER NOT NULL DEFAULT 1
- `used_count` INTEGER NOT NULL DEFAULT 0
- `min_realm` INTEGER NOT NULL DEFAULT 0
- `guild_id` INTEGER
- `target_user` INTEGER
- `status` TEXT NOT NULL DEFAULT 'active',
- `created_by` INTEGER NOT NULL
- `version` TEXT NOT NULL
- `created_at` INTEGER NOT NULL

### giftcode_redemptions
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `code_id` INTEGER NOT NULL REFERENCES giftcodes(code_id)
- `player_id` INTEGER NOT NULL
- `seq` INTEGER NOT NULL
- `guild_id` INTEGER
- `ts` INTEGER NOT NULL

### compensation_packages
- `package_id` TEXT PRIMARY KEY
- `name` TEXT NOT NULL
- `kind` TEXT NOT NULL
- `version` TEXT NOT NULL
- `reason` TEXT NOT NULL DEFAULT ''
- `incident_start` INTEGER
- `incident_end` INTEGER
- `released_at` INTEGER
- `scope` TEXT NOT NULL DEFAULT 'all',
- `guild_ids` TEXT NOT NULL DEFAULT '[]'
- `rewards` TEXT NOT NULL
- `min_realm` INTEGER NOT NULL DEFAULT 0
- `created_before` INTEGER,
- `retroactive` INTEGER NOT NULL DEFAULT 0
- `permanent` INTEGER NOT NULL DEFAULT 0
- `expires_at` INTEGER NOT NULL DEFAULT 0
- `status` TEXT NOT NULL DEFAULT 'draft',
- `legacy` INTEGER NOT NULL DEFAULT 0
- `created_by` INTEGER NOT NULL
- `created_at` INTEGER NOT NULL

### compensation_eligibility
- `package_id` TEXT NOT NULL REFERENCES compensation_packages(package_id)
- `player_id` INTEGER NOT NULL
- `status` TEXT NOT NULL DEFAULT 'eligible',
- `note` TEXT

### compensation_claims
- `package_id` TEXT NOT NULL REFERENCES compensation_packages(package_id)
- `player_id` INTEGER NOT NULL
- `claimed_at` INTEGER NOT NULL
- `source` TEXT NOT NULL DEFAULT 'live',

### legacy_reward_mappings
- `old_key` TEXT PRIMARY KEY
- `new_reward` TEXT NOT NULL
- `confirmed_by` INTEGER NOT NULL
- `confirmed_at` INTEGER NOT NULL

### legacy_reconciliation
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `package_id` TEXT
- `player_ref` TEXT
- `reason` TEXT NOT NULL
- `raw` TEXT NOT NULL
- `resolved` INTEGER NOT NULL DEFAULT 0
- `created_at` INTEGER NOT NULL

### legacy_imports
- `batch_hash` TEXT PRIMARY KEY
- `imported_by` INTEGER NOT NULL
- `imported_at` INTEGER NOT NULL
- `summary` TEXT NOT NULL

### reward_transactions
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `player_id` INTEGER NOT NULL
- `idempotency_key` TEXT NOT NULL UNIQUE
- `source` TEXT NOT NULL
- `rewards` TEXT NOT NULL
- `ts` INTEGER NOT NULL

### mail
- `mail_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `recipient_id` INTEGER,
- `guild_id` INTEGER
- `sender` TEXT NOT NULL
- `title` TEXT NOT NULL
- `body` TEXT NOT NULL
- `attachments` TEXT NOT NULL DEFAULT '[]'
- `created_at` INTEGER NOT NULL
- `expires_at` INTEGER NOT NULL DEFAULT 0
- `min_created_before` INTEGER

### mail_claims
- `mail_id` INTEGER NOT NULL REFERENCES mail(mail_id)
- `player_id` INTEGER NOT NULL
- `read_at` INTEGER
- `claimed_at` INTEGER
- `archived` INTEGER NOT NULL DEFAULT 0

### welfare_claims
- `player_id` INTEGER NOT NULL
- `claim_key` TEXT NOT NULL
- `claimed_at` INTEGER NOT NULL

### checkins
- `player_id` INTEGER PRIMARY KEY
- `streak` INTEGER NOT NULL DEFAULT 0
- `total` INTEGER NOT NULL DEFAULT 0
- `last_day` TEXT

### shop_purchases
- `player_id` INTEGER NOT NULL
- `item_id` TEXT NOT NULL
- `day_key` TEXT NOT NULL
- `qty` INTEGER NOT NULL DEFAULT 0

### market_listings
- `listing_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `seller_id` INTEGER NOT NULL
- `item_id` TEXT NOT NULL
- `instance_id` TEXT
- `qty` INTEGER NOT NULL CHECK (qty > 0)
- `price` TEXT NOT NULL
- `currency` TEXT NOT NULL
- `status` TEXT NOT NULL DEFAULT 'open',
- `buyer_id` INTEGER
- `created_at` INTEGER NOT NULL
- `closed_at` INTEGER

### transaction_logs
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `kind` TEXT NOT NULL
- `player_id` INTEGER
- `counterparty` INTEGER
- `data` TEXT NOT NULL
- `ts` INTEGER NOT NULL

### emoji_registry
- `key` TEXT PRIMARY KEY
- `name` TEXT NOT NULL
- `discord_id` INTEGER
- `animated` INTEGER NOT NULL DEFAULT 0
- `source` TEXT,
- `file_hash` TEXT
- `synced_at` INTEGER

### admin_audit_logs
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `admin_id` INTEGER NOT NULL
- `action` TEXT NOT NULL
- `target` TEXT
- `data` TEXT NOT NULL DEFAULT '{}'
- `ts` INTEGER NOT NULL

### event_outbox
- `event_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `event_type` TEXT NOT NULL
- `payload` TEXT NOT NULL
- `created_at` INTEGER NOT NULL
- `dispatched` INTEGER NOT NULL DEFAULT 0
- `attempts` INTEGER NOT NULL DEFAULT 0
- `last_error` TEXT

### event_handled
- `event_id` INTEGER NOT NULL
- `handler` TEXT NOT NULL
- `handled_at` INTEGER NOT NULL

## V1.1.0 — migration 002

Theo tài khoản (`user_id`/`owner_id`), không tham chiếu `players` nên còn nguyên sau luân hồi.

| Bảng | Cột |
|---|---|
| `spirits` | id, owner_id, kind, ref, name, stage, exp, personality, mood, bond, goal, goal_progress, goals_done, evolve_bonus, active, memory, last_talk_day, created_at |
| `chronicle` | id, kind, text, user_id, epoch, data, ts |
| `heaven_firsts` | kind, key, user_id, name, ts |
| `heaven_metrics` | law, value, epoch_value |
| `heaven_contrib` | user_id, epoch, points |
| `heaven_quests` | id, user_id, day_key, destiny, progress, target, status, created_at |
| `custom_realms` | id, creator_id, creator_name, name, name_norm, dao_id, direction, rule, condition, symbol, base_realm, power, status, progress, is_open, last_research, created_at, recognized_at |
| `custom_realm_practice` | user_id, realm_id, level, exp, active, last_ts |
| `doctrines` | id, name, name_norm, founder_id, founder_name, dao_id, thesis, prestige, recruiting, status, created_at |
| `doctrine_members` | user_id, doctrine_id, role, contribution, joined_at |
| `doctrine_techniques` | doctrine_id, technique_id, added_by, ts |
| `usage_limits` | user_id, key, count, ts |
| `timeline_runs` | id, user_id, timeline_id, step, state, status, ending, started_at, finished_at |
| `karma_seals` | id, user_id, kind, other_kind, other_id, weight, life_no, due, status, created_at, closed_at |
| `library_entries` | id, author_id, author_name, life_no, category, ref, title, body, status, votes, studies, created_at |
| `library_votes` | entry_id, user_id |
| `knowledge` | user_id, points, total |
