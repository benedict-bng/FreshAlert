import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { getToken } from "./api.js";
import Sidebar from "./components/Sidebar.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Inventory from "./pages/Inventory.jsx";
import AddStock from "./pages/AddStock.jsx";
import ExpiryAlerts from "./pages/ExpiryAlerts.jsx";
import Actions from "./pages/Actions.jsx";
import Reports from "./pages/Reports.jsx";
import Settings from "./pages/Settings.jsx";
import Checkout from "./pages/Checkout.jsx";

function ProtectedLayout() {
  if (!getToken()) return <Navigate to="/login" replace />;
  return (
    <div className="app-shell">
      <Sidebar />
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/inventory" element={<Inventory />} />
        <Route path="/add-stock" element={<AddStock />} />
        <Route path="/alerts" element={<ExpiryAlerts />} />
        <Route path="/actions" element={<Actions />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/checkout" element={<Checkout />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
