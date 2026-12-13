import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Link, Navigate, Outlet, useLocation } from "react-router";
import { useAuth } from "@/app/providers/auth/AuthContext";
import { ROLE_LABEL } from "@/app/providers/auth/roles";
import { useTheme } from "@/app/providers/theme/ThemeContext";
import { activeNavKey, NAV_BY_ROLE } from "@/app/router/navigation";
import type { NavItem } from "@/app/router/navigation";
import { useNavCounts } from "@/app/router/useNavCounts";
import { Button } from "@/components/Button/Button";
import { Icon } from "@/components/Icon/Icon";
import { PillNav } from "@/components/PillNav/PillNav";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import "./AppShell.css";

interface AppShellProps {
  counts?: Record<string, number>;
  layout?: "desktop" | "mobile";
  children?: ReactNode;
}

function initials(name: string) {
  return name.split(" ").map(word => word[0]).slice(0, 2).join("");
}

// The tab bar fits five items: past that, the first four and a "Más" button that opens the rest
const TAB_SLOTS = 5;

interface NavLinkItemProps {
  item: NavItem;
  activeKey: string | undefined;
  count: number | undefined;
  label: string;
}

function NavLinkItem({ item, activeKey, count, label }: NavLinkItemProps) {
  const isActive = item.key === activeKey;
  return (
    <Link
      to={item.to}
      className={isActive ? "app-shell__nav-item active" : "app-shell__nav-item"}
      aria-current={isActive ? "page" : undefined}
    >
      <Icon name={item.icon} size={20} />
      <span className="app-shell__nav-label">{label}</span>
      {count ? <span className="app-shell__count">{count}</span> : null}
    </Link>
  );
}

interface TabBarProps {
  nav: NavItem[];
  activeKey: string | undefined;
  counts: Record<string, number>;
  pathname: string;
}

function TabBar({ nav, activeKey, counts, pathname }: TabBarProps) {
  // Remembers the route where the panel was opened, so moving to another route closes it
  const [openAt, setOpenAt] = useState<string | null>(null);
  const open = openAt === pathname;
  const barRef = useRef<HTMLDivElement>(null);
  const moreRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!barRef.current?.contains(event.target as Node)) setOpenAt(null);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpenAt(null);
      moreRef.current?.focus();
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const overflow = nav.length > TAB_SLOTS;
  const visible = overflow ? nav.slice(0, TAB_SLOTS - 1) : nav;
  const hidden = overflow ? nav.slice(TAB_SLOTS - 1) : [];
  const moreActive = hidden.some(item => item.key === activeKey);
  const moreCount = hidden.reduce((sum, item) => sum + (counts[item.key] ?? 0), 0);

  return (
    <div ref={barRef} className="app-shell__bottom">
      {open && (
        <nav id="app-shell-more" className="app-shell__more" aria-label="Más secciones">
          {hidden.map(item => (
            <NavLinkItem key={item.key} item={item} activeKey={activeKey} count={counts[item.key]} label={item.label} />
          ))}
        </nav>
      )}
      <PillNav className="app-shell__tabbar" aria-label="Navegación principal">
        {visible.map(item => (
          <NavLinkItem
            key={item.key}
            item={item}
            activeKey={activeKey}
            count={counts[item.key]}
            label={item.short ?? item.label}
          />
        ))}
        {overflow && (
          <button
            ref={moreRef}
            type="button"
            className={moreActive ? "app-shell__nav-item active" : "app-shell__nav-item"}
            aria-expanded={open}
            aria-controls="app-shell-more"
            onClick={() => setOpenAt(open ? null : pathname)}
          >
            <Icon name="more" size={20} />
            <span className="app-shell__nav-label">Más</span>
            {moreCount ? <span className="app-shell__count">{moreCount}</span> : null}
          </button>
        )}
      </PillNav>
    </div>
  );
}

export function AppShell({ counts, layout, children = <Outlet /> }: AppShellProps) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { pathname } = useLocation();
  const isPhone = useMediaQuery("(max-width: 480px)");
  // The previews pass their own counts
  const liveCounts = useNavCounts(user, counts === undefined);
  const mobile = layout ? layout === "mobile" : isPhone;

  if (!user) return <Navigate to="/login" replace />;

  const nav = NAV_BY_ROLE[user.role];
  const shownCounts = counts ?? liveCounts;
  const activeKey = activeNavKey(nav, pathname);

  const brand = (
    <div className="app-shell__brand">
      <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" width={28} height={28} />
      <span>Astarship</span>
    </div>
  );

  const themeButton = (
    <Button
      variant="ghost"
      size="sm"
      icon={theme === "dark" ? "sun" : "moon"}
      aria-label={theme === "dark" ? "Usar tema claro" : "Usar tema oscuro"}
      onClick={toggleTheme}
    />
  );

  const logoutButton = (
    <Button variant="ghost" size="sm" icon="logout" aria-label="Cerrar sesión" onClick={logout} />
  );

  const avatar = <span className="app-shell__avatar" aria-hidden="true">{initials(user.name)}</span>;

  // Without a hash in the URL: focus moves to <main> and the page scrolls there
  const skipLink = (
    <a
      className="app-shell__skip"
      href="#main"
      onClick={event => {
        event.preventDefault();
        document.getElementById("main")?.focus();
      }}
    >
      Saltar al contenido
    </a>
  );

  const main = (
    <main id="main" className="app-shell__main" tabIndex={-1}>
      {children}
    </main>
  );

  const navigation = mobile ? (
    <TabBar nav={nav} activeKey={activeKey} counts={shownCounts} pathname={pathname} />
  ) : (
    <PillNav className="app-shell__nav" aria-label="Navegación principal">
      {nav.map(item => (
        <NavLinkItem key={item.key} item={item} activeKey={activeKey} count={shownCounts[item.key]} label={item.label} />
      ))}
    </PillNav>
  );

  if (mobile) {
    return (
      <div className="app-shell app-shell--mobile">
        {skipLink}
        <header className="app-shell__topbar">
          {brand}
          <div className="app-shell__topbar-end">
            {themeButton}
            {logoutButton}
            {avatar}
          </div>
        </header>
        {main}
        {navigation}
      </div>
    );
  }

  return (
    <div className="app-shell">
      {skipLink}
      <aside className="app-shell__sidebar">
        {brand}
        {navigation}
        <div className="app-shell__user">
          {avatar}
          <div className="app-shell__user-text">
            <div className="app-shell__user-name">{user.name}</div>
            <div className="app-shell__user-role">{ROLE_LABEL[user.role]}</div>
          </div>
          {themeButton}
          {logoutButton}
        </div>
      </aside>
      {main}
    </div>
  );
}
