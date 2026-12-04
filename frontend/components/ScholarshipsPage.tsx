"use client";

import { useEffect, useState, useMemo } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Filter,
  Loader2,
  RotateCcw,
  Search,
  SlidersHorizontal,
  UserCheck,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ScholarshipCard } from "@/components/ScholarshipCard";
import {
  getEligibleScholarships,
  listProfiles,
  listScholarships,
} from "@/lib/api";
import type {
  EligibilityResult,
  Profile,
  Scholarship,
} from "@/lib/types";
import { toast } from "sonner";

// ─── Constants ────────────────────────────────────────────────────────────────

const CATEGORY_OPTIONS = [
  { value: "sc", label: "SC" },
  { value: "st", label: "ST" },
  { value: "obc", label: "OBC" },
  { value: "obc_ncl", label: "OBC-NCL" },
  { value: "ews", label: "EWS" },
  { value: "general", label: "General" },
  { value: "minority", label: "Minority" },
];

const EDU_OPTIONS = [
  { value: "10th", label: "10th" },
  { value: "12th", label: "12th" },
  { value: "diploma", label: "Diploma" },
  { value: "ug", label: "UG" },
  { value: "pg", label: "PG" },
  { value: "phd", label: "PhD" },
];

const SORT_OPTIONS = [
  { value: "deadline_asc", label: "Deadline (earliest)" },
  { value: "score_desc", label: "Match score (highest)" },
  { value: "amount_desc", label: "Amount (highest)" },
  { value: "name_asc", label: "Name (A–Z)" },
];

// ─── Helpers ──────────────────────────────────────────────────────────────────

type DisplayItem =
  | { type: "plain"; scholarship: Scholarship }
  | { type: "eligible"; result: EligibilityResult };

function getScholarship(item: DisplayItem): Scholarship {
  return item.type === "plain" ? item.scholarship : item.result.scholarship;
}

function getScore(item: DisplayItem): number {
  return item.type === "eligible" ? item.result.match_score : 0;
}

function sortItems(items: DisplayItem[], sort: string): DisplayItem[] {
  return [...items].sort((a, b) => {
    const sa = getScholarship(a);
    const sb = getScholarship(b);
    if (sort === "deadline_asc") {
      const da = sa.deadline ?? "9999";
      const db = sb.deadline ?? "9999";
      return da < db ? -1 : da > db ? 1 : 0;
    }
    if (sort === "score_desc") {
      // eligible first, then by score
      if (a.type === "eligible" && b.type === "eligible") {
        const aElig = a.result.eligible ? 1 : 0;
        const bElig = b.result.eligible ? 1 : 0;
        if (aElig !== bElig) return bElig - aElig;
        return getScore(b) - getScore(a);
      }
      return 0;
    }
    if (sort === "amount_desc") {
      return (sb.amount_value ?? 0) - (sa.amount_value ?? 0);
    }
    if (sort === "name_asc") {
      return sa.name.localeCompare(sb.name);
    }
    return 0;
  });
}

// ─── Component ────────────────────────────────────────────────────────────────

export function ScholarshipsPage() {
  // Data
  const [scholarships, setScholarships] = useState<Scholarship[]>([]);
  const [eligibilityResults, setEligibilityResults] = useState<EligibilityResult[]>([]);
  const [profiles, setProfiles] = useState<Profile[]>([]);

  // UI state
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedProfile, setSelectedProfile] = useState("");
  const [mode, setMode] = useState<"browse" | "eligible">("browse");

  // Filters
  const [search, setSearch] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterEdu, setFilterEdu] = useState("");
  const [filterEligibleOnly, setFilterEligibleOnly] = useState(false);
  const [sort, setSort] = useState("deadline_asc");
  const [showFilters, setShowFilters] = useState(false);

  // ── Load initial data ────────────────────────────────────────────────────
  useEffect(() => {
    Promise.all([listScholarships(), listProfiles()])
      .then(([s, p]) => {
        setScholarships(s);
        setProfiles(p);
        // Auto-select the single profile if it exists
        if (p.length > 0) setSelectedProfile(p[0].id);
      })
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, []);

  // ── Check eligibility ────────────────────────────────────────────────────
  async function handleCheckEligibility() {
    if (!selectedProfile) {
      toast.error("Create a profile first to check eligibility.");
      return;
    }
    setChecking(true);
    try {
      const results = await getEligibleScholarships(selectedProfile);
      setEligibilityResults(results);
      setMode("eligible");
      setSort("score_desc");
      const eligible = results.filter((r) => r.eligible).length;
      toast.success(`${eligible} eligible scholarship${eligible !== 1 ? "s" : ""} found.`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setChecking(false);
    }
  }

  function handleClearEligibility() {
    setEligibilityResults([]);
    setMode("browse");
    setSort("deadline_asc");
    setFilterEligibleOnly(false);
  }

  // ── Build display items ──────────────────────────────────────────────────
  const displayItems: DisplayItem[] = useMemo(() => {
    if (mode === "eligible" && eligibilityResults.length > 0) {
      return eligibilityResults.map((r) => ({ type: "eligible" as const, result: r }));
    }
    return scholarships.map((s) => ({ type: "plain" as const, scholarship: s }));
  }, [mode, eligibilityResults, scholarships]);

  // ── Apply filters ────────────────────────────────────────────────────────
  const filtered = useMemo(() => {
    let items = displayItems;

    if (search) {
      const q = search.toLowerCase();
      items = items.filter((item) => {
        const s = getScholarship(item);
        return (
          s.name.toLowerCase().includes(q) ||
          (s.provider ?? "").toLowerCase().includes(q) ||
          (s.description ?? "").toLowerCase().includes(q)
        );
      });
    }

    if (filterCategory) {
      items = items.filter((item) => {
        const s = getScholarship(item);
        return (
          s.eligible_categories.length === 0 ||
          s.eligible_categories.includes(filterCategory)
        );
      });
    }

    if (filterEdu) {
      items = items.filter((item) => {
        const s = getScholarship(item);
        return (
          !s.min_education_level ||
          s.eligible_education_levels.length === 0 ||
          s.eligible_education_levels.includes(filterEdu)
        );
      });
    }

    if (filterEligibleOnly && mode === "eligible") {
      items = items.filter(
        (item) => item.type === "eligible" && item.result.eligible
      );
    }

    return sortItems(items, sort);
  }, [displayItems, search, filterCategory, filterEdu, filterEligibleOnly, sort, mode]);

  // ── Summary counts ───────────────────────────────────────────────────────
  const eligibleCount = eligibilityResults.filter((r) => r.eligible).length;
  const activeFilters =
    (search ? 1 : 0) +
    (filterCategory ? 1 : 0) +
    (filterEdu ? 1 : 0) +
    (filterEligibleOnly ? 1 : 0);

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Scholarships</h1>
          {mode === "eligible" && (
            <p className="text-sm text-muted-foreground mt-0.5">
              {eligibleCount} eligible · {eligibilityResults.length} total evaluated
            </p>
          )}
        </div>
        {mode === "eligible" && (
          <Badge className="bg-green-500/15 text-green-700 dark:text-green-300 border-green-500/30">
            <CheckCircle2 className="h-3 w-3 mr-1" />
            {eligibleCount} eligible
          </Badge>
        )}
      </div>

      {/* Eligibility check bar */}
      <div className="rounded-lg border border-border bg-card p-4 space-y-3">
        <p className="text-sm font-medium flex items-center gap-2">
          <UserCheck className="h-4 w-4 text-primary" />
          Check eligibility against your profile
        </p>
        <div className="flex gap-2 flex-wrap items-center">
          {profiles.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No profile found.{" "}
              <a href="/profile" className="underline text-primary">Create one first.</a>
            </p>
          ) : (
            <Button
              onClick={handleCheckEligibility}
              disabled={checking || !selectedProfile}
            >
              {checking ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Search className="mr-2 h-4 w-4" />
              )}
              Check Eligibility
            </Button>
          )}
        </div>
      </div>

      {/* Search + filter toolbar */}
      <div className="space-y-2">
        <div className="flex gap-2 items-center">
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search scholarships…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-8"
            />
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowFilters((v) => !v)}
            className="gap-1.5"
          >
            <Filter className="h-4 w-4" />
            Filters
            {activeFilters > 0 && (
              <Badge className="h-4 w-4 p-0 flex items-center justify-center text-[10px] rounded-full">
                {activeFilters}
              </Badge>
            )}
          </Button>
          <Select value={sort} onValueChange={(v) => { if (v) setSort(v); }}>
            <SelectTrigger className="w-44">
              <SlidersHorizontal className="h-3.5 w-3.5 mr-1.5 text-muted-foreground" />
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SORT_OPTIONS.map((o) => (
                <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {showFilters && (
          <div className="flex gap-2 flex-wrap items-center p-3 rounded-md border border-border bg-muted/30">
            <Select
              value={filterCategory}
              onValueChange={(v) => setFilterCategory((!v || v === "__all__") ? "" : v)}
            >
              <SelectTrigger className="w-36">
                <SelectValue placeholder="Category" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="__all__">All categories</SelectItem>
                {CATEGORY_OPTIONS.map((o) => (
                  <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              value={filterEdu}
              onValueChange={(v) => setFilterEdu((!v || v === "__all__") ? "" : v)}
            >
              <SelectTrigger className="w-36">
                <SelectValue placeholder="Education" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="__all__">All levels</SelectItem>
                {EDU_OPTIONS.map((o) => (
                  <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>

            {mode === "eligible" && (
              <Button
                variant={filterEligibleOnly ? "default" : "outline"}
                size="sm"
                onClick={() => setFilterEligibleOnly((v) => !v)}
              >
                <CheckCircle2 className="h-3.5 w-3.5 mr-1.5" />
                Eligible only
              </Button>
            )}

            {activeFilters > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setFilterCategory("");
                  setFilterEdu("");
                  setFilterEligibleOnly(false);
                  setSearch("");
                }}
              >
                Clear all
              </Button>
            )}
          </div>
        )}
      </div>

      <Separator />

      {/* Results count */}
      <p className="text-xs text-muted-foreground">
        Showing {filtered.length} of {displayItems.length} scholarship
        {displayItems.length !== 1 ? "s" : ""}
        {activeFilters > 0 ? " (filtered)" : ""}
      </p>

      {/* Loading skeletons */}
      {loading && (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <Skeleton key={n} className="h-40 w-full rounded-lg" />
          ))}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-destructive text-sm">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && filtered.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <Search className="h-8 w-8 mx-auto mb-3 opacity-40" />
          <p>No scholarships match your filters.</p>
          {activeFilters > 0 && (
            <Button
              variant="link"
              size="sm"
              className="mt-2"
              onClick={() => {
                setSearch(""); setFilterCategory(""); setFilterEdu("");
                setFilterEligibleOnly(false);
              }}
            >
              Clear filters
            </Button>
          )}
        </div>
      )}

      {/* Cards */}
      {!loading && !error && filtered.length > 0 && (
        <div className="space-y-4">
          {filtered.map((item) => {
            const s = getScholarship(item);
            const result = item.type === "eligible" ? item.result : undefined;
            return (
              <ScholarshipCard key={s.id} scholarship={s} result={result} />
            );
          })}
        </div>
      )}
    </div>
  );
}
