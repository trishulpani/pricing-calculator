import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";

export function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <header className="topbar">
        <Link to="/" className="brand">
          Pricing Calculator
        </Link>
        <nav>
          <NavLink to="/" end>
            Documents
          </NavLink>
          <NavLink to="/reports">Summary report</NavLink>
        </nav>
        <div className="topbar-right">
          <span className="muted">{user?.email}</span>
          <button type="button" className="btn ghost" onClick={logout}>
            Log out
          </button>
        </div>
      </header>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
