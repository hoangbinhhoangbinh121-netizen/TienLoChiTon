"""Economy Service: cửa hàng NPC (giới hạn nguồn cung/ngày), chợ người chơi (ký quỹ, phí đốt), giao dịch trực tiếp,
lịch sử, điều tiết lạm phát (chỉ số giá theo lượng linh thạch lưu hành). Chỉ tài nguyên ảo trong game."""
from __future__ import annotations

import json
import secrets

from ..core import bignum
from ..core.clock import day_key, now
from ..core.errors import GameError
from .base import Service
from .repo import log_tx

MARKET_FEE_PCT = 5
TRADE_FEE_PCT = 2
MAX_LISTINGS = 10
TRADE_TTL = 300


class EconomyService(Service):
    def __init__(self, game):
        super().__init__(game)
        self.price_index = 1.0
        self.pending_trades: dict[str, dict] = {}

    async def recompute_price_index(self) -> float:
        """Điều tiết lạm phát: linh thạch bình quân/người cao → giá cửa hàng tăng (tối đa ×1.5)."""
        rows = await self.db.fetchall("SELECT amount FROM player_currencies WHERE currency='linh_thach'")
        players = max(1, len(rows))
        total = sum(bignum.to_int(r[0]) for r in rows)
        avg = total // players
        idx = 1.0 + min(0.5, max(0, avg - 200_000) / 4_000_000)
        self.price_index = round(idx, 3)
        async with self.db.tx() as tx:
            await self.game.ws.set(tx, "price_index", str(self.price_index))
        return self.price_index

    def shop_price(self, entry: dict) -> int:
        base = bignum.to_int(entry["price"])
        mult = self.price_index * self.game.world.shop_discount() if entry["currency"] == "linh_thach" else 1.0
        return max(1, int(base * mult))

    async def shop_buy(self, pid: int, item_id: str, qty: int = 1) -> str:
        entry = next((s for s in self.reg.shop if s["item"] == item_id), None)
        if not entry:
            raise GameError("Cửa hàng không bán vật phẩm này.")
        if not 1 <= qty <= 99:
            raise GameError("Số lượng 1–99.")
        async with self.db.tx() as tx:
            realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
            if realm < entry["realm_req"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(entry['realm_req'])['name']}**.")
            dk = day_key()
            bought = await tx.fetchval("SELECT qty FROM shop_purchases WHERE player_id=? AND item_id=? AND day_key=?", (pid, item_id, dk), 0)
            if bought + qty > entry["daily_limit"]:
                raise GameError(f"Giới hạn nguồn cung: còn mua được {entry['daily_limit'] - bought} hôm nay.")
            price = self.shop_price(entry) * qty
            await self.cur.add(tx, pid, entry["currency"], -price)
            await self.inv.add(tx, pid, item_id, qty, origin="cửa hàng")
            await tx.execute("INSERT INTO shop_purchases(player_id, item_id, day_key, qty) VALUES (?,?,?,?) "
                             "ON CONFLICT(player_id, item_id, day_key) DO UPDATE SET qty=qty+excluded.qty", (pid, item_id, dk, qty))
            await log_tx(tx, "shop_buy", pid, {"item": item_id, "qty": qty, "price": str(price), "currency": entry["currency"]})
            await tx.emit("SHOP_BOUGHT", {"player_id": pid, "item": item_id, "count": qty})
            await tx.emit("ITEM_ACQUIRED", {"player_id": pid, "item": item_id, "count": qty, "source": "shop"})
            return f"Mua **{self.reg.items[item_id]['name']}** ×{qty} — {bignum.fmt(price)} {self.reg.currencies[entry['currency']]['name']}"

    # ---------------------------------------------------------------- chợ
    async def list_item(self, pid: int, item_or_instance: str, qty: int, price: int, currency: str = "linh_thach") -> int:
        if currency not in ("linh_thach", "linh_tinh"):
            raise GameError("Chợ chỉ giao dịch bằng Linh Thạch hoặc Linh Tinh.")
        if price <= 0:
            raise GameError("Giá phải > 0.")
        async with self.db.tx() as tx:
            open_count = await tx.fetchval("SELECT COUNT(*) FROM market_listings WHERE seller_id=? AND status='open'", (pid,), 0)
            if open_count >= MAX_LISTINGS:
                raise GameError(f"Tối đa {MAX_LISTINGS} đơn đang bán.")
            inst = await self.inv.get_instance(tx, item_or_instance)
            if inst:
                if inst["owner_id"] != pid:
                    raise GameError("Pháp bảo không thuộc về đạo hữu.")
                it = self.reg.item(inst["item_id"])
                if not it["tradeable"]:
                    raise GameError("Vật phẩm này không thể giao dịch.")
                await self.game.items.transfer_instance(tx, inst["instance_id"], pid, None, "Ký gửi lên chợ")
                cur = await tx.execute("INSERT INTO market_listings(seller_id, item_id, instance_id, qty, price, currency, created_at) "
                                       "VALUES (?,?,?,?,?,?,?)", (pid, inst["item_id"], inst["instance_id"], 1, str(price), currency, now()))
            else:
                it = self.reg.find_item(item_or_instance)
                if not it:
                    raise GameError("Không tìm thấy vật phẩm.")
                if not it["tradeable"] or not it["stackable"]:
                    raise GameError("Vật phẩm này không thể đăng bán (pháp bảo dùng mã instance).")
                await self.inv.remove(tx, pid, it["id"], qty)
                cur = await tx.execute("INSERT INTO market_listings(seller_id, item_id, qty, price, currency, created_at) VALUES (?,?,?,?,?,?)",
                                       (pid, it["id"], qty, str(price), currency, now()))
            await log_tx(tx, "market_list", pid, {"listing": cur.lastrowid, "item": it["id"], "qty": qty, "price": str(price)})
            return cur.lastrowid

    async def listings(self, item_query: str | None = None, limit: int = 20, offset: int = 0) -> list[dict]:
        if item_query:
            it = self.reg.find_item(item_query)
            ids = [it["id"]] if it else []
            if not ids:
                return []
            rows = await self.db.fetchall("SELECT * FROM market_listings WHERE status='open' AND item_id=? ORDER BY listing_id DESC LIMIT ? OFFSET ?",
                                          (ids[0], limit, offset))
        else:
            rows = await self.db.fetchall("SELECT * FROM market_listings WHERE status='open' ORDER BY listing_id DESC LIMIT ? OFFSET ?",
                                          (limit, offset))
        return [dict(r) for r in rows]

    async def buy_listing(self, pid: int, listing_id: int) -> str:
        async with self.db.tx() as tx:
            l = await tx.fetchone("SELECT * FROM market_listings WHERE listing_id=?", (listing_id,))
            if not l or l["status"] != "open":
                raise GameError("Đơn hàng không còn mở.")
            if l["seller_id"] == pid:
                raise GameError("Không thể mua đơn của chính mình.")
            price = bignum.to_int(l["price"])
            fee = price * MARKET_FEE_PCT // 100
            await self.cur.add(tx, pid, l["currency"], -price)
            await self.cur.add(tx, l["seller_id"], l["currency"], price - fee)  # phí bị đốt → giảm lạm phát
            if l["instance_id"]:
                await tx.execute("UPDATE item_instances SET owner_id=? WHERE instance_id=?", (pid, l["instance_id"]))
            else:
                await self.inv.add(tx, pid, l["item_id"], l["qty"], origin="chợ")
            c = await tx.execute("UPDATE market_listings SET status='sold', buyer_id=?, closed_at=? WHERE listing_id=? AND status='open'",
                                 (pid, now(), listing_id))
            if c.rowcount == 0:
                raise GameError("Đơn hàng vừa được người khác mua.")
            await log_tx(tx, "market_buy", pid, {"listing": listing_id, "price": str(price), "fee": str(fee)}, l["seller_id"])
            await tx.emit("TRADE_DONE", {"player_id": pid, "kind": "market_buy", "partner": l["seller_id"]})
            await tx.emit("TRADE_DONE", {"player_id": l["seller_id"], "kind": "market_sell", "partner": pid})
            await tx.emit("ITEM_ACQUIRED", {"player_id": pid, "item": l["item_id"], "count": l["qty"], "source": "market"})
            await self.game.daos.record_action(tx, pid, "trade", 2)
            return (f"Mua **{self.reg.items[l['item_id']]['name']}** ×{l['qty']} giá {bignum.fmt(price)} "
                    f"{self.reg.currencies[l['currency']]['name']} (phí chợ {MARKET_FEE_PCT}% người bán chịu)")

    async def cancel_listing(self, pid: int, listing_id: int) -> str:
        async with self.db.tx() as tx:
            l = await tx.fetchone("SELECT * FROM market_listings WHERE listing_id=?", (listing_id,))
            if not l or l["seller_id"] != pid or l["status"] != "open":
                raise GameError("Không thể hủy đơn này.")
            c = await tx.execute("UPDATE market_listings SET status='cancelled', closed_at=? WHERE listing_id=? AND status='open'",
                                 (now(), listing_id))
            if c.rowcount == 0:
                raise GameError("Đơn đã đóng.")
            if l["instance_id"]:
                await tx.execute("UPDATE item_instances SET owner_id=? WHERE instance_id=?", (pid, l["instance_id"]))
            else:
                await self.inv.add(tx, pid, l["item_id"], l["qty"], origin="hủy đơn chợ")
            await log_tx(tx, "market_cancel", pid, {"listing": listing_id})
            return "Đã hủy đơn, vật phẩm trả về túi."

    async def history(self, pid: int, limit: int = 15) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM transaction_logs WHERE player_id=? OR counterparty=? ORDER BY id DESC LIMIT ?",
                                      (pid, pid, limit))
        return [dict(r) | {"data": json.loads(r["data"])} for r in rows]

    # ---------------------------------------------------------------- giao dịch trực tiếp (2 bên xác nhận)
    async def propose_trade(self, a: int, b: int, item_or_instance: str, qty: int, price: int, currency: str = "linh_thach") -> dict:
        if a == b:
            raise GameError("Không thể giao dịch với chính mình.")
        if currency not in ("linh_thach", "linh_tinh") or price < 0 or qty <= 0:
            raise GameError("Thông số giao dịch không hợp lệ.")
        await self.game.players.require(b)
        inst = await self.inv.get_instance(self.db, item_or_instance)
        if inst:
            if inst["owner_id"] != a:
                raise GameError("Pháp bảo không thuộc về đạo hữu.")
            item_id, qty = inst["item_id"], 1
        else:
            it = self.reg.find_item(item_or_instance)
            if not it:
                raise GameError("Không tìm thấy vật phẩm.")
            item_id = it["id"]
            if await self.inv.count(self.db, a, item_id) < qty:
                raise GameError("Không đủ vật phẩm.")
        if not self.reg.items[item_id]["tradeable"]:
            raise GameError("Vật phẩm này không thể giao dịch.")
        tid = secrets.token_hex(6)
        offer = {"id": tid, "from": a, "to": b, "item": item_id, "instance": inst["instance_id"] if inst else None,
                 "qty": qty, "price": price, "currency": currency, "expires": now() + TRADE_TTL}
        self.pending_trades[tid] = offer
        return offer

    async def accept_trade(self, tid: str, accepter: int) -> str:
        offer = self.pending_trades.pop(tid, None)
        if not offer or offer["expires"] < now():
            raise GameError("Lời mời giao dịch đã hết hạn.")
        if offer["to"] != accepter:
            self.pending_trades[tid] = offer
            raise GameError("Đây không phải giao dịch dành cho đạo hữu.")
        a, b = offer["from"], offer["to"]
        async with self.db.tx() as tx:
            if offer["instance"]:
                await self.game.items.transfer_instance(tx, offer["instance"], a, b, f"Giao dịch trực tiếp cho {b}")
            else:
                await self.inv.remove(tx, a, offer["item"], offer["qty"])
                await self.inv.add(tx, b, offer["item"], offer["qty"], origin="giao dịch trực tiếp")
            if offer["price"]:
                fee = offer["price"] * TRADE_FEE_PCT // 100
                await self.cur.add(tx, b, offer["currency"], -offer["price"])
                await self.cur.add(tx, a, offer["currency"], offer["price"] - fee)
            await log_tx(tx, "direct_trade", a, {k: v for k, v in offer.items() if k != "expires"}, b)
            await tx.emit("TRADE_DONE", {"player_id": a, "kind": "direct", "partner": b})
            await tx.emit("TRADE_DONE", {"player_id": b, "kind": "direct", "partner": a})
            await self.game.daos.record_action(tx, a, "trade", 2)
            await self.game.daos.record_action(tx, b, "trade", 2)
        return (f"Giao dịch hoàn tất: **{self.reg.items[offer['item']]['name']}** ×{offer['qty']} ↔ "
                f"{bignum.fmt(offer['price'])} {self.reg.currencies[offer['currency']]['name']}")

    def decline_trade(self, tid: str, user: int) -> None:
        offer = self.pending_trades.get(tid)
        if offer and user in (offer["from"], offer["to"]):
            self.pending_trades.pop(tid, None)
