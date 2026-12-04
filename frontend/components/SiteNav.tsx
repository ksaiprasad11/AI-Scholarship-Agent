"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  GraduationCap,
  LayoutDashboard,
  Search,
  User,
  Workflow,
  Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/profile", label: "Profile", icon: User },
  { href: "/scholarships", label: "Scholarships", icon: Search },
  { href: "/agent", label: "Agent", icon: Zap },
  { href: "/workflows", label: "Workflows", icon: Workflow },
];

export function SiteNav() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-56 shrink-0 border-r border-border bg-card md:flex flex-col">
      {/* Logo */}
      <div className="flex h-16 items-center gap-2 px-4 border-b border-border">
        <GraduationCap className="h-6 w-6 text-primary" />
        <span className="font-semibold text-sm leading-tight">
          AI Scholarship
          <br />
          <span className="text-muted-foreground font-normal">Agent</span>
        </span>
      </div>

      {/* Nav links */}
      <nav className="flex flex-col gap-1 p-3 flex-1">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active =
            href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-primary text-primary-foreground font-medium"
                  : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="p-3 border-t border-border">
        <p className="text-xs text-muted-foreground text-center">MVP v0.1.0</p>
      </div>
    </aside>
  );
}
