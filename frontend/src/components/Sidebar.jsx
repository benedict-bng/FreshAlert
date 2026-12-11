import { NavLink, useNavigate } from "react-router-dom";
import { clearSession, getUser } from "../api.js";

const LINKS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/inventory", label: "Inventory" },
  { to: "/add-stock", label: "Add Stock" },
  { to: "/alerts", label: "Expiry Alerts" },
  { to: "/actions", label: "Actions & Waste" },
  { to: "/checkout", label: "Discounted Checkout" },
  { to: "/reports", label: "Reports" },
  { to: "/settings", label: "Settings" },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const user = getUser();

  const logout = () => {
    clearSession();
    navigate("/login");
  };

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark">F</span>
        <div>
          <strong>FreshAlert</strong>
          <small>{user?.shop_name || "Liz MiniMart"}</small>
        </div>
      </div>
      <nav>
        {LINKS.map((l) => (
          <NavLink key={l.to} to={l.to} end={l.end} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            {l.label}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span>Signed in as {user?.username}</span>
        <button className="btn btn-ghost" onClick={logout}>
          Log out
        </button>
      </div>
    </aside>
  );
}
