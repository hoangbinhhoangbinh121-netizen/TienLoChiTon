"""Migration runner: áp dụng migrations/NNN_*.sql theo thứ tự, ghi vào schema_migrations.

Không bao giờ xóa dữ liệu người chơi; mỗi migration chạy trong một giao dịch.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from .config import ROOT
from .db import Database, now

log = logging.getLogger("thaiso.migrations")
MIGRATIONS_DIR = ROOT / "migrations"


def _split_sql(script: str) -> list[str]:
    stmts, buf = [], []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or not stripped:
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmts.append("\n".join(buf))
            buf = []
    if buf:
        stmts.append("\n".join(buf))
    return stmts


async def run_migrations(db: Database, directory: Path | None = None) -> list[str]:
    directory = directory or MIGRATIONS_DIR
    await db.writer.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at INTEGER NOT NULL)"
    )
    applied = {r[0] for r in await db.fetchall("SELECT version FROM schema_migrations")}
    done = []
    files = sorted(p for p in directory.glob("*.sql") if re.match(r"^\d{3}_", p.name))
    for f in files:
        version = f.stem
        if version in applied:
            continue
        async with db.tx() as tx:
            for stmt in _split_sql(f.read_text(encoding="utf-8")):
                await tx.execute(stmt)
            await tx.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?,?)", (version, now()))
        log.info("applied migration %s", version)
        done.append(version)
    return done
