"""Repository: truy cập dữ liệu sở hữu chung (tiền tệ, túi đồ, instance, bộ đếm).

Chỉ các service sở hữu dữ liệu gọi các hàm này bên trong một Tx.
"""
from __future__ import annotations

import json
import uuid

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, InsufficientResources


class CurrencyRepo:
    def __init__(self, registry):
        self.reg = registry

    async def get(self, q, pid: int, cur: str) -> int:
        v = await q.fetchval("SELECT amount FROM player_currencies WHERE player_id=? AND currency=?", (pid, cur))
        return bignum.to_int(v or "0")

    async def all(self, q, pid: int) -> dict[str, int]:
        rows = await q.fetchall("SELECT currency, amount FROM player_currencies WHERE player_id=?", (pid,))
        out = {c: 0 for c in self.reg.currencies}
        for r in rows:
            out[r[0]] = bignum.to_int(r[1])
        return out

    async def add(self, tx: Tx, pid: int, cur: str, delta: int) -> int:
        if cur not in self.reg.currencies:
            raise GameError(f"Tiền tệ `{cur}` không tồn tại.")
        delta = bignum.to_int(delta)
        cur_v = await self.get(tx, pid, cur)
        new = cur_v + delta
        if new < 0:
            name = self.reg.currencies[cur]["name"]
            raise InsufficientResources(f"Không đủ {name}: cần {bignum.fmt(-delta)}, hiện có {bignum.fmt(cur_v)}.")
        await tx.execute(
            "INSERT INTO player_currencies(player_id, currency, amount) VALUES (?,?,?) "
            "ON CONFLICT(player_id, currency) DO UPDATE SET amount=excluded.amount",
            (pid, cur, bignum.to_str(new)))
        return new

    async def spend_many(self, tx: Tx, pid: int, costs: dict[str, int]) -> None:
        for cur, amt in costs.items():
            amt = bignum.to_int(amt)
            if amt > 0:
                await self.add(tx, pid, cur, -amt)


class InventoryRepo:
    def __init__(self, registry):
        self.reg = registry

    async def count(self, q, pid: int, item_id: str) -> int:
        it = self.reg.items.get(item_id)
        if it and not it["stackable"]:
            return await q.fetchval(
                "SELECT COUNT(*) FROM item_instances WHERE owner_id=? AND item_id=? AND destroyed=0", (pid, item_id), 0)
        return await q.fetchval("SELECT qty FROM player_inventory WHERE player_id=? AND item_id=?", (pid, item_id), 0)

    async def add(self, tx: Tx, pid: int, item_id: str, qty: int, origin: str = "unknown") -> list[str]:
        """Thêm vật phẩm. Vật phẩm độc nhất (không stack) sinh instance ID. Trả về danh sách instance."""
        it = self.reg.item(item_id)
        if qty <= 0:
            raise GameError("Số lượng không hợp lệ.")
        if not it["stackable"]:
            if qty > 100:
                raise GameError("Quá nhiều vật phẩm độc nhất trong một lần.")
            return [await self.create_instance(tx, pid, item_id, origin) for _ in range(qty)]
        await tx.execute(
            "INSERT INTO player_inventory(player_id, item_id, qty) VALUES (?,?,?) "
            "ON CONFLICT(player_id, item_id) DO UPDATE SET qty = qty + excluded.qty", (pid, item_id, qty))
        return []

    async def remove(self, tx: Tx, pid: int, item_id: str, qty: int, *, allow_locked: bool = False) -> None:
        it = self.reg.item(item_id)
        if qty <= 0:
            raise GameError("Số lượng không hợp lệ.")
        if not it["stackable"]:
            raise GameError("Vật phẩm độc nhất phải thao tác theo instance.")
        row = await tx.fetchone("SELECT qty, locked FROM player_inventory WHERE player_id=? AND item_id=?", (pid, item_id))
        have = row["qty"] if row else 0
        if have < qty:
            raise InsufficientResources(f"Không đủ {it['name']}: cần {qty}, có {have}.")
        if row["locked"] and not allow_locked:
            raise GameError(f"{it['name']} đang bị khóa. Mở khóa bằng `?khoa {item_id}`.")
        await tx.execute("UPDATE player_inventory SET qty = qty - ? WHERE player_id=? AND item_id=?", (qty, pid, item_id))
        await tx.execute("DELETE FROM player_inventory WHERE player_id=? AND item_id=? AND qty=0", (pid, item_id))

    async def list(self, q, pid: int) -> list[dict]:
        rows = await q.fetchall("SELECT item_id, qty, locked FROM player_inventory WHERE player_id=? AND qty>0", (pid,))
        return [dict(r) for r in rows]

    async def create_instance(self, tx: Tx, pid: int | None, item_id: str, origin: str) -> str:
        iid = uuid.uuid4().hex[:16]
        await tx.execute(
            "INSERT INTO item_instances(instance_id, item_id, owner_id, origin, created_at, memory) VALUES (?,?,?,?,?,?)",
            (iid, item_id, pid, origin, now(), json.dumps([{"ts": now(), "event": f"Hình thành ({origin})"}], ensure_ascii=False)))
        return iid

    async def instances(self, q, pid: int, item_id: str | None = None) -> list[dict]:
        if item_id:
            rows = await q.fetchall("SELECT * FROM item_instances WHERE owner_id=? AND item_id=? AND destroyed=0", (pid, item_id))
        else:
            rows = await q.fetchall("SELECT * FROM item_instances WHERE owner_id=? AND destroyed=0 ORDER BY created_at", (pid,))
        return [dict(r) for r in rows]

    async def get_instance(self, q, instance_id: str) -> dict | None:
        r = await q.fetchone("SELECT * FROM item_instances WHERE instance_id=? AND destroyed=0", (instance_id,))
        return dict(r) if r else None


class CounterRepo:
    async def incr(self, tx: Tx, pid: int, key: str, by: int = 1) -> int:
        await tx.execute(
            "INSERT INTO player_counters(player_id, counter, value) VALUES (?,?,?) "
            "ON CONFLICT(player_id, counter) DO UPDATE SET value = value + excluded.value", (pid, key, by))
        return await tx.fetchval("SELECT value FROM player_counters WHERE player_id=? AND counter=?", (pid, key), 0)

    async def get(self, q, pid: int, key: str) -> int:
        return await q.fetchval("SELECT value FROM player_counters WHERE player_id=? AND counter=?", (pid, key), 0)


class WorldStateRepo:
    async def get(self, q, key: str, default: str | None = None) -> str | None:
        return await q.fetchval("SELECT value FROM world_state WHERE key=?", (key,), default)

    async def set(self, tx: Tx, key: str, value: str) -> None:
        await tx.execute("INSERT INTO world_state(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (key, value))


async def log_tx(tx: Tx, kind: str, pid: int | None, data: dict, counterparty: int | None = None) -> None:
    await tx.execute("INSERT INTO transaction_logs(kind, player_id, counterparty, data, ts) VALUES (?,?,?,?,?)",
                     (kind, pid, counterparty, json.dumps(data, ensure_ascii=False), now()))
