/**
 * WS5 route map: /login /dashboard /flows /flows/{id}/edit /runs /runs/{id}
 * /agents /agents/{id} /tools /models /skills /policies /guardrails
 * /knowledge /evals /settings/* — everything except /login and /register
 * sits behind the session gate inside the studio shell.
 */

import { Navigate, Route, Routes } from 'react-router';

import { AppShell } from './layouts/AppShell';
import { RequireSession } from './lib/session';
import { DashboardPage } from './pages/DashboardPage';
import { LoginPage } from './pages/LoginPage';
import { Placeholder } from './pages/Placeholder';
import { RegisterPage } from './pages/RegisterPage';

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<RequireSession />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route
            path="/flows"
            element={<Placeholder title="Workflows" lands="the flows list (P2.6)" />}
          />
          <Route
            path="/flows/:id/edit"
            element={<Placeholder title="Editor" lands="the canvas (P2.3)" />}
          />
          <Route
            path="/runs"
            element={<Placeholder title="Runs" lands="the executions list (P2.7)" />}
          />
          <Route
            path="/runs/:id"
            element={<Placeholder title="Run detail" lands="the run view (P2.7)" />}
          />
          <Route
            path="/agents"
            element={<Placeholder title="Agents" lands="the AI core (P4)" />}
          />
          <Route
            path="/agents/:id"
            element={<Placeholder title="Agent detail" lands="the AI core (P4)" />}
          />
          <Route
            path="/tools"
            element={<Placeholder title="Tools & MCP" lands="connectors & MCP (P5)" />}
          />
          <Route
            path="/models"
            element={<Placeholder title="Models" lands="the model layer (P4.1)" />}
          />
          <Route
            path="/skills"
            element={<Placeholder title="Skills" lands="the AI core (P4.7)" />}
          />
          <Route
            path="/policies"
            element={<Placeholder title="Policies" lands="the trust layer (P7)" />}
          />
          <Route
            path="/guardrails"
            element={<Placeholder title="Guardrails" lands="the trust layer (P7)" />}
          />
          <Route
            path="/knowledge"
            element={<Placeholder title="Knowledge" lands="knowledge & memory (P6)" />}
          />
          <Route
            path="/evals"
            element={<Placeholder title="Evaluations" lands="the trust layer (P7.3)" />}
          />
          <Route
            path="/settings/*"
            element={<Placeholder title="Settings" lands="the admin surface (P9.3)" />}
          />
          <Route path="*" element={<Placeholder title="Not found" lands="a valid route" />} />
        </Route>
      </Route>
    </Routes>
  );
}
