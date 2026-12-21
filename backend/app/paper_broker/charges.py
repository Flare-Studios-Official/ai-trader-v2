from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

TWO_DP = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class FeeSchedule:
    version: str = "IN_OPT_2025_V1"
    brokerage_per_order_inr: Decimal = Decimal("20.00")
    stt_sell_rate: Decimal = Decimal("0.001")
    nse_exchange_txn_rate: Decimal = Decimal("0.0003503")
    bse_exchange_txn_rate: Decimal = Decimal("0.000325")
    sebi_turnover_rate: Decimal = Decimal("0.000001")
    stamp_duty_buy_rate: Decimal = Decimal("0.00003")
    gst_rate: Decimal = Decimal("0.18")


@dataclass(frozen=True)
class ChargeBreakdown:
    fee_version: str
    side: str
    turnover: Decimal
    brokerage: Decimal
    stt: Decimal
    exchange_txn: Decimal
    sebi: Decimal
    stamp_duty: Decimal
    gst: Decimal
    total: Decimal


def calculate_option_charges(
    price: Decimal, quantity: int, side: str, exchange: str, schedule: FeeSchedule | None = None
) -> ChargeBreakdown:
    sched = schedule or FeeSchedule()
    side_u = side.upper()
    if side_u not in ("BUY", "SELL"):
        raise ValueError(f"Invalid charge side: {side}")
    if quantity <= 0 or price < 0:
        raise ValueError("Quantity must be positive and price non-negative")
    turnover = _q2(price * Decimal(quantity))
    brokerage = _q2(sched.brokerage_per_order_inr)
    stt = _q2(turnover * sched.stt_sell_rate) if side_u == "SELL" else Decimal("0.00")
    exch_rate = sched.bse_exchange_txn_rate if exchange.upper() in ("BSE", "BFO") else sched.nse_exchange_txn_rate
    exchange_txn = _q2(turnover * exch_rate)
    sebi = _q2(turnover * sched.sebi_turnover_rate)
    stamp_duty = _q2(turnover * sched.stamp_duty_buy_rate) if side_u == "BUY" else Decimal("0.00")
    gst = _q2((brokerage + exchange_txn + sebi) * sched.gst_rate)
    total = _q2(brokerage + stt + exchange_txn + sebi + stamp_duty + gst)
    return ChargeBreakdown(
        fee_version=sched.version, side=side_u, turnover=turnover, brokerage=brokerage,
        stt=stt, exchange_txn=exchange_txn, sebi=sebi, stamp_duty=stamp_duty, gst=gst, total=total,
    )
