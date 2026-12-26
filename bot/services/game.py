"""Game container: khởi tạo DB, migration, registry, event bus, các service và đăng ký handler đồng bộ liên hệ thống."""
from __future__ import annotations

import logging

from ..core import events as E
from ..core.config import Config
from ..core.db import Database
from ..core.events import Event, EventBus
from ..core.migrations import run_migrations
from ..core.registry import Registry
from ..core.db import Tx
from ..emoji_manager import EmojiManager
from .audit import AuditService
from .beasts import BeastService
from .combat import CombatService
from .creation import CreationService
from .compensation import CompensationService
from .cultivation import CultivationService
from .dao import DaoService
from .doctrine import DoctrineService
from .economy import EconomyService
from .backup import BackupService
from .odds import OddsService
from .giftcode import GiftcodeService
from .heaven import HeavenService
from .inner_world import InnerWorldService
from .items import ItemService
from .karma import KarmaService
from .library import LibraryService
from .mail import MailService
from .npc import NpcService
from .player import PlayerService
from .professions import ProfessionService
from .quests import QuestService
from .realm import RealmService
from .reincarnation import ReincarnationService
from .repo import CounterRepo, CurrencyRepo, InventoryRepo, WorldStateRepo
from .rewards import RewardService
from .sect import SectService
from .spirits import SpiritService
from .stats import StatService
from .talents import TalentService
from .techniques import TechniqueService
from .timeline import TimelineService
from .welfare import WelfareService
from .world import WorldService

log = logging.getLogger("thaiso.game")


class Game:
    def __init__(self, config: Config):
        self.config = config
        self.reg = Registry(config.data_dir)
        self.db = Database(config.db_path)
        self.bus = EventBus(self.db)
        self.emoji = EmojiManager(config.assets_dir, self.reg)
        self.currency = CurrencyRepo(self.reg)
        self.inventory = InventoryRepo(self.reg)
        self.counters = CounterRepo()
        self.ws = WorldStateRepo()
        self.rewards = RewardService(self)
        self.players = PlayerService(self)
        self.stats = StatService(self)
        self.cultivation = CultivationService(self)
        self.realms = RealmService(self)
        self.daos = DaoService(self)
        self.talents = TalentService(self)
        self.inner = InnerWorldService(self)
        self.techniques = TechniqueService(self)
        self.items = ItemService(self)
        self.professions = ProfessionService(self)
        self.beasts = BeastService(self)
        self.combat = CombatService(self)
        self.world = WorldService(self)
        self.npcs = NpcService(self)
        self.sects = SectService(self)
        self.economy = EconomyService(self)
        self.quests = QuestService(self)
        self.giftcodes = GiftcodeService(self)
        self.backups = BackupService(self)
        self.odds = OddsService(self)
        self.compensation = CompensationService(self)
        self.mail = MailService(self)
        self.welfare = WelfareService(self)
        self.reincarnation = ReincarnationService(self)
        self.audit = AuditService(self)
        # V1.1.0 Vạn Vật Khai Đạo
        self.heaven = HeavenService(self)
        self.spirits = SpiritService(self)
        self.creation = CreationService(self)
        self.doctrines = DoctrineService(self)
        self.timelines = TimelineService(self)
        self.karma = KarmaService(self)
        self.library = LibraryService(self)
        self._register_handlers()

    def _register_handlers(self) -> None:
        bus = self.bus
        # Nhiệm vụ & thành tựu nghe mọi event (tự cập nhật tiến độ)
        bus.subscribe("*", "quest.progress", self.quests.on_event)
        bus.subscribe("*", "achievement.progress", self.quests.on_achievement_event)
        bus.subscribe("*", "audit.events", self.audit.on_event)
        bus.subscribe("*", "heaven.observe", self.heaven.on_event)
        bus.subscribe("*", "karma.seal", self.karma.on_event)
        bus.subscribe("*", "spirit.goal", self.spirits.on_event)
        # Đột phá: phúc lợi mốc cảnh giới (thư), mở khu vực tầng mới
        bus.subscribe(E.REALM_ADVANCED, "welfare.realm_milestone", self.welfare.on_realm_advanced)
        bus.subscribe(E.REALM_ADVANCED, "world.unlock_layer", self._on_realm_unlock)
        bus.subscribe(E.WORLD_EVENT_STARTED, "world.refresh_events", self._on_world_event)

    async def _on_realm_unlock(self, tx: Tx, ev: Event) -> None:
        p = ev.payload
        if not p.get("major"):
            return
        new = self.reg.realm(p["realm"])
        old_layer = self.reg.realm(p.get("from", p["realm"] - 1))["unlocks"]["layer"]
        if new["unlocks"]["layer"] > old_layer:
            first = next(r for r in self.reg.region_list if r["layer"] == new["unlocks"]["layer"])
            await self.world.discover(tx, p["player_id"], first["id"])
            await self.mail.send(tx, recipient=p["player_id"], title=f"Mở ra {first['layer_name']}",
                                 body=f"Cảnh giới {new['name']} đủ để đặt chân lên **{first['layer_name']}**. "
                                      f"Khu vực đầu tiên: **{first['name']}** đã được ghi vào bản đồ.")

    async def _on_world_event(self, tx: Tx, ev: Event) -> None:
        tx.after_commit.append(self.world.refresh_events)

    async def load_extra(self, ctx, q) -> dict:
        """Chỉ số cộng từ các hệ V1.1.0, nạp một lần cùng PlayerCtx để StatService dùng chung."""
        luck = await self.karma.luck(q, ctx.pid)
        realm = await self.creation.active(q, ctx.pid)
        bonus: dict[str, float] = {}
        for part in (await self.spirits.bonus(q, ctx.pid), self.creation.bonus_of(realm), await self.doctrines.bonus(q, ctx.pid),
                     {"drop_pct": luck, "npc_favor_pct": 2 * luck}, self.heaven.will()["bonus"]):
            for k, v in part.items():
                bonus[k] = bonus.get(k, 0) + v
        return {"bonus": bonus, "luck": luck, "custom_realm": realm}

    async def start(self) -> None:
        errs = self.reg.validate()
        if errs:
            raise RuntimeError("Data registry lỗi:\n" + "\n".join(errs[:20]))
        await self.db.connect()
        await self.reload_state()

    async def reload_state(self) -> None:
        """Nạp (lại) trạng thái từ database: dùng khi khởi động và sau khi khôi phục bản sao lưu."""
        await run_migrations(self.db)
        await self.quests.sync_definitions()
        await self.npcs.seed()
        await self.giftcodes.seed_from_registry()
        await self.techniques.load_custom()
        await self.world.refresh_events()
        await self.heaven.load_state()
        await self.emoji.load_cache(self.db)
        price = await self.db.fetchval("SELECT value FROM world_state WHERE key='price_index'")
        if price:
            self.economy.price_index = float(price)
        await self.bus.dispatch_pending()  # khôi phục event chưa xử lý sau restart

    async def stop(self) -> None:
        await self.bus.close()
        await self.db.close()
