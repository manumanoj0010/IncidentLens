import { NavLink, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  AlertTriangle,
  Upload,
  Clock,
  Bot,
  LogOut,
  Shield,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";

const navItems = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/incidents", icon: AlertTriangle, label: "Incidents" },
  { to: "/upload", icon: Upload, label: "Upload" },
  { to: "/timeline", icon: Clock, label: "Timeline" },
  { to: "/assistant", icon: Bot, label: "AI Assistant" },
];

export function AppLayout() {
  const { logout, user } = useAuth();

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-dark-1 border-r border-dark-2 flex flex-col">
        {/* Logo */}
        <div className="h-16 flex items-center gap-3 px-6 border-b border-dark-2">
          <Shield className="h-7 w-7 text-brand-500" />
          <span className="text-xl font-bold text-white tracking-tight">
            IncidentLens
          </span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 py-4 px-3 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-brand-600/10 text-brand-400"
                    : "text-slate-400 hover:text-slate-200 hover:bg-dark-2"
                }`
              }
            >
              <item.icon className="h-5 w-5" />
              {item.label}
            </NavLink>
          ))}
        </nav>

        {/* User / Logout */}
        <div className="p-4 border-t border-dark-2">
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-400 truncate">
              {user?.email || "User"}
            </span>
            <button
              onClick={logout}
              className="text-slate-500 hover:text-slate-300 transition-colors"
              aria-label="Logout"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto bg-dark-0">
        <div className="p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
