"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  ExternalLink,
  FileText,
  IndianRupee,
  Info,
  Loader2,
  AlertCircle,
  XCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { AnchorButton } from "@/components/ui/link-button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
import {
  getEligibleScholarships,
  getScholarship,
  createRun,
  listProfiles,
} from "@/lib/api";
import type { EligibilityResult, Profile, Scholarship } from "@/lib/types";
import { toast } from "sonner";

function formatIncome(n: number) {
  if (n >= 100000) return `₹${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)} lakh`;
  return `₹${n.toLocaleString("en-IN")}`;
}

export function ScholarshipDetailPage({
  scholarshipId,
}: {
  scholarshipId: string;
}) {
  const router = useRouter();
  const [scholarship, setScholarship] = useState<Scholarship | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [eligibility, setEligibility] = useState<EligibilityResult | null>(null);
  const [selectedProfile, setSelectedProfile] = useState("");
  const [loading, setLoading] = useState(true);
  const [checkingElig, setCheckingElig] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getScholarship(scholarshipId), listProfiles()])
      .then(([s, p]) => {
        setScholarship(s);
        setProfiles(p);
        if (p.length > 0) setSelectedProfile(p[0].id);
      })
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, [scholarshipId]);

  async function handleCheckEligibility() {
    if (!selectedProfile) return;
    setCheckingElig(true);
    try {
      const results = await getEligibleScholarships(selectedProfile);
      const mine = results.find((r) => r.scholarship.id === scholarshipId);
      if (mine) {
        setEligibility(mine);
        toast.success(mine.eligible ? "You are eligible!" : "Not eligible for this scholarship.");
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setCheckingElig(false);
    }
  }

  async function startApplication() {
    if (!selectedProfile) { toast.error("Select a profile first."); return; }
    setStarting(true);
    try {
      const run = await createRun(selectedProfile, scholarshipId);
      toast.success("Application started!");
      router.push(`/runs/${run.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setStarting(false);
    }
  }

  if (loading) return <Skeleton className="h-80 w-full max-w-2xl mx-auto" />;
  if (error) return (
    <div className="flex items-center gap-2 text-destructive mx-auto max-w-2xl">
      <AlertCircle className="h-4 w-4" /> {error}
    </div>
  );
  if (!scholarship) return null;

  const portalUrl = scholarship.application_url ?? scholarship.website_url ?? scholarship.url ?? null;

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <Button variant="ghost" size="sm" onClick={() => router.back()}>
        <ArrowLeft className="mr-2 h-4 w-4" /> Back
      </Button>

      {/* Main card */}
      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-3 flex-wrap">
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <CardTitle className="text-xl">{scholarship.name}</CardTitle>
                {scholarship.is_demo && (
                  <Badge variant="outline" className="text-xs">DEMO</Badge>
                )}
              </div>
              {scholarship.provider && (
                <p className="text-muted-foreground text-sm mt-1">{scholarship.provider}</p>
              )}
            </div>
            {portalUrl && (
              <AnchorButton
                href={portalUrl}
                target="_blank"
                rel="noopener noreferrer"
                variant="outline"
                size="sm"
                className="shrink-0"
              >
                <ExternalLink className="mr-2 h-4 w-4" /> Visit Portal
              </AnchorButton>
            )}
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {/* Key facts */}
          <div className="flex flex-wrap gap-3">
            {scholarship.amount && (
              <Badge variant="secondary" className="gap-1">
                <IndianRupee className="h-3 w-3" /> {scholarship.amount}
                {scholarship.is_recurring && " (recurring)"}
              </Badge>
            )}
            {scholarship.deadline && (
              <Badge variant="outline" className="gap-1">
                <CalendarDays className="h-3 w-3" /> {scholarship.deadline}
              </Badge>
            )}
          </div>

          {scholarship.description && (
            <p className="text-sm text-muted-foreground leading-relaxed">
              {scholarship.description}
            </p>
          )}

          <Separator />

          {/* Eligibility criteria table */}
          <div>
            <p className="text-sm font-medium mb-2">Eligibility criteria</p>
            <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1.5 text-sm">
              {scholarship.min_education_level && (
                <>
                  <dt className="text-muted-foreground">Education level</dt>
                  <dd className="uppercase font-medium">{scholarship.min_education_level}+</dd>
                </>
              )}
              {scholarship.eligible_education_levels.length > 0 && (
                <>
                  <dt className="text-muted-foreground">Eligible levels</dt>
                  <dd>{scholarship.eligible_education_levels.map(s => s.toUpperCase()).join(", ")}</dd>
                </>
              )}
              {scholarship.eligible_courses.length > 0 && (
                <>
                  <dt className="text-muted-foreground">Eligible courses</dt>
                  <dd>{scholarship.eligible_courses.join(", ")}</dd>
                </>
              )}
              {scholarship.eligible_branches.length > 0 && (
                <>
                  <dt className="text-muted-foreground">Eligible branches</dt>
                  <dd>{scholarship.eligible_branches.join(", ")}</dd>
                </>
              )}
              {scholarship.min_percentage != null && (
                <>
                  <dt className="text-muted-foreground">Min percentage</dt>
                  <dd>{scholarship.min_percentage}%</dd>
                </>
              )}
              {scholarship.min_cgpa != null && (
                <>
                  <dt className="text-muted-foreground">Min CGPA</dt>
                  <dd>{scholarship.min_cgpa} / 10</dd>
                </>
              )}
              {scholarship.min_twelfth_percentage != null && (
                <>
                  <dt className="text-muted-foreground">Min 12th %</dt>
                  <dd>{scholarship.min_twelfth_percentage}%</dd>
                </>
              )}
              {scholarship.max_annual_income != null && (
                <>
                  <dt className="text-muted-foreground">Max family income</dt>
                  <dd>{formatIncome(scholarship.max_annual_income)}/year</dd>
                </>
              )}
              {scholarship.eligible_categories.length > 0 && (
                <>
                  <dt className="text-muted-foreground">Category</dt>
                  <dd className="flex flex-wrap gap-1">
                    {scholarship.eligible_categories.map((c) => (
                      <Badge key={c} variant="secondary" className="text-xs uppercase">{c}</Badge>
                    ))}
                  </dd>
                </>
              )}
              {scholarship.eligible_genders.length > 0 && (
                <>
                  <dt className="text-muted-foreground">Gender</dt>
                  <dd className="capitalize">{scholarship.eligible_genders.join(", ")} only</dd>
                </>
              )}
              {scholarship.eligible_states.length > 0 && (
                <>
                  <dt className="text-muted-foreground">States</dt>
                  <dd>{scholarship.eligible_states.join(", ")}</dd>
                </>
              )}
              {scholarship.eligible_nationality && (
                <>
                  <dt className="text-muted-foreground">Nationality</dt>
                  <dd>{scholarship.eligible_nationality}</dd>
                </>
              )}
              {scholarship.for_differently_abled && (
                <>
                  <dt className="text-muted-foreground">Special category</dt>
                  <dd>Differently-abled students only</dd>
                </>
              )}
            </dl>
          </div>

          {/* Required documents */}
          {scholarship.required_documents.length > 0 && (
            <>
              <Separator />
              <div>
                <p className="text-sm font-medium mb-1.5 flex items-center gap-1.5">
                  <FileText className="h-4 w-4" /> Required documents
                </p>
                <ul className="text-sm text-muted-foreground list-disc list-inside space-y-0.5">
                  {scholarship.required_documents.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              </div>
            </>
          )}

          {/* Additional rules */}
          {scholarship.additional_rules && (
            <>
              <Separator />
              <div>
                <p className="text-sm font-medium mb-1 flex items-center gap-1.5">
                  <Info className="h-4 w-4" /> Additional rules
                </p>
                <p className="text-sm text-muted-foreground">{scholarship.additional_rules}</p>
              </div>
            </>
          )}

          {scholarship.source_url && (
            <p className="text-xs text-muted-foreground">
              Source:{" "}
              <a href={scholarship.source_url} target="_blank" rel="noopener noreferrer"
                 className="underline hover:text-foreground">
                {scholarship.source_url}
              </a>
            </p>
          )}
        </CardContent>
      </Card>

      {/* Eligibility check card */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Check your eligibility</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {profiles.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              <a href="/profile" className="underline text-primary">Create a profile</a> to check eligibility.
            </p>
          ) : (
            <div className="flex gap-2 items-center flex-wrap">
              <Select value={selectedProfile} onValueChange={(v) => { if (v) setSelectedProfile(v); }}>
                <SelectTrigger className="w-52">
                  <SelectValue placeholder="Select profile" />
                </SelectTrigger>
                <SelectContent>
                  {profiles.map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.full_name ?? "Unnamed"}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                variant="outline"
                onClick={handleCheckEligibility}
                disabled={checkingElig}
              >
                {checkingElig && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Check eligibility
              </Button>
            </div>
          )}

          {/* Eligibility result */}
          {eligibility && (
            <div className="space-y-3 pt-1">
              <div className="flex items-center gap-2">
                {eligibility.eligible ? (
                  <Badge className="bg-green-500/15 text-green-700 dark:text-green-300 border-green-500/30 gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Eligible —{" "}
                    {Math.round(eligibility.match_score * 100)}% match
                  </Badge>
                ) : (
                  <Badge variant="destructive" className="bg-destructive/10 text-destructive border-destructive/30 gap-1">
                    <XCircle className="h-3.5 w-3.5" /> Not eligible
                  </Badge>
                )}
              </div>

              {eligibility.matched_criteria.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-green-600 dark:text-green-400 uppercase tracking-wide mb-1">
                    Criteria met
                  </p>
                  <ul className="space-y-0.5 text-sm text-muted-foreground">
                    {eligibility.matched_criteria.map((c, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5 text-green-500" />
                        {c.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {eligibility.failed_criteria.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-destructive uppercase tracking-wide mb-1">
                    Not met
                  </p>
                  <ul className="space-y-0.5 text-sm text-muted-foreground">
                    {eligibility.failed_criteria.map((c, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <XCircle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-destructive" />
                        {c.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {eligibility.missing_information.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-amber-600 dark:text-amber-400 uppercase tracking-wide mb-1">
                    Missing profile info
                  </p>
                  <ul className="space-y-0.5 text-sm text-muted-foreground">
                    {eligibility.missing_information.map((m, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-500" />
                        <span>
                          Add <code className="text-xs bg-muted px-1 rounded">{m.field}</code>{" "}
                          to your profile — {m.criterion}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <Separator />

          {/* Start application */}
          <div className="space-y-2">
            <p className="text-sm font-medium">Start application</p>
            <div className="flex items-center gap-3 flex-wrap">
              <Button onClick={startApplication} disabled={starting}>
                {starting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Start Application
              </Button>
              <p className="text-xs text-muted-foreground">
                The agent will open the portal and guide you through the form.
                You approve before anything is submitted.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
