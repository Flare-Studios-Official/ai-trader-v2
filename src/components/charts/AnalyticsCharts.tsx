import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { useTheme } from '../../hooks/useTheme';
import type { AnalyticsSnapshot } from '../../types/api';
import { Card, CardHeader } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { Skeleton } from '../ui/Skeleton';

interface AnalyticsChartsProps {
  data: AnalyticsSnapshot | null;
  loading: boolean;
}

export function AnalyticsCharts({ data, loading }: AnalyticsChartsProps) {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  const axisColor = isDark ? '#94a3b8' : '#64748b';
  const gridColor = isDark ? 'rgba(255,255,255,0.06)' : 'rgba(15,23,42,0.08)';
  const tooltipStyle = {
    backgroundColor: isDark ? '#14141f' : '#ffffff',
    border: `1px solid ${isDark ? 'rgba(255,255,255,0.12)' : 'rgba(15,23,42,0.12)'}`,
    borderRadius: '10px',
    fontSize: '12px',
    color: isDark ? '#f1f5f9' : '#0f172a',
  };

  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {Array.from({ length: 6 }).map((_, i) => (
          <Card key={i}>
            <Skeleton className="h-4 w-36" />
            <Skeleton className="mt-4 h-[220px] w-full" />
          </Card>
        ))}
      </div>
    );
  }

  if (!data) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No analytics data available"
        description="Connect the backend to load analytics for the selected account mode. Live Paper and Replay metrics are always kept separate."
      />
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Net P&L over time */}
      <Card>
        <CardHeader title="Cumulative Net P&L" subtitle="Backend-calculated net P&L (INR)" />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.pnlOverTime}>
              <defs>
                <linearGradient id="violetPnlFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} />
              <YAxis tick={{ fill: axisColor, fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="monotone"
                dataKey="cumulativePnl"
                name="Cumulative P&L (₹)"
                stroke="#8b5cf6"
                strokeWidth={2}
                fill="url(#violetPnlFill)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Daily performance */}
      <Card>
        <CardHeader title="Daily Performance" subtitle="Day-by-day net P&L (INR)" />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.dailyPerformance}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} />
              <YAxis tick={{ fill: axisColor, fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="netPnl" name="Net P&L (₹)" radius={[6, 6, 0, 0]}>
                {data.dailyPerformance.map((entry, idx) => (
                  <Cell
                    key={idx}
                    fill={
                      entry.netPnl >= 0
                        ? isDark
                          ? '#34d399'
                          : '#059669'
                        : isDark
                          ? '#f87171'
                          : '#dc2626'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Market-wise performance */}
      <Card>
        <CardHeader
          title="Market-Wise Performance"
          subtitle="NIFTY, SENSEX, BANKNIFTY, BANKEX"
        />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.marketPerformance}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="market" tick={{ fill: axisColor, fontSize: 11 }} />
              <YAxis tick={{ fill: axisColor, fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="netPnl" name="Net P&L (₹)" radius={[6, 6, 0, 0]}>
                {data.marketPerformance.map((entry, idx) => (
                  <Cell
                    key={idx}
                    fill={
                      entry.netPnl >= 0
                        ? isDark
                          ? '#8b5cf6'
                          : '#6d28d9'
                        : isDark
                          ? '#f87171'
                          : '#dc2626'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Win/Loss Distribution */}
      <Card>
        <CardHeader title="Win / Loss Distribution" subtitle={`Total trades: ${data.totalTrades}`} />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data.winLossDistribution}
                dataKey="count"
                nameKey="label"
                cx="50%"
                cy="50%"
                innerRadius={58}
                outerRadius={86}
                paddingAngle={4}
              >
                {data.winLossDistribution.map((entry, idx) => (
                  <Cell
                    key={idx}
                    fill={
                      entry.label.toLowerCase().includes('win')
                        ? isDark
                          ? '#34d399'
                          : '#059669'
                        : isDark
                          ? '#f87171'
                          : '#dc2626'
                    }
                  />
                ))}
              </Pie>
              <Tooltip contentStyle={tooltipStyle} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Charges over time */}
      <Card>
        <CardHeader title="Charges Over Time" subtitle="Brokerage & statutory paper charges (INR)" />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.chargesOverTime}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} />
              <YAxis tick={{ fill: axisColor, fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="charges" name="Charges (₹)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Drawdown */}
      <Card>
        <CardHeader title="Drawdown" subtitle="Peak-to-trough drawdown supplied by backend" />
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.drawdownSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="date" tick={{ fill: axisColor, fontSize: 11 }} />
              <YAxis tick={{ fill: axisColor, fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area
                type="monotone"
                dataKey="drawdown"
                name="Drawdown (₹)"
                stroke="#f87171"
                strokeWidth={2}
                fill="rgba(248, 113, 113, 0.16)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
