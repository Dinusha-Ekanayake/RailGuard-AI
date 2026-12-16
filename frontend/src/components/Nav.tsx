"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export const PAGES = [
  { href: "/", label: "Operations overview" },
  { href: "/equipment", label: "Equipment monitoring" },
  { href: "/track", label: "Track intelligence" },
  { href: "/incidents", label: "Historical incidents" },
  { href: "/simulator", label: "Collision-risk simulator" },
  { href: "/alerts", label: "Alert investigation" },
  { href: "/models", label: "Model intelligence" },
] as const;

export function Nav() {
  const path = usePathname() ?? "/";
  return (
    <nav className="nav" aria-label="Main">
      <div className="brand">RailGuard AI</div>
      <ul>
        {PAGES.map((p) => {
          const active = p.href === "/" ? path === "/" : path.startsWith(p.href);
          return (
            <li key={p.href}>
              <Link href={p.href} aria-current={active ? "page" : undefined}>
                {p.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
