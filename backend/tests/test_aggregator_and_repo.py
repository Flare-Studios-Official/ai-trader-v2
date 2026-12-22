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


def test_minute_aggregator_late_tick_and_fresh_ltp_map():
    agg = MinuteCandleAggregator()
    base = datetime(2026, 12, 21, 3, 45, 0, tzinfo=timezone.utc)

    t1 = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int(base.timestamp() * 1000), 2550000))
    t_next = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 65) * 1000), 2552000))
    t_late = parse_angel_ws_binary_tick(_build_ws_ltp_frame(1, "99926000", int((base.timestamp() + 30) * 1000), 2540000))

    assert agg.ingest_tick(t1) is None
    confirmed = agg.ingest_tick(t_next)
    assert confirmed is not None
    # Late tick belonging to an already-confirmed minute must be dropped
    assert agg.ingest_tick(t_late) is None
    assert agg.late_ticks_dropped == 1
    assert agg.last_ltp_by_key[("NSE", "99926000")] == Decimal("25520.00")

    now_fresh = datetime.fromtimestamp(base.timestamp() + 75, tz=timezone.utc)
    now_stale = datetime.fromtimestamp(base.timestamp() + 130, tz=timezone.utc)
    assert agg.fresh_ltp_map(now_fresh, max_age_seconds=30) == {("NSE", "99926000"): Decimal("25520.00")}
    assert agg.fresh_ltp_map(now_stale, max_age_seconds=30) == {}


class _FakeDb:
    def __init__(self) -> None:
        self.enabled = True
        self.tables: Dict[str, List[Dict[str, Any]]] = {
            "paper_accounts": [],
            "positions": [],
            "transactions": [],
            "account_settings": [],
            "strategy_signals": [],
            "audit_log": [],
            "system_kv": [],
            "engine_heartbeats": [],
        }

    async def select(self, table: str, params: Dict[str, str] | None = None) -> List[Dict[str, Any]]:
        rows = list(self.tables.get(table, []))
        if params:
            for k, v in params.items():
                if isinstance(v, str) and v.startswith("eq."):
                    target = v[3:]
                    rows = [r for r in rows if str(r.get(k)) == target]
            if "limit" in params and "offset" in params:
                off = int(params["offset"])
                lim = int(params["limit"])
                rows = rows[off : off + lim]
        return rows

    async def upsert(self, table: str, payload: Any, on_conflict: str | None = None) -> List[Dict[str, Any]]:
        items = payload if isinstance(payload, list) else [payload]
        tbl = self.tables.setdefault(table, [])
        for it in items:
            if on_conflict:
                tbl[:] = [r for r in tbl if str(r.get(on_conflict)) != str(it.get(on_conflict))]
            tbl.append(it)
        return items


def test_supabase_repository_fail_closed_unhydrated_persist():
    async def _run() -> None:
        db = _FakeDb()
        repo = SupabaseRepository(db)  # type: ignore[arg-type]
        broker = PaperBroker()
        try:
            await repo.persist_account(broker, "LIVE_PAPER")
            raise AssertionError("Expected RuntimeError when persisting un-hydrated broker")
        except RuntimeError as exc:
            assert "un-hydrated" in str(exc)

    asyncio.run(_run())


def test_supabase_repository_restart_hydration_roundtrip():
    async def _run() -> None:
        from app.calendar.exchange_calendar import ExchangeCalendar
        from app.market_data.models import OptionContract

        db = _FakeDb()
        repo = SupabaseRepository(db)  # type: ignore[arg-type]

        broker = PaperBroker()
        # Hydrate empty DB first so P0-4 safety guard allows writes
        await repo.hydrate_broker(broker)
        assert repo.is_hydrated is True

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
        await repo.persist_transactions(broker.get_account("LIVE_PAPER").transactions)
        await repo.persist_adapter_state("NIFTY", "c3RhdGU=")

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
        restarted_repo = SupabaseRepository(db)  # type: ignore[arg-type]
        await restarted_repo.hydrate_broker(restarted_broker)
        await restarted_repo.hydrate_auto_trade_state(restarted_mgr)

        restored_acct = restarted_broker.get_account("LIVE_PAPER")
        assert restored_acct.open_position is not None
        assert restored_acct.open_position.option_symbol == "NIFTY22DEC2625600CE"
        assert "restart-key-1" in restored_acct.processed_keys
        assert restored_acct.current_balance == broker.get_account("LIVE_PAPER").current_balance
        assert restarted_mgr.state.enabled is True
        assert restarted_mgr.state.policy == "AUTO_SELECT_ON_OPEN"
        assert restarted_mgr.state.configured_markets == ["NIFTY", "SENSEX"]
        assert await restarted_repo.hydrate_adapter_state("NIFTY") == "c3RhdGU="

        # Close the trade using original position_id and verify no stale OPEN row remains (P0-3)
        trade, _ = restarted_broker.close_position("LIVE_PAPER", Decimal("95.00"), "OPPOSITE_SIGNAL")
        assert trade is not None
        await restarted_repo.persist_closed_trade(
            trade,
            exchange="NFO",
            token="58598",
            idempotency_key="restart-key-1",
            position_id=pos.id,
        )
        open_rows = [r for r in db.tables["positions"] if r["status"] == "OPEN"]
        closed_rows = [r for r in db.tables["positions"] if r["status"] == "CLOSED"]
        assert len(open_rows) == 0
        assert len(closed_rows) == 1
        assert closed_rows[0]["id"] == pos.id

    asyncio.run(_run())


def test_supabase_repository_sanitizes_nan_in_signal_and_decision():
    async def _run() -> None:
        from app.strategy.adapter import StrategySignal

        db = _FakeDb()
        repo = SupabaseRepository(db)  # type: ignore[arg-type]
        sig = StrategySignal(
            idempotency_key="sig-nan-1",
            market="NIFTY",
            strategy_version="apexpulse-v13.1m",
            strategy_sha256="abc",
            action="BUY",
            option_type="CE",
            confirmed=True,
            signal_status="CONFIRMED",
            candle_time_utc="2026-12-21T03:45:00+00:00",
            candle_epoch=1766288700,
            close_price=Decimal("25600.00"),
            trend_dir=1,
            st_baseline=25580.0,
            quality_score=43,
            quality_tier="STANDARD",
            fuel_state="NORMAL",
            alert_message=None,
            tooltip=None,
            bar_index=10,
            raw_values={"atr": float("nan"), "slope": float("inf"), "ok": 1.5},
        )
        await repo.persist_signal(sig)
        meta = db.tables["strategy_signals"][0]["metadata"]
        assert meta["atr"] is None
        assert meta["slope"] is None
        assert meta["ok"] == 1.5

        await repo.persist_decision({"event": "SKIP", "market": "NIFTY", "x": float("-inf")})
        payload = db.tables["audit_log"][0]["payload"]
        assert payload["x"] is None

    asyncio.run(_run())


def test_persist_replay_session_matches_supabase_schema():
    async def _run() -> None:
        from app.replay.engine import ReplayDataQuality, ReplaySessionRecord

        db = _FakeDb()
        repo = SupabaseRepository(db)  # type: ignore[arg-type]
        session = ReplaySessionRecord(
            id="rpl-20261222-test",
            trading_date="2026-12-22",
            state="INCOMPLETE",
            progress_percent=100,
            started_at="2026-12-22T10:00:00+00:00",
            completed_at="2026-12-22T10:01:00+00:00",
            scheduled_for_ist="18:00",
            overall_data_quality=ReplayDataQuality(
                status="MISSING_OPTION_DATA",
                underlying_data_verified=True,
                option_data_verified=False,
                coverage_percent=Decimal("100.00"),
                missing_contracts=["BANKEX"],
                warnings=[],
                provider_errors=[],
            ),
            markets=[],
            total_trades=0,
            net_pnl=Decimal("0.00"),
            errors=[],
            warnings=[],
            session_key="REPLAY:2026-12-22:apexpulse-v13.1m",
            checkpoints={"NIFTY": "COMPLETED"},
        )
        await repo.persist_replay_session(session)
        row = db.tables["replay_sessions"][0]
        assert "overall_data_quality" not in row
        assert "checkpoints" not in row
        assert row["strategy_version"] == "apexpulse-v13.1m"
        assert row["data_quality_status"] == "MISSING_OPTION_DATA"
        assert row["underlying_verified"] is True
        assert row["option_verified"] is False
        assert row["session_key"] == "REPLAY:2026-12-22:apexpulse-v13.1m"

    asyncio.run(_run())
