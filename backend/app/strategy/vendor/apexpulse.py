"""
ApexPulse V13 - 1M Complete   (TradingView Pine Script v6  ->  Python)
======================================================================

Direct, line-by-line port of the Pine indicator.  NOT a redesign.

Execution model (mirrors Pine)
------------------------------
* Pine executes the whole script once per bar, top to bottom.  `var` variables
  persist from bar to bar; on a *forming* (realtime) bar they are rolled back
  to the last committed bar before every tick.
* This module reproduces that with a small, deep-copyable `_State` object:
    - `process_candle(..., confirmed=True)`  -> runs on the real state and
      COMMITS it (equivalent to barstate.isconfirmed == true / a historical bar).
    - `process_candle(..., confirmed=False)` -> runs on a COPY of the state and
      discards it (equivalent to a realtime tick on the forming bar).
* `lockOnClose` (barstate.isconfirmed gate) is applied exactly as in Pine:
  confirmGate = confirmed if lock_on_close else True.

Everything that Pine calls `na` is represented by float NaN (or None for ints
that are `na`).  Comparisons with NaN are False, exactly like Pine.  Where Pine
math.max/min return na when an argument is na, `pmax`/`pmin` do the same
(Python's built-in max/min do NOT).

See README.md for the full mapping, the unavoidable differences, and the
parity-testing procedure.
"""
from __future__ import annotations

import copy
import math
import numbers
from collections import deque
from dataclasses import dataclass, field
from datetime import timezone
from typing import Any, Deque, Dict, Iterable, List, Optional

NAN = float("nan")


# ============================================================================
# Pine-semantics helpers
# ============================================================================
def isna(x: Any) -> bool:
    """Pine na(): True for None / NaN."""
    return x is None or x != x


def nz(x: Any, repl: Any = 0.0) -> Any:
    """Pine nz()."""
    return repl if isna(x) else x


def pmax(*args: float) -> float:
    """Pine math.max(): returns na if ANY argument is na."""
    if any(isna(a) for a in args):
        return NAN
    return max(args)


def pmin(*args: float) -> float:
    """Pine math.min(): returns na if ANY argument is na."""
    if any(isna(a) for a in args):
        return NAN
    return min(args)


def pround(x: float) -> float:
    """Pine math.round(): nearest integer, ties toward +inf (NOT banker's rounding)."""
    if isna(x):
        return NAN
    return math.floor(x + 0.5)


def to_epoch(ts: Any) -> int:
    """Candle OPEN time -> integer epoch seconds (ms epochs auto-detected)."""
    if isinstance(ts, numbers.Integral):
        v = int(ts)
    elif isinstance(ts, numbers.Real):
        v = int(ts)
    elif hasattr(ts, "timestamp"):
        if getattr(ts, "tzinfo", None) is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return int(ts.timestamp())
    else:
        raise TypeError(f"Unsupported timestamp type: {type(ts)}")
    return v // 1000 if v > 100_000_000_000 else v


def tf_to_seconds(tf: str) -> int:
    """Pine timeframe.in_seconds() for the subset needed here (seconds/minutes)."""
    t = str(tf).strip().upper()
    if t.isdigit():
        return int(t) * 60
    if t.endswith("S") and t[:-1].isdigit():
        return int(t[:-1])
    raise ValueError(
        f"Timeframe '{tf}' not supported: D/W/M HTF bars depend on exchange session "
        "calendars which cannot be derived from 1m candles alone."
    )


# ============================================================================
# Configuration (Pine `input.*` values)
# ============================================================================
@dataclass
class Config:
    # 1. Auto-Market & 1-Minute Engine
    auto_market: bool = True
    lock_on_close: bool = True
    use_adaptive: bool = True
    manual_atr_len: int = 10
    manual_factor: float = 2.1
    # 2. Trend, Structure & Pattern Engine
    fast_ema_len: int = 9
    slow_ema_len: int = 21
    trend_ema_len: int = 50
    pivot_len: int = 4
    wall_lookback: int = 15
    pattern_mem_bars: int = 4
    rsi_len: int = 14
    adx_len: int = 14
    # 3. Signal Placement & Optional Quality Filters
    min_quality_show: int = 0
    block_exhaust_lbl: bool = False
    block_chop_lbl: bool = False
    show_score_on_lbl: bool = True
    # 4. Non-Repainting MTF Confirmation
    use_mtf: bool = True
    htf1_tf: str = "5"
    htf2_tf: str = "15"
    # 5. Weights
    w_trend: float = 14.0
    w_struct: float = 14.0
    w_mom: float = 12.0
    w_fuel: float = 14.0
    w_candle: float = 10.0
    w_room: float = 10.0
    w_volume: float = 8.0
    w_vol_reg: float = 6.0
    w_regime: float = 6.0
    w_mtf_setup: float = 6.0
    # 6. Visuals
    bg_transp: int = 80
    label_size_opt: str = "Large"
    bull_color: str = "#00E676"
    bear_color: str = "#FF1744"


@dataclass
class SymbolInfo:
    """Pine syminfo.* / timeframe.* values the script reads."""
    ticker: str = "NIFTY"          # syminfo.ticker  (no exchange prefix)
    type: str = "index"            # syminfo.type: stock/index/crypto/forex/futures/cfd...
    mintick: float = 0.05          # syminfo.mintick
    chart_tf_seconds: int = 60     # timeframe.in_seconds()
    timeframe_period: str = "1"    # timeframe.period


# ============================================================================
# Section 2 : automatic market detection & self-calibration
# ============================================================================
@dataclass
class MarketProfile:
    name: str
    atr_len: int
    base_factor: float
    min_body: float
    max_stretch: float
    min_adx: float
    max_chop: float


def resolve_market(cfg: Config, sym: SymbolInfo) -> MarketProfile:
    u = sym.ticker.upper()
    t = sym.type
    has = lambda *k: any(x in u for x in k)  # noqa: E731

    is_banknifty = has("BANKNIFTY", "CNXBANK")
    is_bankex = has("BANKEX")
    is_finnifty = has("FINNIFTY", "CNXFIN")
    is_midcap = has("MIDCP", "MIDCAP")
    is_sensex = has("SENSEX", "BSESN")
    is_nifty = has("NIFTY", "CNX") and not is_banknifty and not is_finnifty and not is_midcap
    is_us = has("US100", "NAS100", "NDX", "SPX", "US500", "US30", "DJI")
    is_crypto = t == "crypto" or has("BTC", "ETH", "SOL")
    is_comm = has("XAU", "GOLD", "XAG", "SILVER", "CRUDE", "USOIL", "NGAS")
    is_forex = t == "forex"

    if is_nifty: name = "NIFTY 50"
    elif is_sensex: name = "SENSEX"
    elif is_banknifty: name = "BANKNIFTY"
    elif is_bankex: name = "BANKEX"
    elif is_finnifty: name = "FINNIFTY"
    elif is_midcap: name = "MIDCAP NIFTY"
    elif is_us: name = "US INDEX"
    elif is_crypto: name = "CRYPTO"
    elif is_comm: name = "COMMODITY"
    elif is_forex: name = "FOREX"
    else: name = "EQUITY / INDEX"

    auto = cfg.auto_market
    if auto:
        atr_len = 12 if (is_crypto or is_forex) else 10
        if is_nifty: base = 2.10
        elif is_sensex: base = 2.15
        elif is_banknifty or is_bankex: base = 2.25
        elif is_finnifty or is_midcap: base = 2.15
        elif is_us: base = 2.20
        elif is_crypto: base = 2.35
        elif is_comm: base = 2.20
        elif is_forex: base = 2.00
        else: base = 2.10
        min_body = 0.38 if is_crypto else (0.32 if is_forex else 0.35)
        max_stretch = 2.05 if (is_banknifty or is_bankex or is_crypto) else (1.75 if is_forex else 1.85)
        min_adx = 15.0 if is_forex else (18.0 if is_crypto else 17.0)
        max_chop = 63.0 if (is_banknifty or is_crypto) else 61.8
    else:
        atr_len, base = cfg.manual_atr_len, cfg.manual_factor
        min_body, max_stretch, min_adx, max_chop = 0.35, 1.85, 17.0, 61.8
    return MarketProfile(name, atr_len, base, min_body, max_stretch, min_adx, max_chop)


# ============================================================================
# Pine ta.* primitives (stateful, one .update() per bar, deep-copyable)
# ============================================================================
class _Sma:
    """ta.sma: na until `n` bars exist (and na if any na in the window)."""
    def __init__(self, n: int):
        self.n = n
        self.w: Deque[float] = deque(maxlen=n)

    def update(self, x: float) -> float:
        self.w.append(x)
        if len(self.w) < self.n:
            return NAN
        return sum(self.w) / self.n


class _Sum(_Sma):
    """math.sum / ta.sum."""
    def update(self, x: float) -> float:
        self.w.append(x)
        if len(self.w) < self.n:
            return NAN
        return sum(self.w)


class _Highest:
    """ta.highest: na until `n` bars exist."""
    def __init__(self, n: int):
        self.n = n
        self.w: Deque[float] = deque(maxlen=n)

    def update(self, x: float) -> float:
        self.w.append(x)
        if len(self.w) < self.n or any(isna(v) for v in self.w):
            return NAN
        return max(self.w)


class _Lowest(_Highest):
    def update(self, x: float) -> float:
        self.w.append(x)
        if len(self.w) < self.n or any(isna(v) for v in self.w):
            return NAN
        return min(self.w)


class _Ema:
    """ta.ema: seeded with the first source value (NOT an SMA seed)."""
    def __init__(self, n: int):
        self.alpha = 2.0 / (n + 1)
        self.v = NAN

    def update(self, x: float) -> float:
        if isna(self.v):
            self.v = x
        else:
            self.v = self.alpha * x + (1.0 - self.alpha) * self.v
        return self.v


class _Rma:
    """ta.rma: seeded with SMA(n) of the first n non-na values, then Wilder smoothing."""
    def __init__(self, n: int):
        self.n = n
        self.alpha = 1.0 / n
        self.v = NAN
        self.buf: Deque[float] = deque(maxlen=n)

    def update(self, x: float) -> float:
        self.buf.append(x)
        if isna(self.v):
            if len(self.buf) == self.n and not any(isna(b) for b in self.buf):
                self.v = sum(self.buf) / self.n
            else:
                self.v = NAN
        else:
            self.v = self.alpha * x + (1.0 - self.alpha) * self.v
        return self.v


class _Rsi:
    """ta.rsi = 100 - 100/(1+rma(max(chg,0))/rma(max(-chg,0)))."""
    def __init__(self, n: int):
        self.up, self.dn = _Rma(n), _Rma(n)
        self.prev = NAN

    def update(self, x: float) -> float:
        if isna(self.prev):
            u = d = NAN
        else:
            ch = x - self.prev
            u, d = max(ch, 0.0), max(-ch, 0.0)
        self.prev = x
        au, ad = self.up.update(u), self.dn.update(d)
        if isna(au) or isna(ad):
            return NAN
        if ad == 0.0:
            return NAN if au == 0.0 else 100.0
        return 100.0 - 100.0 / (1.0 + au / ad)


class _Dmi:
    """ta.dmi(diLength, adxSmoothing) -> (plus, minus, adx), using Pine's documented equivalent."""
    def __init__(self, di_len: int, adx_len: int):
        self.r_tr, self.r_p, self.r_m = _Rma(di_len), _Rma(di_len), _Rma(di_len)
        self.r_adx = _Rma(adx_len)
        self.ph = self.pl = self.pc = NAN
        self.fix_p = self.fix_m = NAN

    @staticmethod
    def _div100(a: float, b: float) -> float:
        if isna(a) or isna(b) or b == 0.0:
            return NAN
        return 100.0 * a / b

    def update(self, h: float, l: float, c: float):
        up = h - self.ph                       # ta.change(high)
        down = -(l - self.pl)                  # -ta.change(low)
        tr = NAN if isna(self.pc) else max(h - l, abs(h - self.pc), abs(l - self.pc))  # ta.tr (handle_na=false)
        plus_dm = NAN if isna(up) else (up if (up > down and up > 0) else 0.0)
        minus_dm = NAN if isna(down) else (down if (down > up and down > 0) else 0.0)
        self.ph, self.pl, self.pc = h, l, c
        trur = self.r_tr.update(tr)
        plus = self._div100(self.r_p.update(plus_dm), trur)
        minus = self._div100(self.r_m.update(minus_dm), trur)
        if not isna(plus): self.fix_p = plus   # fixnan()
        else: plus = self.fix_p
        if not isna(minus): self.fix_m = minus
        else: minus = self.fix_m
        s = plus + minus
        adx_in = abs(plus - minus) / (1.0 if s == 0 else s)
        adx = 100.0 * self.r_adx.update(adx_in)
        return plus, minus, adx


class _Pivot:
    """
    ta.pivothigh / ta.pivotlow (value of the pivot bar, reported `right` bars later).
    tie_rule (UNVERIFIED against TradingView - see README):
        "first": left strict, right non-strict  (plateau -> first bar)
        "last" : left non-strict, right strict  (plateau -> last bar)
        "both" : both non-strict                (every tied bar)
    """
    def __init__(self, left: int, right: int, is_high: bool, tie_rule: str):
        self.L, self.R, self.is_high, self.rule = left, right, is_high, tie_rule
        self.w: Deque[float] = deque(maxlen=left + right + 1)

    def update(self, x: float) -> float:
        self.w.append(x)
        if len(self.w) < self.L + self.R + 1:
            return NAN
        w = list(self.w)
        ctr = w[self.L]
        if isna(ctr):
            return NAN
        left, right = w[: self.L], w[self.L + 1:]
        left_strict = self.rule in ("first",)
        right_strict = self.rule in ("last",)
        if self.is_high:
            okl = all(ctr > v for v in left) if left_strict else all(ctr >= v for v in left)
            okr = all(ctr > v for v in right) if right_strict else all(ctr >= v for v in right)
        else:
            okl = all(ctr < v for v in left) if left_strict else all(ctr <= v for v in left)
            okr = all(ctr < v for v in right) if right_strict else all(ctr <= v for v in right)
        return ctr if (okl and okr) else NAN


class _BarsSince:
    """ta.barssince: na until condition was true once."""
    def __init__(self):
        self.last: Optional[int] = None

    def update(self, cond: bool, bar_index: int) -> float:
        if cond:
            self.last = bar_index
        return NAN if self.last is None else float(bar_index - self.last)


class _HtfTracker:
    """
    request.security(syminfo.tickerid, tf, f_htfState(), gaps_off, lookahead_off)
    rebuilt from the 1m stream.  f_htfState returns [_dir[1], _rsi[1]].

    Only the HTF CLOSE matters (ema20/ema50/rsi14 of close), so only closes are tracked.
    `dirs[-1]` / `rsis[-1]` = values of the most recently CLOSED HTF bar.

    Modes (see README, "HTF / request.security"):
      realtime       : chart bar inside HTF bar H sees D(H-1)             (live behaviour)
      tv_historical  : last chart bar of H sees D(H-1), earlier chart bars of H see D(H-2)
                       (how lookahead_off + [1] behaves on historical bars; UNVERIFIED)
    """
    def __init__(self, tf_sec: int, anchor: int):
        self.tf, self.anchor = tf_sec, anchor
        self.bucket: Optional[int] = None
        self.close = NAN
        self.ema_f, self.ema_s, self.rsi = _Ema(20), _Ema(50), _Rsi(14)
        self.dirs: Deque[float] = deque(maxlen=2)
        self.rsis: Deque[float] = deque(maxlen=2)

    def push(self, ts: int, c: float) -> None:
        b = ts - ((ts - self.anchor) % self.tf)
        if self.bucket is None:
            self.bucket = b
        elif b != self.bucket:
            ef, es, r = self.ema_f.update(self.close), self.ema_s.update(self.close), self.rsi.update(self.close)
            cl = self.close
            d = 1 if (cl > ef and ef > es) else (-1 if (cl < ef and ef < es) else 0)
            self.dirs.append(float(d))
            self.rsis.append(r)
            self.bucket = b
        self.close = c

    def read(self, ts: int, chart_tf: int, mode: str):
        is_last_chart_bar = (ts + chart_tf) >= (self.bucket + self.tf)
        k = 1 if (mode == "realtime" or is_last_chart_bar) else 2
        d = self.dirs[-k] if len(self.dirs) >= k else NAN
        r = self.rsis[-k] if len(self.rsis) >= k else NAN
        return d, r


# ============================================================================
# Output containers
# ============================================================================
@dataclass
class Signal:
    side: str                    # "BUY" | "SELL"
    ts: int
    bar_index: int
    status: str                  # "CONFIRMED" | "FORMING"
    anchor_price: float          # label y: low for BUY, high for SELL
    label_text: str
    label_style: str
    label_color: str
    text_color: str
    label_size: str
    tooltip: str
    alert_message: Optional[str]  # alert() text; only set for CONFIRMED (freq_once_per_bar_close)
    quality: int
    tier: str
    fuel_state: str
    high_quality: bool


@dataclass
class BarResult:
    ts: int
    bar_index: int
    confirmed: bool
    buy_signal: bool
    sell_signal: bool
    signal_status: str           # "CONFIRMED" | "FORMING" | "NONE"
    trend_dir: int
    st_baseline: float           # plot "Adaptive Trend Line"
    trend_color: str
    bg_color: str                # bgcolor(color.new(activeTrendColor, bgTransp))
    bg_transparency: int
    buy_quality: Optional[int]
    sell_quality: Optional[int]
    signals: List[Signal]
    alerts: List[str]            # alert() calls
    alertconditions: Dict[str, bool]
    alertcondition_messages: Dict[str, str]
    values: Dict[str, Any]       # every intermediate series (used by the parity harness)


# ============================================================================
# Persistent state (everything Pine keeps across bars)
# ============================================================================
class _State:
    def __init__(self, cfg: Config, mp: MarketProfile, tf1: int, tf2: int, anchor: int, tie: str):
        self.n = 0
        self.last_ts: Optional[int] = None
        # [1] history of raw series
        self.p_open = self.p_high = self.p_low = self.p_close = NAN
        self.p_body = NAN
        self.p_bull = False
        self.p_bear = False
        # ATR / volatility / volume
        self.atr = _Rma(mp.atr_len)
        self.atr_sma = _Sma(50)
        self.vol_sma = _Sma(20)
        # var consecBull / consecBear
        self.consec_bull = 0
        self.consec_bear = 0
        # 3-bar windows (+ [3] history)
        self.lo3, self.hi3 = _Lowest(3), _Highest(3)
        self.lo3_hist: Deque[float] = deque(maxlen=4)
        self.hi3_hist: Deque[float] = deque(maxlen=4)
        # structure
        self.piv_hi = _Pivot(cfg.pivot_len, cfg.pivot_len, True, tie)
        self.piv_lo = _Pivot(cfg.pivot_len, cfg.pivot_len, False, tie)
        self.last_sw_high = self.prev_sw_high = NAN
        self.last_sw_low = self.prev_sw_low = NAN
        self.struct_bias = 0
        self.high_broken = False
        self.low_broken = False
        # walls
        self.wall_hi, self.wall_lo = _Highest(cfg.wall_lookback), _Lowest(cfg.wall_lookback)
        self.p_wall_hi = self.p_wall_lo = NAN          # series [1]
        # breakout/retest memory
        self.broken_res_level = NAN
        self.broken_res_bar: Optional[int] = None
        self.broken_sup_level = NAN
        self.broken_sup_bar: Optional[int] = None
        # trend / momentum
        self.ema_fast, self.ema_slow, self.ema_trend = _Ema(cfg.fast_ema_len), _Ema(cfg.slow_ema_len), _Ema(cfg.trend_ema_len)
        self.fast_hist: Deque[float] = deque(maxlen=4)
        self.slow_hist: Deque[float] = deque(maxlen=4)
        self.rsi = _Rsi(cfg.rsi_len)
        self.macd_f, self.macd_s, self.macd_sig = _Ema(12), _Ema(26), _Ema(9)
        self.hist_hist: Deque[float] = deque(maxlen=2)   # macdHist[1], [2]
        self.dmi = _Dmi(cfg.adx_len, cfg.adx_len)
        self.tr_sum14, self.hi14, self.lo14 = _Sum(14), _Highest(14), _Lowest(14)
        # var upperBand / lowerBand / trendDir
        self.upper_band = NAN
        self.lower_band = NAN
        self.trend_dir = 1
        # barssince
        self.bs_bull_engulf, self.bs_bull_pin, self.bs_bull_maru = _BarsSince(), _BarsSince(), _BarsSince()
        self.bs_bear_engulf, self.bs_bear_pin, self.bs_bear_maru = _BarsSince(), _BarsSince(), _BarsSince()
        # HTF
        self.htf1 = _HtfTracker(tf1, anchor)
        self.htf2 = _HtfTracker(tf2, anchor)


# ============================================================================
# Text helpers (cosmetic; used only for label tooltips / alert strings)
# ============================================================================
def _mintick_decimals(mintick: float) -> int:
    s = f"{mintick:.10f}".rstrip("0")
    return len(s.split(".")[1]) if "." in s else 0


def _fmt_mintick(x: float, mintick: float) -> str:
    if isna(x):
        return "NaN"
    return f"{round(x / mintick) * mintick:.{_mintick_decimals(mintick)}f}"


def _fmt_hash(x: float, decimals: int) -> str:
    """str.tostring(x, '#.##') / '#.#'."""
    if isna(x):
        return "NaN"
    s = f"{x:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _tier(q: int) -> str:
    return "Very High" if q >= 80 else "High" if q >= 65 else "Moderate" if q >= 45 else "Low"


def _qge(q: Optional[int], th: int) -> bool:
    return q is not None and q >= th


# ============================================================================
# Engine
# ============================================================================
class ApexPulse:
    """
    Parameters
    ----------
    htf_mode : "tv_historical" (default) | "realtime"
        How request.security(lookahead_off) with `[1]` is emulated (see README).
        Only affects the MTF part of the quality score; the trend flip itself
        (and therefore BUY/SELL at default min_quality_show = 0) does not use it.
    pivot_tie_rule : "first" | "last" | "both"   (see _Pivot)
    htf_anchor_offset : seconds; HTF bar boundaries = anchor + k*tf. 0 = epoch aligned.
    """

    def __init__(self, cfg: Optional[Config] = None, sym: Optional[SymbolInfo] = None,
                 htf_mode: str = "tv_historical", pivot_tie_rule: str = "first",
                 htf_anchor_offset: int = 0):
        if htf_mode not in ("tv_historical", "realtime"):
            raise ValueError("htf_mode must be 'tv_historical' or 'realtime'")
        if pivot_tie_rule not in ("first", "last", "both"):
            raise ValueError("pivot_tie_rule must be 'first', 'last' or 'both'")
        self.cfg = cfg or Config()
        self.sym = sym or SymbolInfo()
        self.mp = resolve_market(self.cfg, self.sym)
        self.htf_mode = htf_mode
        self.tf1_sec = tf_to_seconds(self.cfg.htf1_tf)
        self.tf2_sec = tf_to_seconds(self.cfg.htf2_tf)
        self.total_weight = max(
            self.cfg.w_trend + self.cfg.w_struct + self.cfg.w_mom + self.cfg.w_fuel + self.cfg.w_candle
            + self.cfg.w_room + self.cfg.w_volume + self.cfg.w_vol_reg + self.cfg.w_regime + self.cfg.w_mtf_setup, 1.0)
        self.s = _State(self.cfg, self.mp, self.tf1_sec, self.tf2_sec, htf_anchor_offset, pivot_tie_rule)
        self.signals: List[Signal] = []          # confirmed signals only

    # ------------------------------------------------------------------ API
    def process_candle(self, ts: Any, o: float, h: float, l: float, c: float,
                       v: float = 0.0, confirmed: bool = True) -> BarResult:
        """
        ts        : candle OPEN time (epoch s / ms, datetime, pandas Timestamp)
        confirmed : True  -> candle is CLOSED: state is committed (historical bar / isconfirmed)
                    False -> candle still FORMING: computed on a state copy, nothing is committed
        Candles must arrive in strictly increasing time order; a forming candle's
        ts must be newer than the last committed candle.
        """
        ts = to_epoch(ts)
        if self.s.last_ts is not None and ts <= self.s.last_ts:
            raise ValueError(f"Out-of-order / duplicate candle: ts={ts} <= last committed {self.s.last_ts}")
        o, h, l, c = float(o), float(h), float(l), float(c)
        v = NAN if v is None else float(v)
        if confirmed:
            res = self._step(self.s, ts, o, h, l, c, v, True)
            self.signals.extend(res.signals)
        else:
            res = self._step(copy.deepcopy(self.s), ts, o, h, l, c, v, False)
        return res

    def process_history(self, df) -> "Any":
        """Process a DataFrame of CLOSED candles chronologically. Returns a DataFrame of per-bar values."""
        import pandas as pd
        cols = {str(x).lower(): x for x in df.columns}
        if "time" in cols:
            times = df[cols["time"]]
        elif "timestamp" in cols:
            times = df[cols["timestamp"]]
        else:
            times = df.index
        o, h, l, c = (df[cols[k]].to_numpy(float) for k in ("open", "high", "low", "close"))
        v = df[cols["volume"]].to_numpy(float) if "volume" in cols else [0.0] * len(df)
        rows = []
        for i, t in enumerate(list(times)):
            r = self.process_candle(t, o[i], h[i], l[i], c[i], v[i], confirmed=True)
            row = dict(r.values)
            row["ts"] = r.ts
            row["signal_status"] = r.signal_status
            rows.append(row)
        return pd.DataFrame(rows).set_index("ts")

    # --------------------------------------------------------------- core
    def _step(self, s: _State, ts: int, o: float, h: float, l: float, c: float, v: float,
              confirmed: bool) -> BarResult:
        cfg, sym, mp = self.cfg, self.sym, self.mp
        mintick = sym.mintick
        bar_index = s.n
        confirm_gate = confirmed if cfg.lock_on_close else True        # confirmGate

        # ==================================================================
        # 3. VOLATILITY, CANDLE GEOMETRY, FUEL, VOLUME
        # ==================================================================
        tr_true = (h - l) if isna(s.p_close) else max(h - l, abs(h - s.p_close), abs(l - s.p_close))  # ta.tr(true)
        atr_val = s.atr.update(tr_true)
        safe_atr = pmax(nz(atr_val, h - l), mintick)
        atr_baseline = nz(s.atr_sma.update(safe_atr), safe_atr)
        vol_ratio = safe_atr / pmax(atr_baseline, mintick)

        body_size = abs(c - o)
        full_range = pmax(h - l, mintick)
        body_ratio = body_size / full_range
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        bull_close_p = (c - l) / full_range
        bear_close_p = (h - c) / full_range

        is_bull = c > o
        is_bear = c < o

        if is_bull:
            s.consec_bull += 1
            s.consec_bear = 0
        elif is_bear:
            s.consec_bear += 1
            s.consec_bull = 0
        else:
            s.consec_bull = 0
            s.consec_bear = 0

        lowest3 = s.lo3.update(l)
        highest3 = s.hi3.update(h)
        bull_stretch = (c - lowest3) / safe_atr
        bear_stretch = (highest3 - c) / safe_atr
        is_bull_exh = (s.consec_bull >= 3 and bull_stretch >= mp.max_stretch) or (bull_stretch >= mp.max_stretch * 1.30)
        is_bear_exh = (s.consec_bear >= 3 and bear_stretch >= mp.max_stretch) or (bear_stretch >= mp.max_stretch * 1.30)

        raw_vol = nz(v, 0.0)
        vol_sma20 = s.vol_sma.update(raw_vol)
        has_volume = raw_vol > 0.0 and nz(vol_sma20, 0.0) > 0.0
        rel_vol = raw_vol / pmax(vol_sma20, 1e-6) if has_volume else 1.0
        vol_expand = has_volume and rel_vol >= 1.15
        vol_climax = has_volume and rel_vol >= 2.20 and body_ratio < 0.35

        # ==================================================================
        # 4. MARKET STRUCTURE
        # ==================================================================
        ph = s.piv_hi.update(h)
        pl = s.piv_lo.update(l)

        if not isna(ph):
            s.prev_sw_high = s.last_sw_high
            s.last_sw_high = ph
            s.high_broken = False
        if not isna(pl):
            s.prev_sw_low = s.last_sw_low
            s.last_sw_low = pl
            s.low_broken = False

        is_hh = not isna(s.last_sw_high) and not isna(s.prev_sw_high) and s.last_sw_high > s.prev_sw_high
        is_lh = not isna(s.last_sw_high) and not isna(s.prev_sw_high) and s.last_sw_high < s.prev_sw_high
        is_hl = not isna(s.last_sw_low) and not isna(s.prev_sw_low) and s.last_sw_low > s.prev_sw_low
        is_ll = not isna(s.last_sw_low) and not isna(s.prev_sw_low) and s.last_sw_low < s.prev_sw_low

        bull_bos = bull_choch = bear_bos = bear_choch = False

        if not isna(s.last_sw_high) and not s.high_broken and c > s.last_sw_high:
            s.high_broken = True
            if s.struct_bias == -1:
                bull_choch = True
            else:
                bull_bos = True
            s.struct_bias = 1

        if not isna(s.last_sw_low) and not s.low_broken and c < s.last_sw_low:
            s.low_broken = True
            if s.struct_bias == 1:
                bear_choch = True
            else:
                bear_bos = True
            s.struct_bias = -1

        bull_sweep = (not isna(s.last_sw_low) and l < s.last_sw_low and c > s.last_sw_low
                      and is_bull and lower_wick >= body_size * 0.8)
        bear_sweep = (not isna(s.last_sw_high) and h > s.last_sw_high and c < s.last_sw_high
                      and is_bear and upper_wick >= body_size * 0.8)

        # coiled-spring staircase
        s.lo3_hist.append(lowest3)
        s.hi3_hist.append(highest3)
        recent_low3 = lowest3
        low3_back = s.lo3_hist[-4] if len(s.lo3_hist) >= 4 else NAN       # ta.lowest(low,3)[3]
        prior_low3 = nz(low3_back, recent_low3)
        recent_high3 = highest3
        high3_back = s.hi3_hist[-4] if len(s.hi3_hist) >= 4 else NAN
        prior_high3 = nz(high3_back, recent_high3)

        higher_low_stair = recent_low3 > prior_low3 and is_bull and c > s.p_high
        lower_high_stair = recent_high3 < prior_high3 and is_bear and c < s.p_low

        # S/R walls: ta.highest(high, N)[1]
        wall_hi_now = s.wall_hi.update(h)
        wall_lo_now = s.wall_lo.update(l)
        box_ceiling = nz(s.p_wall_hi, h)
        box_floor = nz(s.p_wall_lo, l)
        s.p_wall_hi, s.p_wall_lo = wall_hi_now, wall_lo_now
        room_to_ceiling = (box_ceiling - c) / safe_atr
        room_to_floor = (c - box_floor) / safe_atr
        broke_ceiling = c > box_ceiling
        broke_floor = c < box_floor
        hit_ceil_wall = room_to_ceiling >= 0.0 and room_to_ceiling < 0.45 and not broke_ceiling
        hit_floor_wall = room_to_floor >= 0.0 and room_to_floor < 0.45 and not broke_floor

        # breakout / retest memory
        if (bull_bos or bull_choch or (broke_ceiling and s.p_close <= box_ceiling)) and confirm_gate:
            s.broken_res_level = s.last_sw_high if (bull_bos or bull_choch) else box_ceiling
            s.broken_res_bar = bar_index
        if (bear_bos or bear_choch or (broke_floor and s.p_close >= box_floor)) and confirm_gate:
            s.broken_sup_level = s.last_sw_low if (bear_bos or bear_choch) else box_floor
            s.broken_sup_bar = bar_index

        bull_retest = (not isna(s.broken_res_level) and s.broken_res_bar is not None
                       and (bar_index - s.broken_res_bar >= 1) and (bar_index - s.broken_res_bar <= 8)
                       and l <= (s.broken_res_level + safe_atr * 0.35) and c > s.broken_res_level
                       and is_bull and bull_close_p >= 0.60)
        bear_retest = (not isna(s.broken_sup_level) and s.broken_sup_bar is not None
                       and (bar_index - s.broken_sup_bar >= 1) and (bar_index - s.broken_sup_bar <= 8)
                       and h >= (s.broken_sup_level - safe_atr * 0.35) and c < s.broken_sup_level
                       and is_bear and bear_close_p >= 0.60)

        # ==================================================================
        # 5. TREND, MOMENTUM, REGIME, ADAPTIVE SUPERTREND
        # ==================================================================
        fast_ema = s.ema_fast.update(c)
        slow_ema = s.ema_slow.update(c)
        trend_ema = s.ema_trend.update(c)
        s.fast_hist.append(fast_ema)
        s.slow_hist.append(slow_ema)
        fast3 = s.fast_hist[-4] if len(s.fast_hist) >= 4 else NAN
        slow3 = s.slow_hist[-4] if len(s.slow_hist) >= 4 else NAN
        fast_slope = (fast_ema - nz(fast3, fast_ema)) / safe_atr
        slow_slope = (slow_ema - nz(slow3, slow_ema)) / safe_atr

        rsi_val = s.rsi.update(c)
        macd_line = s.macd_f.update(c) - s.macd_s.update(c)
        macd_sig = s.macd_sig.update(macd_line)
        macd_hist = macd_line - macd_sig
        h1 = s.hist_hist[-1] if len(s.hist_hist) >= 1 else NAN
        h2 = s.hist_hist[-2] if len(s.hist_hist) >= 2 else NAN
        s.hist_hist.append(macd_hist)
        macd_bull_accel = macd_hist > 0 and macd_hist >= nz(h1, macd_hist)
        macd_bear_accel = macd_hist < 0 and macd_hist <= nz(h1, macd_hist)
        macd_turn_bull = macd_hist > nz(h1, macd_hist) and nz(h1, macd_hist) <= nz(h2, macd_hist)
        macd_turn_bear = macd_hist < nz(h1, macd_hist) and nz(h1, macd_hist) >= nz(h2, macd_hist)

        di_plus, di_minus, adx_val = s.dmi.update(h, l, c)

        sum_tr14 = s.tr_sum14.update(tr_true)
        range14 = pmax(s.hi14.update(h) - s.lo14.update(l), mintick)
        chop_ratio = pmax(sum_tr14 / range14, 1.0001)
        chop_index = pmin(100.0, pmax(0.0, 100.0 * math.log10(chop_ratio) / math.log10(14.0)))
        is_choppy = chop_index > mp.max_chop and adx_val < mp.min_adx

        if cfg.use_adaptive:
            adaptive_factor = mp.base_factor * pmax(0.85, pmin(1.25, 1.0 / math.sqrt(pmax(0.35, vol_ratio))))
        else:
            adaptive_factor = mp.base_factor
        hl2 = (h + l) / 2.0
        raw_upper = hl2 + adaptive_factor * safe_atr
        raw_lower = hl2 - adaptive_factor * safe_atr

        prev_lower = nz(s.lower_band, raw_lower)
        prev_upper = nz(s.upper_band, raw_upper)
        prev_close = nz(s.p_close, c)
        prev_trend = s.trend_dir                       # nz(trendDir[1], 1)

        if confirm_gate:
            lower = raw_lower if (raw_lower > prev_lower or prev_close < prev_lower) else prev_lower
            upper = raw_upper if (raw_upper < prev_upper or prev_close > prev_upper) else prev_upper
            if prev_trend == -1 and c > prev_upper:
                valid_body_break = (is_bull and body_ratio >= mp.min_body
                                    and (fast_ema >= slow_ema or higher_low_stair or bull_bos or bull_choch))
                if valid_body_break:
                    trend = 1
                    lower = raw_lower
                else:
                    trend = -1
                    upper = pmax(prev_upper, c + safe_atr * 0.25)
            elif prev_trend == 1 and c < prev_lower:
                valid_body_break = (is_bear and body_ratio >= mp.min_body
                                    and (fast_ema <= slow_ema or lower_high_stair or bear_bos or bear_choch))
                if valid_body_break:
                    trend = -1
                    upper = raw_upper
                else:
                    trend = 1
                    lower = pmin(prev_lower, c - safe_atr * 0.25)
            else:
                trend = prev_trend
        else:
            lower, upper, trend = prev_lower, prev_upper, prev_trend
        s.lower_band, s.upper_band, s.trend_dir = lower, upper, trend
        st_baseline = lower if trend == 1 else upper

        # ==================================================================
        # 6. CANDLESTICK INTELLIGENCE & PATTERN MEMORY
        # ==================================================================
        bull_engulf = is_bull and s.p_bear and c >= s.p_open and o <= s.p_close and body_size > s.p_body
        bear_engulf = is_bear and s.p_bull and c <= s.p_open and o >= s.p_close and body_size > s.p_body
        hammer = lower_wick >= body_size * 1.8 and upper_wick <= body_size * 0.65 and body_ratio >= 0.08
        shooting_star = upper_wick >= body_size * 1.8 and lower_wick <= body_size * 0.65 and body_ratio >= 0.08
        bull_pin = lower_wick >= full_range * 0.55 and bull_close_p >= 0.65
        bear_pin = upper_wick >= full_range * 0.55 and bear_close_p >= 0.65
        bull_maru = is_bull and body_ratio >= 0.72 and body_size >= safe_atr * 0.45
        bear_maru = is_bear and body_ratio >= 0.72 and body_size >= safe_atr * 0.45

        mem = cfg.pattern_mem_bars
        mem_bull_engulf = nz(s.bs_bull_engulf.update(bull_engulf, bar_index), 9999) <= mem
        mem_hammer = nz(s.bs_bull_pin.update(hammer or bull_pin, bar_index), 9999) <= mem
        mem_bull_maru = nz(s.bs_bull_maru.update(bull_maru, bar_index), 9999) <= mem
        mem_bear_engulf = nz(s.bs_bear_engulf.update(bear_engulf, bar_index), 9999) <= mem
        mem_shooting = nz(s.bs_bear_pin.update(shooting_star or bear_pin, bar_index), 9999) <= mem
        mem_bear_maru = nz(s.bs_bear_maru.update(bear_maru, bar_index), 9999) <= mem

        bull_pattern_text = ("Marubozu " if mem_bull_maru else "") + ("Engulfing " if mem_bull_engulf else "") + ("Hammer/Pin " if mem_hammer else "")
        if bull_pattern_text == "":
            bull_pattern_text = "HL Staircase" if higher_low_stair else ("Structure Break" if (bull_bos or bull_choch) else "Momentum Break")
        bear_pattern_text = ("Marubozu " if mem_bear_maru else "") + ("Engulfing " if mem_bear_engulf else "") + ("Star/Pin " if mem_shooting else "")
        if bear_pattern_text == "":
            bear_pattern_text = "LH Staircase" if lower_high_stair else ("Structure Break" if (bear_bos or bear_choch) else "Momentum Break")

        # ==================================================================
        # 7. MULTI-TIMEFRAME (request.security, lookahead_off, [1])
        # ==================================================================
        s.htf1.push(ts, c)
        s.htf2.push(ts, c)
        mode = self.htf_mode if confirmed else "realtime"
        htf1_dir_raw, htf1_rsi_raw = s.htf1.read(ts, sym.chart_tf_seconds, mode)
        htf2_dir_raw, htf2_rsi_raw = s.htf2.read(ts, sym.chart_tf_seconds, mode)
        htf1_valid = cfg.use_mtf and self.tf1_sec > sym.chart_tf_seconds
        htf2_valid = cfg.use_mtf and self.tf2_sec > sym.chart_tf_seconds
        htf1_dir = int(nz(htf1_dir_raw, 0)) if htf1_valid else 0
        htf2_dir = int(nz(htf2_dir_raw, 0)) if htf2_valid else 0

        # ==================================================================
        # 8. 10-FACTOR QUALITY ENGINE
        # ==================================================================
        f_trend_bull = ((0.35 if trend == 1 else 0.0) + (0.25 if fast_ema > slow_ema else 0.0)
                        + (0.20 if c > trend_ema else 0.0)
                        + (0.20 if (fast_slope > 0.05 and slow_slope > 0.0) else (0.10 if fast_slope > 0.0 else 0.0)))
        f_trend_bear = ((0.35 if trend == -1 else 0.0) + (0.25 if fast_ema < slow_ema else 0.0)
                        + (0.20 if c < trend_ema else 0.0)
                        + (0.20 if (fast_slope < -0.05 and slow_slope < 0.0) else (0.10 if fast_slope < 0.0 else 0.0)))

        f_struct_bull = ((0.35 if s.struct_bias == 1 else 0.0) + (0.30 if (is_hl or higher_low_stair) else 0.0)
                         + (0.15 if is_hh else 0.0) + (0.20 if (bull_bos or bull_choch) else 0.0))
        f_struct_bear = ((0.35 if s.struct_bias == -1 else 0.0) + (0.30 if (is_lh or lower_high_stair) else 0.0)
                         + (0.15 if is_ll else 0.0) + (0.20 if (bear_bos or bear_choch) else 0.0))

        f_rsi_bull = (0.35 if (rsi_val >= 48.0 and rsi_val <= 65.0)
                      else (0.18 if (rsi_val > 65.0 and rsi_val <= 72.0)
                            else (0.20 if (rsi_val >= 40.0 and rsi_val < 48.0) else 0.05)))
        f_rsi_bear = (0.35 if (rsi_val >= 35.0 and rsi_val <= 52.0)
                      else (0.18 if (rsi_val >= 28.0 and rsi_val < 35.0)
                            else (0.20 if (rsi_val > 52.0 and rsi_val <= 60.0) else 0.05)))
        f_mom_bull = (f_rsi_bull + (0.35 if macd_bull_accel else (0.25 if macd_turn_bull else 0.05))
                      + (0.30 if (adx_val >= mp.min_adx and di_plus > di_minus) else (0.15 if di_plus > di_minus else 0.0)))
        f_mom_bear = (f_rsi_bear + (0.35 if macd_bear_accel else (0.25 if macd_turn_bear else 0.05))
                      + (0.30 if (adx_val >= mp.min_adx and di_minus > di_plus) else (0.15 if di_minus > di_plus else 0.0)))

        f_fuel_bull = (0.05 if is_bull_exh else
                       (1.0 if (bull_stretch >= 0.45 and bull_stretch <= 1.45) else
                        (0.55 if (bull_stretch > 1.45 and bull_stretch < mp.max_stretch) else 0.35)))
        f_fuel_bear = (0.05 if is_bear_exh else
                       (1.0 if (bear_stretch >= 0.45 and bear_stretch <= 1.45) else
                        (0.55 if (bear_stretch > 1.45 and bear_stretch < mp.max_stretch) else 0.35)))

        f_can_bull = pmin(1.0, (0.35 if mem_bull_engulf else 0.0) + (0.30 if mem_hammer else 0.0)
                          + (0.30 if mem_bull_maru else 0.0)
                          + (0.35 if (bull_close_p >= 0.70 and is_bull) else (0.15 if is_bull else 0.0)))
        f_can_bear = pmin(1.0, (0.35 if mem_bear_engulf else 0.0) + (0.30 if mem_shooting else 0.0)
                          + (0.30 if mem_bear_maru else 0.0)
                          + (0.35 if (bear_close_p >= 0.70 and is_bear) else (0.15 if is_bear else 0.0)))

        f_room_bull = 1.0 if broke_ceiling else (0.15 if hit_ceil_wall else (0.85 if room_to_ceiling >= 1.2 else 0.55))
        f_room_bear = 1.0 if broke_floor else (0.15 if hit_floor_wall else (0.85 if room_to_floor >= 1.2 else 0.55))

        f_vol_bull = (0.60 if not has_volume else
                      (0.10 if vol_climax else (1.0 if (vol_expand and is_bull) else (0.60 if rel_vol >= 0.85 else 0.30))))
        f_vol_bear = (0.60 if not has_volume else
                      (0.10 if vol_climax else (1.0 if (vol_expand and is_bear) else (0.60 if rel_vol >= 0.85 else 0.30))))

        f_vol_reg = (1.0 if (vol_ratio >= 0.85 and vol_ratio <= 1.60)
                     else (0.65 if (vol_ratio >= 0.65 and vol_ratio <= 2.10) else 0.25))
        f_regime = (0.10 if is_choppy else
                    (1.0 if (chop_index < 50.0 and adx_val >= mp.min_adx) else (0.65 if chop_index <= mp.max_chop else 0.30)))

        if not cfg.use_mtf:
            mtf_bull_part = mtf_bear_part = 0.50
        else:
            mtf_bull_part = ((0.45 if htf1_dir == 1 else (0.25 if htf1_dir == 0 else 0.0))
                             + (0.35 if htf2_dir == 1 else (0.15 if htf2_dir == 0 else 0.0)))
            mtf_bear_part = ((0.45 if htf1_dir == -1 else (0.25 if htf1_dir == 0 else 0.0))
                             + (0.35 if htf2_dir == -1 else (0.15 if htf2_dir == 0 else 0.0)))
        f_mtf_bull = pmin(1.0, mtf_bull_part + (0.25 if (bull_retest or bull_sweep) else 0.0))
        f_mtf_bear = pmin(1.0, mtf_bear_part + (0.25 if (bear_retest or bear_sweep) else 0.0))

        w = cfg
        raw_buy = 100.0 * (
            f_trend_bull * w.w_trend + f_struct_bull * w.w_struct + f_mom_bull * w.w_mom
            + f_fuel_bull * w.w_fuel + f_can_bull * w.w_candle + f_room_bull * w.w_room
            + f_vol_bull * w.w_volume + f_vol_reg * w.w_vol_reg + f_regime * w.w_regime + f_mtf_bull * w.w_mtf_setup
        ) / self.total_weight
        raw_sell = 100.0 * (
            f_trend_bear * w.w_trend + f_struct_bear * w.w_struct + f_mom_bear * w.w_mom
            + f_fuel_bear * w.w_fuel + f_can_bear * w.w_candle + f_room_bear * w.w_room
            + f_vol_bear * w.w_volume + f_vol_reg * w.w_vol_reg + f_regime * w.w_regime + f_mtf_bear * w.w_mtf_setup
        ) / self.total_weight

        bq = pround(pmax(0.0, pmin(100.0, raw_buy)))
        sq = pround(pmax(0.0, pmin(100.0, raw_sell)))
        buy_q: Optional[int] = None if isna(bq) else int(bq)
        sell_q: Optional[int] = None if isna(sq) else int(sq)

        # ==================================================================
        # 9. EXACT TREND-START BUY / SELL TRIGGER
        # ==================================================================
        raw_buy_flip = confirm_gate and trend == 1 and prev_trend == -1
        raw_sell_flip = confirm_gate and trend == -1 and prev_trend == 1
        buy_signal = (raw_buy_flip and _qge(buy_q, cfg.min_quality_show)
                      and not (cfg.block_exhaust_lbl and is_bull_exh) and not (cfg.block_chop_lbl and is_choppy))
        sell_signal = (raw_sell_flip and _qge(sell_q, cfg.min_quality_show)
                       and not (cfg.block_exhaust_lbl and is_bear_exh) and not (cfg.block_chop_lbl and is_choppy))
        high_qual_buy = buy_signal and buy_q >= 65
        high_qual_sell = sell_signal and sell_q >= 65

        # ==================================================================
        # 10. VISUAL / ALERT OUTPUTS
        # ==================================================================
        lbl_size = {"Normal": "normal", "Large": "large", "Huge": "huge"}.get(cfg.label_size_opt, "large")
        status = "CONFIRMED" if confirmed else "FORMING"
        signals: List[Signal] = []
        alerts: List[str] = []
        ph1 = (f"{sym.timeframe_period}")

        def htf_text(valid: bool, d: int) -> str:
            return "N/A" if not valid else ("Bull" if d == 1 else "Bear" if d == -1 else "Neutral")

        h1t, h2t = htf_text(htf1_valid, htf1_dir), htf_text(htf2_valid, htf2_dir)

        if buy_signal:
            fuel = "EXHAUSTED (Stretched)" if is_bull_exh else ("COILED SPRING (Fresh)" if higher_low_stair else "FRESH BREAKOUT")
            tier = _tier(buy_q)
            lbl = ("BUY\nQ:" + str(buy_q)) if cfg.show_score_on_lbl else "BUY"
            tip = ("ApexPulse 1M — BUY"
                   + "\nMarket Profile: " + mp.name + " (" + sym.ticker + ")"
                   + "\nEntry Close: " + _fmt_mintick(c, mintick)
                   + "\nQuality Score: " + str(buy_q) + "/100 (" + tier + ")"
                   + "\nFuel State: " + fuel + " (" + _fmt_hash(bull_stretch, 2) + "x ATR)"
                   + "\nPattern: " + bull_pattern_text
                   + "\nRSI(14): " + _fmt_hash(rsi_val, 1) + " | ADX: " + _fmt_hash(adx_val, 1) + " | Chop: " + _fmt_hash(chop_index, 1)
                   + "\nMTF (" + cfg.htf1_tf + "m / " + cfg.htf2_tf + "m): " + h1t + " / " + h2t
                   + "\nAdaptive Factor: " + _fmt_hash(mp.base_factor, 2) + " (VolRatio " + _fmt_hash(vol_ratio, 2) + ")")
            alert_msg = ("BUY | " + sym.ticker + " (" + ph1 + ") [" + mp.name + "] @ " + _fmt_mintick(c, mintick)
                         + " | Q:" + str(buy_q) + "/100 (" + tier + ") | " + fuel)
            if confirmed:
                alerts.append(alert_msg)
            signals.append(Signal("BUY", ts, bar_index, status, l, lbl, "label_up", cfg.bull_color, "#000000",
                                  lbl_size, tip, alert_msg if confirmed else None, buy_q, tier, fuel, bool(high_qual_buy)))

        if sell_signal:
            fuel = "EXHAUSTED (Stretched)" if is_bear_exh else ("COILED SPRING (Fresh)" if lower_high_stair else "FRESH BREAKDOWN")
            tier = _tier(sell_q)
            lbl = ("SELL\nQ:" + str(sell_q)) if cfg.show_score_on_lbl else "SELL"
            tip = ("ApexPulse 1M — SELL"
                   + "\nMarket Profile: " + mp.name + " (" + sym.ticker + ")"
                   + "\nEntry Close: " + _fmt_mintick(c, mintick)
                   + "\nQuality Score: " + str(sell_q) + "/100 (" + tier + ")"
                   + "\nFuel State: " + fuel + " (" + _fmt_hash(bear_stretch, 2) + "x ATR)"
                   + "\nPattern: " + bear_pattern_text
                   + "\nRSI(14): " + _fmt_hash(rsi_val, 1) + " | ADX: " + _fmt_hash(adx_val, 1) + " | Chop: " + _fmt_hash(chop_index, 1)
                   + "\nMTF (" + cfg.htf1_tf + "m / " + cfg.htf2_tf + "m): " + h1t + " / " + h2t
                   + "\nAdaptive Factor: " + _fmt_hash(mp.base_factor, 2) + " (VolRatio " + _fmt_hash(vol_ratio, 2) + ")")
            alert_msg = ("SELL | " + sym.ticker + " (" + ph1 + ") [" + mp.name + "] @ " + _fmt_mintick(c, mintick)
                         + " | Q:" + str(sell_q) + "/100 (" + tier + ") | " + fuel)
            if confirmed:
                alerts.append(alert_msg)
            signals.append(Signal("SELL", ts, bar_index, status, h, lbl, "label_down", cfg.bear_color, "#FFFFFF",
                                  lbl_size, tip, alert_msg if confirmed else None, sell_q, tier, fuel, bool(high_qual_sell)))

        active_color = cfg.bull_color if trend == 1 else cfg.bear_color
        tmpl = lambda side, hq="": (f"ApexPulse 1M {hq}{side} on {sym.ticker} ({sym.timeframe_period}) at {_fmt_hash(c, 10)}")  # noqa: E731
        alertconds = {
            "V13 1M: BUY Signal": buy_signal,
            "V13 1M: SELL Signal": sell_signal,
            "V13 1M: High-Quality BUY (Q>=65)": high_qual_buy,
            "V13 1M: High-Quality SELL (Q>=65)": high_qual_sell,
        }
        alertcond_msgs = {
            "V13 1M: BUY Signal": tmpl("BUY"),
            "V13 1M: SELL Signal": tmpl("SELL"),
            "V13 1M: High-Quality BUY (Q>=65)": tmpl("BUY", "High-Quality "),
            "V13 1M: High-Quality SELL (Q>=65)": tmpl("SELL", "High-Quality "),
        }

        values: Dict[str, Any] = {
            "safe_atr": safe_atr, "vol_ratio": vol_ratio, "adaptive_factor": adaptive_factor,
            "rsi": rsi_val, "adx": adx_val, "di_plus": di_plus, "di_minus": di_minus,
            "chop_index": chop_index, "fast_ema": fast_ema, "slow_ema": slow_ema, "trend_ema": trend_ema,
            "macd_hist": macd_hist, "rel_vol": rel_vol,
            "bull_stretch_atr": bull_stretch, "bear_stretch_atr": bear_stretch,
            "box_ceiling": box_ceiling, "box_floor": box_floor,
            "upper_band": upper, "lower_band": lower, "st_baseline": st_baseline,
            "raw_buy_score": raw_buy, "raw_sell_score": raw_sell,
            "ph": ph, "pl": pl, "last_sw_high": s.last_sw_high, "last_sw_low": s.last_sw_low,
            "htf1_rsi_raw": htf1_rsi_raw, "htf2_rsi_raw": htf2_rsi_raw,
            "trend_dir": trend, "prev_trend": prev_trend, "struct_bias": s.struct_bias,
            "htf1_dir": htf1_dir, "htf2_dir": htf2_dir,
            "buy_quality": buy_q if buy_q is not None else NAN,
            "sell_quality": sell_q if sell_q is not None else NAN,
            "consec_bull": s.consec_bull, "consec_bear": s.consec_bear,
            "raw_buy_flip": raw_buy_flip, "raw_sell_flip": raw_sell_flip,
            "buy_signal": buy_signal, "sell_signal": sell_signal,
            "high_qual_buy": high_qual_buy, "high_qual_sell": high_qual_sell,
            "bull_bos": bull_bos, "bull_choch": bull_choch, "bear_bos": bear_bos, "bear_choch": bear_choch,
            "bull_sweep": bull_sweep, "bear_sweep": bear_sweep,
            "higher_low_stair": higher_low_stair, "lower_high_stair": lower_high_stair,
            "bull_retest": bull_retest, "bear_retest": bear_retest,
            "is_bull_exhausted": is_bull_exh, "is_bear_exhausted": is_bear_exh, "is_choppy": is_choppy,
            "bull_engulf": bull_engulf, "bear_engulf": bear_engulf,
            "mem_bull_engulf": mem_bull_engulf, "mem_hammer": mem_hammer, "mem_bull_marubozu": mem_bull_maru,
            "mem_bear_engulf": mem_bear_engulf, "mem_shooting_star": mem_shooting, "mem_bear_marubozu": mem_bear_maru,
            "confirmed": confirmed,
        }

        # ---- commit [1] history (Pine's implicit series history) -------------
        s.p_open, s.p_high, s.p_low, s.p_close = o, h, l, c
        s.p_body = body_size
        s.p_bull, s.p_bear = is_bull, is_bear
        s.n += 1
        s.last_ts = ts

        sig_status = "NONE" if not (buy_signal or sell_signal) else status
        return BarResult(
            ts=ts, bar_index=bar_index, confirmed=confirmed,
            buy_signal=buy_signal, sell_signal=sell_signal, signal_status=sig_status,
            trend_dir=trend, st_baseline=st_baseline, trend_color=active_color,
            bg_color=active_color, bg_transparency=cfg.bg_transp,
            buy_quality=buy_q, sell_quality=sell_q, signals=signals, alerts=alerts,
            alertconditions=alertconds, alertcondition_messages=alertcond_msgs, values=values,
        )
