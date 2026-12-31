import { Building2, LayoutGrid, List } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

const PAGES = [
  { to: "/", label: "監看牆", icon: LayoutGrid },
  { to: "/floors", label: "3D 樓層", icon: Building2 },
  { to: "/devices", label: "裝置管理", icon: List },
];

export function Layout() {
  return (
    <div className="shell">
      <nav className="rail" aria-label="主要功能">
        <p className="rail-title">建築物監視器管理系統</p>
        <ul>
          {PAGES.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink to={to} end>
                <Icon aria-hidden />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <Outlet />
    </div>
  );
}
