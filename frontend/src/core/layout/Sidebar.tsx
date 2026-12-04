import { useMemo, useRef, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  Home,
  Search,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { REGISTERED_MODULES } from "../../modules/registry";
import { EasyHrmLogo } from "../components/EasyHrmLogo";

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

interface SidebarEntry {
  key: string;
  label: string;
  path: string;
  basePath?: string;
  searchKeywords: string;
  icon: LucideIcon;
  exact?: boolean;
}

/**
 *Collapsed sidebar width = 84px (center X = 42px).
 * - 40px Brand Emblem placed at pl-[22px] -> center X = 22 + 20 = 42px.
 * - 18px Search & Nav icons placed at X = 33px -> center X = 33 + 9 = 42px.
 * Every icon stays locked at the exact same (X, Y) coordinates whether collapsed or expanded.
 */
export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const { user } = useAuth();
  const location = useLocation();
  const [searchQuery, setSearchQuery] = useState("");
  const searchInputRef = useRef<HTMLInputElement>(null);

  const { primaryEntries, searchableSubEntries } = useMemo(() => {
    if (!user) {
      return {
        primaryEntries: [] as SidebarEntry[],
        searchableSubEntries: [] as SidebarEntry[],
      };
    }

    const primary: SidebarEntry[] = [
      {
        key: "dashboard-home",
        label: "Dashboard",
        path: "/",
        searchKeywords: "dashboard home overview workspace",
        icon: Home,
        exact: true,
      },
    ];

    const subEntries: SidebarEntry[] = [];

    for (const mod of REGISTERED_MODULES) {
      if (!mod.allowedRoles.includes(user.role)) continue;

      const allowedItems = mod.navItems.filter((item) =>
        item.allowedRoles.includes(user.role)
      );
      const entryPath = allowedItems[0]?.path ?? mod.basePath;

      primary.push({
        key: `mod:${mod.id}`,
        label: mod.groupLabel,
        path: entryPath,
        basePath: mod.basePath,
        searchKeywords: [
          mod.groupLabel,
          mod.cardTitle,
          ...allowedItems.map((i) => i.label),
        ]
          .join(" ")
          .toLowerCase(),
        icon: mod.icon,
      });

      if (allowedItems.length > 1) {
        for (const sub of allowedItems) {
          subEntries.push({
            key: `sub:${mod.id}:${sub.path}`,
            label: `${mod.groupLabel} · ${sub.label}`,
            path: sub.path,
            searchKeywords: `${mod.groupLabel} ${sub.label}`.toLowerCase(),
            icon: sub.icon,
            exact: true,
          });
        }
      }
    }

    return { primaryEntries: primary, searchableSubEntries: subEntries };
  }, [user]);

  if (!user) return null;

  const trimmedQuery = searchQuery.trim().toLowerCase();
  const visibleEntries = trimmedQuery
    ? [
        ...primaryEntries.filter((e) =>
          e.searchKeywords.includes(trimmedQuery)
        ),
        ...searchableSubEntries.filter((e) =>
          e.searchKeywords.includes(trimmedQuery)
        ),
      ]
    : primaryEntries;

  function isEntryActive(entry: SidebarEntry): boolean {
    if (entry.exact) {
      return location.pathname === entry.path;
    }
    if (entry.basePath) {
      return (
        location.pathname === entry.basePath ||
        location.pathname.startsWith(`${entry.basePath}/`)
      );
    }
    return location.pathname === entry.path;
  }

  function handleSearchIconClick(isCompact: boolean) {
    if (isCompact) {
      onToggleCollapse();
      setTimeout(() => {
        searchInputRef.current?.focus();
      }, 120);
    } else {
      searchInputRef.current?.focus();
    }
  }

  const panelContent = (isMobileDrawer: boolean) => {
    const isCompact = !isMobileDrawer && collapsed;

    return (
      <div className="relative h-full">
        {/* Floating Orange Collapse Toggle (outside overflow-hidden so -right-3 stays visible) */}
        {!isMobileDrawer && (
          <button
            type="button"
            onClick={onToggleCollapse}
            title={isCompact ? "Expand menu" : "Collapse menu"}
            aria-label={isCompact ? "Expand menu" : "Collapse menu"}
            className="absolute -right-3 top-[60px] z-40 flex h-6 w-6 items-center justify-center rounded-full bg-[#FF7B1D] text-white shadow-md transition hover:bg-[#e8660c]"
          >
            {isCompact ? (
              <ChevronRight className="h-3.5 w-3.5 stroke-[2.5]" />
            ) : (
              <ChevronLeft className="h-3.5 w-3.5 stroke-[2.5]" />
            )}
          </button>
        )}

        {/* Clipped inner container */}
        <div className="flex h-full flex-col overflow-hidden rounded-br-[34px] rounded-tr-[34px]">
          {/* 1. Brand Banner — Emblem fixed at pl-[22px] (center X = 42px) */}
          <div className="flex h-[72px] shrink-0 items-center justify-between overflow-hidden pl-[22px] pr-4">
            <Link
              to="/"
              onClick={isMobileDrawer ? onCloseMobile : undefined}
              className="shrink-0 focus:outline-none"
            >
              <EasyHrmLogo variant="banner" hideText={isCompact} />
            </Link>

            {isMobileDrawer && (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close navigation"
                className="rounded-full p-1.5 text-[#64728C] hover:bg-[#F6F5FB] hover:text-[#38455D]"
              >
                <X className="h-5 w-5" />
              </button>
            )}
          </div>

          {/* 2. Search Row — Fixed h-[48px], Search icon locked at center X = 42px */}
          <div className="flex h-[48px] shrink-0 items-center">
            <button
              type="button"
              onClick={() => handleSearchIconClick(isCompact)}
              title="Search menu"
              className={`ml-[23px] flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-full text-[#64728C] transition-colors ${
                isCompact
                  ? "hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                  : "hover:text-[#FF7B1D]"
              }`}
            >
              <Search className="h-[18px] w-[18px]" />
            </button>

            <div
              className={`mr-5 flex min-w-0 flex-1 items-center border-b border-[#E8EAEF] pb-1.5 pt-1 transition-opacity duration-150 focus-within:border-[#FF7B1D] ${
                isCompact
                  ? "pointer-events-none opacity-0"
                  : "opacity-100"
              }`}
            >
              <input
                ref={searchInputRef}
                type="text"
                tabIndex={isCompact ? -1 : 0}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search"
                className="min-w-0 w-full bg-transparent text-sm text-[#38455D] placeholder-[#9AA5B8] focus:outline-none"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="ml-1 text-xs text-[#9AA5B8] hover:text-[#38455D]"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* 3. Navigation Links — Fixed h-[44px] rows, icons locked at X = 33px (center X = 42px) */}
          <nav className="flex-1 space-y-1.5 overflow-y-auto overflow-x-hidden py-2">
            {visibleEntries.length === 0 ? (
              !isCompact && (
                <div className="whitespace-nowrap px-6 py-4 text-xs text-[#9AA5B8]">
                  No matching menu items
                </div>
              )
            ) : (
              visibleEntries.map((entry) => {
                const Icon = entry.icon;
                const active = isEntryActive(entry);
                return (
                  <NavLink
                    key={entry.key}
                    to={entry.path}
                    title={isCompact ? entry.label : undefined}
                    onClick={isMobileDrawer ? onCloseMobile : undefined}
                    className={`flex h-[44px] items-center overflow-hidden whitespace-nowrap text-[14px] transition-[margin,width,padding,border-radius,background-color,color] duration-200 ${
                      isCompact
                        ? `ml-[20px] w-[44px] rounded-full pl-[13px] ${
                            active
                              ? "hrm-active-pill font-bold"
                              : "text-[#64728C] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                          }`
                        : `ml-0 ${isMobileDrawer ? "w-[252px]" : "w-[244px]"} gap-3.5 rounded-r-full pl-[33px] pr-4 ${
                            active
                              ? "hrm-active-pill font-bold"
                              : "font-semibold text-[#64728C] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                          }`
                    }`}
                  >
                    <Icon className="h-[18px] w-[18px] shrink-0" />
                    <span
                      className={`truncate transition-opacity duration-150 ${
                        isCompact
                          ? "pointer-events-none w-0 opacity-0"
                          : "opacity-100"
                      }`}
                    >
                      {entry.label}
                    </span>
                  </NavLink>
                );
              })
            )}
          </nav>
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Desktop Sticky Rounded White Sidepanel (84px collapsed -> 256px expanded) */}
      <aside
        className={`sticky top-0 z-30 hidden h-screen shrink-0 rounded-br-[34px] rounded-tr-[34px] bg-white shadow-[4px_0px_26px_rgba(56,69,93,0.08)] transition-[width] duration-200 lg:block ${
          collapsed ? "w-[84px]" : "w-[256px]"
        }`}
      >
        {panelContent(false)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#38455D]/40 backdrop-blur-[1px]"
            onClick={onCloseMobile}
          />
          <aside className="relative z-10 h-full w-[264px] rounded-br-[34px] rounded-tr-[34px] bg-white shadow-2xl">
            {panelContent(true)}
          </aside>
        </div>
      )}
    </>
  );
}
