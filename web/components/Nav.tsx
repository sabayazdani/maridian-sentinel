"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/demo", label: "Demo" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/specs", label: "Specs" },
];

export function Nav() {
  const pathname = usePathname();

  return (
    <header className="border-b border-line">
      <div className="max-w-[920px] mx-auto px-14 h-12 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-accent" aria-hidden />
          <span className="font-display text-base leading-none">
            FGF <em className="text-accent">Sentinel</em>
          </span>
        </Link>

        <nav
          aria-label="Primary"
          className="flex items-center gap-6 font-mono text-xs uppercase tracking-[0.14em]"
        >
          {links.map((link) => {
            const active =
              pathname === link.href ||
              pathname?.startsWith(`${link.href}/`) === true;
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={
                  active
                    ? "text-ink"
                    : "text-muted hover:text-ink transition-colors"
                }
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
