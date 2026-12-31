import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LoadingState } from "./components/common/States";
import { AppProvider, useApp } from "./context/AppContext";
import { FarmPage } from "./pages/FarmPage";
import { HistoryPage } from "./pages/HistoryPage";
import { HomeChatPage } from "./pages/HomeChatPage";
import { LoginPage } from "./pages/LoginPage";
import { MarketPage } from "./pages/MarketPage";
import { SchemesPage } from "./pages/SchemesPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SetupWizardPage } from "./pages/SetupWizardPage";
import { StartPage } from "./pages/StartPage";
import { WeatherPage } from "./pages/WeatherPage";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 1 } },
});

const ProtectedRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { farmer, authLoading } = useApp();
  if (authLoading) return <LoadingState />;
  if (!farmer) return <Navigate to="/start" replace />;
  return children;
};

const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/start" element={<StartPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/setup" element={<SetupWizardPage />} />
    <Route path="/" element={<ProtectedRoute><HomeChatPage /></ProtectedRoute>} />
    <Route path="/market" element={<ProtectedRoute><MarketPage /></ProtectedRoute>} />
    <Route path="/farm" element={<ProtectedRoute><FarmPage /></ProtectedRoute>} />
    <Route path="/weather" element={<ProtectedRoute><WeatherPage /></ProtectedRoute>} />
    <Route path="/history" element={<ProtectedRoute><HistoryPage /></ProtectedRoute>} />
    <Route path="/schemes" element={<ProtectedRoute><SchemesPage /></ProtectedRoute>} />
    <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <AppProvider>
      <AppRoutes />
    </AppProvider>
  </QueryClientProvider>
);

export default App;
