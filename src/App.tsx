import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { AppModeProvider } from './hooks/useAppMode';
import { ThemeProvider } from './hooks/useTheme';
import { ToastProvider } from './hooks/useToast';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { DashboardPage } from './pages/DashboardPage';
import { FullReplayPage } from './pages/FullReplayPage';
import { LivePaperPage } from './pages/LivePaperPage';
import { PositionsTradesPage } from './pages/PositionsTradesPage';
import { SettingsPage } from './pages/SettingsPage';
import { SystemHealthPage } from './pages/SystemHealthPage';

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AppModeProvider>
          <BrowserRouter>
            <AppShell>
              <Routes>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/live-paper" element={<LivePaperPage />} />
                <Route path="/replay" element={<FullReplayPage />} />
                <Route path="/positions" element={<PositionsTradesPage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/health" element={<SystemHealthPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </AppShell>
          </BrowserRouter>
        </AppModeProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
