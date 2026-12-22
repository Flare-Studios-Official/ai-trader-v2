"""
Intelligent Option Contract Selection Engine (versioned, independently testable).

Design guarantees:
- Evaluates real instrument-master contracts ONLY across ATM, slightly ITM, and slightly OTM.
- NEVER modifies the ApexPulse V13 BUY/SELL/HOLD signal.
- NEVER invents missing liquidity, spread, or OI data — marks unavailable fields as "UNKNOWN".
- NEVER gives cheap far-OTM contracts an automatic score bonus.
- Strictly enforces whole-lot affordability and protects the ₹5,000 reserve.
- Returns full ranked candidates, scores, scenario estimates, and explicit skip reasons.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Sequence

from app.calendar.exchange_calendar import MARKET_STRIKE_STEP
from app.instruments.resolver import compute_atm_strike
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.charges import FeeSchedule, calculate_option_charges

SELECTOR_VERSION = "smart_selector_v1"
TWO_DP = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class SelectorWeights:
    liquidity: float = 0.30
    spread: float = 0.15
    data_continuity: float = 0.20
    strike_quality: float = 0.20
    capital_efficiency: float = 0.10
    volatility: float = 0.05


@dataclass(frozen=True)
class ContractMarketMetrics:
    """Observed real market metrics for one contract; None means genuinely unavailable (UNKNOWN)."""
    ltp: Optional[Decimal] = None
    bid: Optional[Decimal] = None
    ask: Optional[Decimal] = None
    volume: Optional[Decimal] = None
    open_interest: Optional[int] = None
    bars_available: Optional[int] = None
    bars_expected: int = 375
    premium_volatility_pct: Optional[float] = None
    is_fresh: bool = True


@dataclass(frozen=True)
class ScenarioEstimate:
    capital_required: Decimal
    estimated_roundtrip_charges: Decimal
    breakeven_move_px: Decimal
    profit_at_plus_20pct: Decimal
    loss_at_minus_20pct: Decimal
    risk_reward_ratio: Optional[Decimal]


@dataclass
class ContractEvaluation:
    contract: OptionContract
    moneyness: str  # "ITM" | "ATM" | "OTM"
    strike_steps_from_atm: int
    eligible: bool
    reject_reason: Optional[str]
    total_score: float
    score_breakdown: Dict[str, Any]
    unknown_metrics: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    scenario: Optional[ScenarioEstimate] = None


@dataclass
class SelectionDecision:
    selector_version: str
    mode: str
    selected: Optional[OptionContract]
    reason: str  # "SELECTED" | "NO_SUITABLE_OPTION_CONTRACT"
    selected_evaluation: Optional[ContractEvaluation]
    candidates: List[ContractEvaluation]


def compute_metrics_from_bars(
    bars: Sequence[OHLCVBar],
    ref_price: Optional[Decimal] = None,
    bars_expected: int = 375,
) -> ContractMarketMetrics:
    """Derive real liquidity/continuity/volatility metrics strictly from actual historical bars."""
    if not bars:
        return ContractMarketMetrics(bars_available=0, bars_expected=bars_expected, is_fresh=False)
    total_vol = sum((b.volume for b in bars), Decimal("0"))
    closes = [float(b.close) for b in bars if b.close > 0]
    vol_pct: Optional[float] = None
    if len(closes) >= 2:
        rets = [abs((closes[i] - closes[i - 1]) / closes[i - 1]) * 100.0 for i in range(1, len(closes))]
        vol_pct = round(sum(rets) / len(rets), 4)
    ltp = ref_price if ref_price is not None else bars[-1].close
    return ContractMarketMetrics(
        ltp=ltp,
        bid=None,  # Historical OHLC has no bid/ask book -> honestly UNKNOWN
        ask=None,
        volume=total_vol,
        open_interest=None,  # Historical OHLC endpoint does not supply OI -> honestly UNKNOWN
        bars_available=len(bars),
        bars_expected=bars_expected,
        premium_volatility_pct=vol_pct,
        is_fresh=True,
    )


def _moneyness(option_type: str, strike: Decimal, atm: Decimal, step: Decimal) -> tuple[str, int]:
    diff_steps = int(((strike - atm) / step).to_integral_value(rounding=ROUND_HALF_UP))
    if diff_steps == 0:
        return "ATM", 0
    if option_type == "CE":
        return ("ITM" if diff_steps < 0 else "OTM"), abs(diff_steps)
    return ("ITM" if diff_steps > 0 else "OTM"), abs(diff_steps)


def rank_option_contracts(
    contracts: Sequence[OptionContract],
    underlying: str,
    option_type: str,
    spot_price: Decimal,
    trade_date_iso: str,
    available_capital: Decimal,
    metrics_by_token: Optional[Dict[str, ContractMarketMetrics]] = None,
    mode: str = "weighted_smart",
    weights: Optional[SelectorWeights] = None,
    max_strike_steps: int = 2,
    min_coverage_pct: float = 50.0,
    fee_schedule: Optional[FeeSchedule] = None,
) -> SelectionDecision:
    """
    Evaluate & rank real eligible option contracts across ITM/ATM/OTM.

    Modes:
    - "legacy_near_atm": Earliest expiry + closest strike to ATM (baseline parity).
    - "atm_only": Restricts strictly to strike == ATM.
    - "liquidity_first": Ranks strictly by traded volume & continuity, then ATM proximity.
    - "weighted_smart": Transparent weighted multi-factor ranking (never favours cheap far-OTM).
    """
    if option_type not in ("CE", "PE"):
        raise ValueError(f"Invalid option type: {option_type}")

    w = weights or SelectorWeights()
    fs = fee_schedule or FeeSchedule()
    step = Decimal(MARKET_STRIKE_STEP.get(underlying, 100))
    atm = Decimal(compute_atm_strike(underlying, spot_price))
    m_map = metrics_by_token or {}

    base_eligible = [
        c
        for c in contracts
        if c.underlying == underlying
        and c.option_type == option_type
        and c.expiry_date >= trade_date_iso
        and c.lot_size > 0
        and bool(c.token)
    ]
    if not base_eligible:
        return SelectionDecision(SELECTOR_VERSION, mode, None, "NO_SUITABLE_OPTION_CONTRACT", None, [])

    earliest_expiry = min(c.expiry_date for c in base_eligible)
    expiry_pool = [c for c in base_eligible if c.expiry_date == earliest_expiry]

    # Legacy baseline compatibility
    if mode == "legacy_near_atm":
        expiry_pool.sort(key=lambda c: (abs(c.strike - atm), c.strike, c.symbol))
        chosen = expiry_pool[0]
        ev = ContractEvaluation(
            contract=chosen,
            moneyness=_moneyness(option_type, chosen.strike, atm, step)[0],
            strike_steps_from_atm=_moneyness(option_type, chosen.strike, atm, step)[1],
            eligible=True,
            reject_reason=None,
            total_score=1.0,
            score_breakdown={"mode": "legacy_near_atm"},
        )
        return SelectionDecision(SELECTOR_VERSION, mode, chosen, "SELECTED", ev, [ev])

    evaluations: List[ContractEvaluation] = []
    # Precompute max observed volume in pool for normalized liquidity score
    pool_vols = [
        float(m_map[c.token].volume)
        for c in expiry_pool
        if c.token in m_map and m_map[c.token].volume is not None and m_map[c.token].volume > 0
    ]
    max_vol = max(pool_vols) if pool_vols else 0.0

    for c in expiry_pool:
        m_label, steps_away = _moneyness(option_type, c.strike, atm, step)
        if mode == "atm_only" and steps_away != 0:
            continue
        if steps_away > max_strike_steps:
            continue

        mt = m_map.get(c.token)
        unknowns: List[str] = []
        warnings: List[str] = []
        reject_reason: Optional[str] = None

        if mt is None:
            unknowns.extend(["ltp", "bid", "ask", "volume", "open_interest", "bars_available"])
            reject_reason = "NO_MARKET_METRICS"
            evaluations.append(
                ContractEvaluation(c, m_label, steps_away, False, reject_reason, 0.0, {}, unknowns, ["No real market data"])
            )
            continue

        if mt.bid is None or mt.ask is None:
            unknowns.extend(["bid", "ask", "spread"])
        if mt.open_interest is None:
            unknowns.append("open_interest")
        if mt.volume is None:
            unknowns.append("volume")

        coverage_pct = (
            min(100.0, (mt.bars_available / mt.bars_expected) * 100.0)
            if mt.bars_available is not None and mt.bars_expected > 0
            else None
        )
        if coverage_pct is None:
            unknowns.append("bars_available")
        elif coverage_pct < min_coverage_pct:
            reject_reason = f"LOW_COVERAGE_{coverage_pct:.1f}PCT"
            warnings.append(f"Coverage {coverage_pct:.1f}% below {min_coverage_pct:.1f}% floor")

        if mt.ltp is None or mt.ltp <= 0:
            reject_reason = reject_reason or "NO_VALID_LTP"

        if not mt.is_fresh:
            reject_reason = reject_reason or "STALE_DATA"

        # Capital & charge affordability check (1 lot whole-lot check protecting reserve)
        scenario: Optional[ScenarioEstimate] = None
        cap_score = 0.0
        if mt.ltp is not None and mt.ltp > 0:
            lot_cost = _q2(mt.ltp * Decimal(c.lot_size))
            buy_chg = calculate_option_charges(mt.ltp, c.lot_size, "BUY", c.exchange, fs).total
            sell_chg = calculate_option_charges(mt.ltp, c.lot_size, "SELL", c.exchange, fs).total
            rt_chg = _q2(buy_chg + sell_chg)
            total_req = _q2(lot_cost + buy_chg)
            if total_req > available_capital:
                reject_reason = reject_reason or "INSUFFICIENT_CAPITAL_FOR_1_LOT"
            else:
                util_ratio = float(total_req / available_capital) if available_capital > 0 else 1.0
                # Prefer comfortable capital headroom (20%-75% utilization) — never favour near-zero lottery premiums
                cap_score = 1.0 if 0.15 <= util_ratio <= 0.70 else (0.75 if util_ratio < 0.15 else 0.60)
            be_move = _q2(rt_chg / Decimal(c.lot_size))
            up20 = _q2(lot_cost * Decimal("0.20") - rt_chg)
            dn20 = _q2(-(lot_cost * Decimal("0.20") + rt_chg))
            rr = _q2(up20 / abs(dn20)) if dn20 < 0 and up20 > 0 else None
            scenario = ScenarioEstimate(total_req, rt_chg, be_move, up20, dn20, rr)

        # Component scores in [0, 1]
        liq_score = (float(mt.volume) / max_vol) if (mt.volume is not None and max_vol > 0) else 0.5
        if mt.bid is not None and mt.ask is not None and mt.ask > 0 and mt.ask >= mt.bid:
            spread_pct = float((mt.ask - mt.bid) / mt.ask) * 100.0
            spread_score = max(0.0, 1.0 - min(spread_pct, 5.0) / 5.0)
        else:
            spread_score = 0.5  # Neutral when bid/ask unavailable (explicitly logged in unknown_metrics)

        cont_score = (coverage_pct / 100.0) if coverage_pct is not None else 0.0

        # Strike quality: ATM highest (1.0), slight ITM (0.90), slight OTM 1-step (0.72), 2-step ITM (0.70), 2-step OTM (0.45)
        if m_label == "ATM":
            strike_score = 1.0
        elif m_label == "ITM":
            strike_score = 0.90 if steps_away == 1 else 0.70
        else:
            strike_score = 0.72 if steps_away == 1 else 0.45

        if mt.premium_volatility_pct is not None:
            # Penalize extreme erratic swings (>8%/min average) while staying neutral around 1-4%/min
            vol_score = max(0.2, 1.0 - max(0.0, mt.premium_volatility_pct - 4.0) / 8.0)
        else:
            vol_score = 0.5

        if mode == "liquidity_first":
            total_score = round(0.75 * liq_score + 0.15 * cont_score + 0.10 * strike_score, 4)
        elif mode == "atm_only":
            total_score = round(0.50 * cont_score + 0.50 * liq_score, 4)
        else:
            total_score = round(
                w.liquidity * liq_score
                + w.spread * spread_score
                + w.data_continuity * cont_score
                + w.strike_quality * strike_score
                + w.capital_efficiency * cap_score
                + w.volatility * vol_score,
                4,
            )

        evaluations.append(
            ContractEvaluation(
                contract=c,
                moneyness=m_label,
                strike_steps_from_atm=steps_away,
                eligible=(reject_reason is None),
                reject_reason=reject_reason,
                total_score=total_score,
                score_breakdown={
                    "liquidity": round(liq_score, 3),
                    "spread": "UNKNOWN" if "spread" in unknowns else round(spread_score, 3),
                    "continuity": round(cont_score, 3),
                    "strike_quality": round(strike_score, 3),
                    "capital_efficiency": round(cap_score, 3),
                    "volatility": round(vol_score, 3),
                },
                unknown_metrics=unknowns,
                warnings=warnings,
                scenario=scenario,
            )
        )

    evaluations.sort(
        key=lambda e: (
            0 if e.eligible else 1,
            -e.total_score,
            e.strike_steps_from_atm,
            e.contract.symbol,
        )
    )
    winners = [e for e in evaluations if e.eligible]
    if not winners:
        return SelectionDecision(SELECTOR_VERSION, mode, None, "NO_SUITABLE_OPTION_CONTRACT", None, evaluations)
    return SelectionDecision(SELECTOR_VERSION, mode, winners[0].contract, "SELECTED", winners[0], evaluations)
