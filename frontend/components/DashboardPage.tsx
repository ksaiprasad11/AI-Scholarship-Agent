"use client";

import { useEffect, useState } from "react";
import {
  GraduationCap,
  Search,
  User,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { LinkButton } from "@/components/ui/link-button";
import { listProfiles, listScholarships } from "@/lib/api";
import type { Profile, Scholarship } from "@/lib/types";

export function DashboardPage() {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [scholarships, setScholarships] = useState<Scholarship[]>([]);
  const [dataLoading, setDataLoading] = useState(true);

  useEffect(() => {
    Promise.all([listProfiles(), listScholarships()])
      .then(([p, s]) => { setProfiles(p); setScholarships(s); })
      .catch(() => {}) // silently fail — dashboard is informational
      .finally(() => setDataLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <GraduationCap className="h-8 w-8 text-primary" />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Scholarship Agent</h1>
          <p className="text-muted-foreground text-sm">
            Self-learning browser agent for scholarship discovery and applications
          </p>
        </div>
      </div>

      <Separator />

      {/* Stats row */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-border bg-card p-4">
          <div>
            {dataLoading ? (
              <Skeleton className="h-8 w-16" />
            ) : (
              <p className="text-3xl font-bold">1</p>
            )}
            <p className="text-sm text-muted-foreground mt-1">Profile</p>
            <LinkButton href="/profile" variant="ghost" size="sm" className="mt-2 px-0 text-primary text-xs">
              <User className="h-3.5 w-3.5 mr-1" />
              Manage
            </LinkButton>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div>
            {dataLoading ? (
              <Skeleton className="h-8 w-16" />
            ) : (
              <p className="text-3xl font-bold">{scholarships.length}</p>
            )}
            <p className="text-sm text-muted-foreground mt-1">Scholarships</p>
            <LinkButton href="/scholarships" variant="ghost" size="sm" className="mt-2 px-0 text-primary text-xs">
              <Search className="h-3.5 w-3.5 mr-1" />
              Browse
            </LinkButton>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4 col-span-2 sm:col-span-1">
          <div>
            {dataLoading ? (
              <Skeleton className="h-8 w-16" />
            ) : (
              <p className="text-3xl font-bold">
                {scholarships.filter((s) => !s.is_demo).length}
              </p>
            )}
            <p className="text-sm text-muted-foreground mt-1">Verified</p>
            <LinkButton href="/scholarships?include_demo=false" variant="ghost" size="sm" className="mt-2 px-0 text-primary text-xs">
              View real ones
            </LinkButton>
          </div>
        </div>
      </div>

      {/* Quick-start guide */}
      <div className="rounded-lg border border-border bg-muted/40 p-4">
        <h2 className="font-semibold text-sm mb-3">How it works</h2>
        <ol className="space-y-2.5 text-sm text-muted-foreground">
          <li className="flex gap-3">
            <span className="rounded-full bg-primary text-primary-foreground h-5 w-5 flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">1</span>
            <span>
              <LinkButton href="/profile" variant="link" size="sm" className="px-0 h-auto font-medium text-foreground">
                Create a student profile
              </LinkButton>{" "}
              with your academic background, category, income, and documents.
            </span>
          </li>
          <li className="flex gap-3">
            <span className="rounded-full bg-primary text-primary-foreground h-5 w-5 flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">2</span>
            <span>
              <LinkButton href="/scholarships" variant="link" size="sm" className="px-0 h-auto font-medium text-foreground">
                Check eligibility
              </LinkButton>{" "}
              — instantly evaluate every scholarship against your profile.
            </span>
          </li>
          <li className="flex gap-3">
            <span className="rounded-full bg-primary text-primary-foreground h-5 w-5 flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">3</span>
            <span>
              Select a scholarship and click <strong className="text-foreground">Start Application</strong> — the agent opens the portal and pre-fills using your profile.
            </span>
          </li>
          <li className="flex gap-3">
            <span className="rounded-full bg-primary text-primary-foreground h-5 w-5 flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">4</span>
            <span>
              <strong className="text-foreground">Review and approve</strong> before submission. The agent never submits without your explicit confirmation.
            </span>
          </li>
        </ol>
      </div>


    </div>
  );
}
