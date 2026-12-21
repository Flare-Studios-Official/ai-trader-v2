import { useEffect, useRef } from 'react';
import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  LineSeries,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from 'lightweight-charts';
import { BarChart2 } from 'lucide-react';
import { useTheme } from '../../hooks/useTheme';
import type { MarketCandlesResponse, Position } from '../../types/api';
import { EmptyState } from '../ui/EmptyState';
import { Skeleton } from '../ui/Skeleton';

interface CandlestickChartProps {
  data: MarketCandlesResponse | null;
  position?: Position | null;
  loading?: boolean;
  height?: number;
}

export function CandlestickChart({
  data,
  position = null,
  loading = false,
  height = 420,
}: CandlestickChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { resolvedTheme } = useTheme();

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !data || data.candles.length === 0) return;

    const isDark = resolvedTheme === 'dark';
    const textColor = isDark ? '#94a3b8' : '#475569';
    const gridColor = isDark ? 'rgba(255,255,255,0.06)' : 'rgba(15,23,42,0.06)';
    const borderColor = isDark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.12)';
    const upColor = isDark ? '#34d399' : '#059669';
    const downColor = isDark ? '#f87171' : '#dc2626';

    const chart: IChartApi = createChart(container, {
      height,
      width: container.clientWidth,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor,
        fontFamily: "'JetBrains Mono', ui-monospace, monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
      rightPriceScale: {
        borderColor,
      },
      timeScale: {
        borderColor,
        timeVisible: true,
        secondsVisible: false,
      },
      crosshair: {
        vertLine: { color: isDark ? 'rgba(139,92,246,0.5)' : 'rgba(109,40,217,0.45)' },
        horzLine: { color: isDark ? 'rgba(139,92,246,0.5)' : 'rgba(109,40,217,0.45)' },
      },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor,
      downColor,
      borderVisible: false,
      wickUpColor: upColor,
      wickDownColor: downColor,
    });

    candleSeries.setData(
      data.candles.map((c) => ({
        time: c.time as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );

    // Optional backend-supplied volume panel
    const hasVolume = data.candles.some((c) => typeof c.volume === 'number' && c.volume > 0);
    if (hasVolume) {
      const volumeSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: '',
      });
      volumeSeries.priceScale().applyOptions({
        scaleMargins: { top: 0.82, bottom: 0 },
      });
      volumeSeries.setData(
        data.candles.map((c) => ({
          time: c.time as UTCTimestamp,
          value: c.volume ?? 0,
          color:
            c.close >= c.open
              ? isDark
                ? 'rgba(52, 211, 153, 0.25)'
                : 'rgba(5, 150, 105, 0.25)'
              : isDark
                ? 'rgba(248, 113, 113, 0.25)'
                : 'rgba(220, 38, 38, 0.25)',
        }))
      );
    }

    // Optional backend-supplied indicator overlays (frontend never calculates indicators)
    for (const overlay of data.overlays) {
      if (overlay.points.length === 0) continue;
      const lineSeries = chart.addSeries(LineSeries, {
        color: overlay.color ?? '#8b5cf6',
        lineWidth: 2,
        title: overlay.name,
      });
      lineSeries.setData(
        overlay.points.map((pt) => ({
          time: pt.time as UTCTimestamp,
          value: pt.value,
        }))
      );
    }

    // Signal / Entry / Exit markers from backend
    if (data.markers.length > 0) {
      const markers: SeriesMarker<Time>[] = data.markers.map((m) => {
        const isBuy = m.kind === 'BUY_SIGNAL' || m.kind === 'ENTRY';
        return {
          time: m.time as UTCTimestamp,
          position: isBuy ? 'belowBar' : 'aboveBar',
          color: isBuy ? upColor : downColor,
          shape: isBuy ? 'arrowUp' : 'arrowDown',
          text: m.label,
        };
      });
      createSeriesMarkers(candleSeries, markers);
    }

    // Reference lines for active position in this market
    if (position && position.market === data.market) {
      const entryNum = Number(position.entryPrice);
      if (Number.isFinite(entryNum)) {
        candleSeries.createPriceLine({
          price: entryNum,
          color: '#8b5cf6',
          lineWidth: 1,
          lineStyle: 2,
          axisLabelVisible: true,
          title: 'Entry',
        });
      }
      if (position.stopLoss) {
        const slNum = Number(position.stopLoss);
        if (Number.isFinite(slNum)) {
          candleSeries.createPriceLine({
            price: slNum,
            color: downColor,
            lineWidth: 1,
            lineStyle: 2,
            axisLabelVisible: true,
            title: 'SL',
          });
        }
      }
    }

    chart.timeScale().fitContent();

    const resizeObserver = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) {
        chart.applyOptions({ width: Math.max(240, Math.floor(entry.contentRect.width)) });
      }
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [data, position, resolvedTheme, height]);

  if (loading) {
    return <Skeleton className="w-full" />;
  }

  if (!data || data.candles.length === 0) {
    return (
      <EmptyState
        icon={BarChart2}
        title="No chart data available"
        description="Connect the backend to stream 1-minute base candles and reconstructed 5m / 15m series. The frontend does not invent candles or compute indicators."
      />
    );
  }

  return (
    <div className="space-y-2">
      {data.message && (
        <p className="rounded-lg border border-[var(--warning-border)] bg-[var(--warning-soft)] px-3 py-1.5 text-[11px] text-[var(--text-primary)]">
          {data.message}
        </p>
      )}
      <div
        ref={containerRef}
        style={{ height }}
        className="w-full overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]"
        aria-label={`${data.market} ${data.timeframe} candlestick chart`}
      />
    </div>
  );
}
