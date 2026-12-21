from __future__ import annotations

import asyncio
import struct
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List

from app.database.repository import SupabaseRepository
from app.market_data.aggregator import MinuteCandleAggregator, parse_angel_ws_binary_tick
from app.paper_broker.broker import PaperBroker
from app.trading.auto_trade import AutoTradeManager, AutoTradeState


def _build_ws_ltp_frame(exch_type: int, token: str, ts_ms: int, ltp_paise: int) -> bytes:
    buf = bytearray(51)
    buf[0] = 1  # LTP mode
    buf[1] = exch_type
    tok_bytes = token.encode("ascii")[:25]
    buf[2 : 2 + len(tok_bytes)] = tok_bytes
    struct.pack_into("<q", buf, 35, ts_ms)
    struct.pack_into("<q", buf, 43, ltp_paise)
    return bytes(buf)


def test_parse_angel_ws_binary_tick_and_ignore_heartbeat():
    ts = datetime(2026, 12, 21, 3, 45, 10, tzinfo=timezone.utc)
    frame = _build_ws_ltp_frame(1, "99926000", int(ts.timestamp() * 1000), 2556255)
    tick = parse_angel_ws_binary_tick(frame)
    assert tick is not None
    assert tick.exchange == "NSE"
    assert tick.token == "99926000"
    assert tick.ltp == Decimal("25562.55")
    assert parse_angel_ws_binary_tick("pong") is None
    assert parse_angel_ws_binary_tick(b"short") is None


def test_minute_aggregator_dedup_out_of_order_rollover_and_gap():
    agg = MinuteCandleAggregator()
    base = datetime(2026, 12, 21, 3, 45, 0, tzinfo=timezone.utc)

    t1 = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int(base.timestamp() * 1000), 2550000))
    t2 = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 10) * 1000), 2551000))
    t_dup = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 10) * 1000), 2551000))
    t_ooo = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 5) * 1000), 2549000))
    # Jump 2 minutes ahead to verify both bar confirmation AND gap detection
    t_next = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 125) * 1000), 2552000))

    assert agg.ingest_tick(t1) is None
    assert agg.ingest_tick(t2) is None
    assert agg.ingest_tick(t_dup) is None
    assert agg.ingest_tick(t_ooo) is None
    assert agg.duplicates_dropped == 1
    assert agg.out_of_order_dropped == 1

    confirmed = agg.ingest_tick(t_next)
    assert confirmed is not None
    assert confirmed.open == Decimal("25500.00")
    assert confirmed.high == Decimal("25510.00")
    assert confirmed.low == Decimal("25500.00")
    assert confirmed.close == Decimal("25510.00")

    gaps = agg.pop_gaps()
    assert len(gaps) == 1
    assert gaps[0][0] == "NSE" and gaps[0][1] == "99926000"


class _FakeDb:
    def __init__(self) -> None:
        self.enabled = True
        self.tables: Dict[str, List[Dict[str, Any]]] = {
            "paper_accounts": [],
            "positions": [],
            "transactions": [],
            "system_kv": [],
            "engine_heartbeats": [],
        }

    async def select(self, table: str, params: Dict[str, str] | None = None) -> List[Dict[str, Any]]:
        rows = list(self.tables.get(table, []))
        if table == "system_kv" and params and params.get("key") == "eq.auto_trade_state":
            return [r for r in rows if r.get("key") == "auto_trade_state"]
        return rows

    async def upsert(self, table: str, payload: Any, on_conflict: str | None = None) -> List[Dict[str, Any]]:
        items = payload if isinstance(payload, list) else [payload]
        tbl = self.tables.setdefault(table, [])
        for it in items:
            if on_conflict:
                tbl[:] = [r for r in tbl if r.get(on_conflict) != it.get(on_conflict)]
            tbl.append(it)
        return items


def test_supabase_repository_restart_hydration_roundtrip():
    async def _run() -> None:
        from app.calendar.exchange_calendar import ExchangeCalendar
        from app.market_data.models import OptionContract

        db = _FakeDb()
        repo = SupabaseRepository(db)  # type: ignore[arg-type]

        broker = PaperBroker()
        c = OptionContract(
            underlying="NIFTY",
            symbol="NIFTY22DEC2625600CE",
            token="58598",
            exchange="NFO",
            expiry_raw="22DEC2026",
            expiry_date="2026-12-22",
            strike=Decimal("25600"),
            option_type="CE",
            lot_size=65,
        )
        pos, _ = broker.open_position("LIVE_PAPER", c, Decimal("80.00"), "restart-key-1")
        assert pos is not None
        await repo.persist_account(broker, "LIVE_PAPER")
        await repo.persist_position(pos)
        await repo.persist_transaction(broker.get_account("LIVE_PAPER").transactions[-1])

        mgr = AutoTradeManager(ExchangeCalendar())
        mgr.state = AutoTradeState(
            enabled=True,
            state="ARMED_WAITING_OPEN",
            policy="AUTO_SELECT_ON_OPEN",
            configured_markets=["NIFTY", "SENSEX"],
            status_message="Armed test",
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        await repo.persist_auto_trade_state(mgr.state)

        # Simulate brand-new worker restart with empty memory
        restarted_broker = PaperBroker()
        restarted_mgr = AutoTradeManager(ExchangeCalendar())
        await repo.hydrate_broker(restarted_broker)
        await repo.hydrate_auto_trade_state(restarted_mgr)

        restored_acct = restarted_broker.get_account("LIVE_PAPER")
        assert restored_acct.open_position is not None
        assert restored_acct.open_position.option_symbol == "NIFTY22DEC2625600CE"
        assert "restart-key-1" in restored_acct.processed_keys
        assert restored_acct.current_balance == broker.get_account("LIVE_PAPER").current_balance
        assert restarted_mgr.state.enabled is True
        assert restarted_mgr.state.policy == "AUTO_SELECT_ON_OPEN"
        assert restarted_mgr.state.configured_markets == ["NIFTY", "SENSEX"]

    asyncio.run(_run())
