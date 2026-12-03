import { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  ChevronDown,
  Info,
  LifeBuoy,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { REGISTERED_MODULES } from "../../modules/registry";

interface TopbarProps {
  onOpenMobileMenu: () => void;
}

export function Topbar({ onOpenMobileMenu }: TopbarProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [menuOpen, setMenuOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutsideClick(e: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(e.target as Node)
      ) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  if (!user) return null;

  const initials = user.full_name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  // Determine active module & active sub-page for OrangeHRM breadcrumb + contextual sub-bar
  const activeModule = REGISTERED_MODULES.find(
    (mod) =>
      location.pathname === mod.basePath ||
      location.pathname.startsWith(`${mod.basePath}/`)
  );

  const allowedSubTabs = activeModule
    ? activeModule.navItems.filter((item) =>
        item.allowedRoles.includes(user.role)
      )
    : [];

  const activeSubItem = allowedSubTabs.find(
    (item) => item.path === location.pathname
  );

  const headerModuleTitle = activeModule ? activeModule.groupLabel : "Dashboard";
  const headerLevelTitle =
    activeModule && activeSubItem && allowedSubTabs.length > 1
      ? activeSubItem.label
      : null;

  return (
    <>
      <header className="sticky top-0 z-20">
        {/* 1. OXD Signature Orange Gradient Header Bar */}
        <div className="oxd-topbar-gradient flex min-h-[60px] items-center justify-between px-5 text-white lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onOpenMobileMenu}
              aria-label="Open navigation"
              className="rounded-full p-1.5 text-white/90 hover:bg-white/15 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex flex-wrap items-baseline gap-2">
              <h1 className="text-[18px] font-extrabold tracking-tight text-white">
                {headerModuleTitle}
              </h1>
              {headerLevelTitle && (
                <>
                  <span className="text-sm text-white/70">/</span>
                  <span className="text-sm font-semibold text-white/90">
                    {headerLevelTitle}
                  </span>
                </>
              )}
            </div>
          </div>

          {/* Right User Profile Pill Dropdown (oxd-userdropdown) */}
          <div ref={dropdownRef} className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              className="flex items-center gap-2.5 rounded-full bg-white/15 py-1 pl-1.5 pr-3.5 text-left text-white ring-1 ring-white/25 transition hover:bg-white/25"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-xs font-extrabold text-[#FF7B1D] shadow-sm">
                {initials}
              </span>
              <span className="hidden max-w-[160px] truncate text-[13px] font-bold sm:inline">
                {user.full_name}
              </span>
              <ChevronDown
                className={`h-4 w-4 text-white/90 transition-transform ${
                  menuOpen ? "rotate-180" : ""
                }`}
              />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-2 w-52 origin-top-right rounded-2xl bg-white py-2 text-sm text-[#38455D] shadow-xl ring-1 ring-black/5"
              >
                <div className="border-b border-[#E8EAEF] px-4 py-2.5">
                  <div className="truncate text-xs font-extrabold text-[#38455D]">
                    {user.full_name}
                  </div>
                  <div className="mt-0.5 truncate text-[11px] font-semibold text-[#64728C]">
                    {user.job_title ?? user.email} · {user.role}
                  </div>
                </div>

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    setAboutOpen(true);
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-[13px] font-semibold text-[#38455D] hover:bg-[#F6F5FB] hover:text-[#FF7B1D]"
                >
                  <Info className="h-4 w-4 text-[#64728C]" />
                  About
                </button>

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate("/ai");
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-[13px] font-semibold text-[#38455D] hover:bg-[#F6F5FB] hover:text-[#FF7B1D]"
                >
                  <LifeBuoy className="h-4 w-4 text-[#64728C]" />
                  Support &amp; HR Copilot
                </button>

                <div className="my-1 border-t border-[#E8EAEF]" />

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    logout();
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-[13px] font-bold text-[#F35C17] hover:bg-[#FFF3E8]"
                >
                  <LogOut className="h-4 w-4" />
                  Logout
                </button>
              </div>
            )}
          </div>
        </div>

        {/* 2. OXD White Contextual Sub-Navigation Bar (oxd-topbar-body) */}
        <div className="flex min-h-[46px] items-center justify-between border-b border-[#E8EAEF] bg-white px-5 shadow-[0_2px_8px_rgba(56,69,93,0.03)] lg:px-8">
          <div className="flex items-center gap-2 overflow-x-auto py-1.5">
            {allowedSubTabs.length > 0 ? (
              allowedSubTabs.map((tab) => (
                <NavLink
                  key={tab.path}
                  to={tab.path}
                  end
                  className={({ isActive }) =>
                    `whitespace-nowrap rounded-full px-4 py-1 text-xs font-bold transition ${
                      isActive
                        ? "bg-[#FFF3E8] text-[#FF7B1D]"
                        : "text-[#64728C] hover:bg-[#F6F5FB] hover:text-[#38455D]"
                    }`
                  }
                >
                  {tab.label}
                </NavLink>
              ))
            ) : (
              <span className="rounded-full bg-[#FFF3E8] px-4 py-1 text-xs font-bold text-[#FF7B1D]">
                Overview
              </span>
            )}
          </div>
        </div>
      </header>

      {/* OrangeHRM-style About Modal (matches About.vue) */}
      {aboutOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-[440px] rounded-[20px] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#38455D]">About</h2>
              <button
                type="button"
                onClick={() => setAboutOpen(false)}
                className="rounded-full p-1 text-[#64728C] hover:bg-[#F6F5FB] hover:text-[#38455D]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />
            <dl className="grid grid-cols-[140px_1fr] gap-y-2.5 text-xs text-[#38455D]">
              <dt className="font-bold text-[#64728C]">Platform:</dt>
              <dd className="font-semibold">EasyHRM</dd>

              <dt className="font-bold text-[#64728C]">Active User:</dt>
              <dd className="font-semibold">{user.full_name}</dd>

              <dt className="font-bold text-[#64728C]">Access Role:</dt>
              <dd className="font-semibold">{user.role}</dd>

              {user.department_name && (
                <>
                  <dt className="font-bold text-[#64728C]">Department:</dt>
                  <dd className="font-semibold">{user.department_name}</dd>
                </>
              )}
            </dl>
          </div>
        </div>
      )}
    </>
  );
}
