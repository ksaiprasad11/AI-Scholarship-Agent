import {
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  IndianRupee,
  Info,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Button } from "@/components/ui/button";
import { LinkButton, AnchorButton } from "@/components/ui/link-button";
import type { EligibilityResult, Scholarship } from "@/lib/types";
import { cn } from "@/lib/utils";

// ─── Helpers ──────────────────────────────────────────────────────────────────

function scoreColor(score: number): string {
  if (score >= 0.8) return "text-green-600 dark:text-green-400";
  if (score >= 0.5) return "text-amber-600 dark:text-amber-400";
  return "text-muted-foreground";
}

function scoreBg(score: number, eligible: boolean): string {
  if (!eligible) return "border-destructive/30 bg-destructive/5";
  if (score >= 0.8) return "border-green-500/30 bg-green-500/5";
  if (score >= 0.5) return "border-amber-400/30 bg-amber-50/50 dark:bg-amber-900/10";
  return "";
}

function formatIncome(n: number): string {
  if (n >= 100000) return `₹${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)} lakh`;
  return `₹${n.toLocaleString("en-IN")}`;
}

// ─── Eligibility breakdown panel ─────────────────────────────────────────────

interface BreakdownProps {
  result: EligibilityResult;
}

function EligibilityBreakdown({ result }: BreakdownProps) {
  return (
    <div className="space-y-2 text-sm">
      {result.matched_criteria.length > 0 && (
        <div>
          <p className="text-xs font-medium text-green-600 dark:text-green-400 mb-1 uppercase tracking-wide">
            Criteria met ({result.matched_criteria.length})
          </p>
          <ul className="space-y-0.5">
            {result.matched_criteria.map((c, i) => (
              <li key={i} className="flex items-start gap-1.5 text-muted-foreground">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5 text-green-500" />
                <span>{c.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.failed_criteria.length > 0 && (
        <div>
          <p className="text-xs font-medium text-destructive mb-1 uppercase tracking-wide">
            Not met ({result.failed_criteria.length})
          </p>
          <ul className="space-y-0.5">
            {result.failed_criteria.map((c, i) => (
              <li key={i} className="flex items-start gap-1.5 text-muted-foreground">
                <XCircle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-destructive" />
                <span>{c.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.missing_information.length > 0 && (
        <div>
          <p className="text-xs font-medium text-amber-600 dark:text-amber-400 mb-1 uppercase tracking-wide">
            Missing profile info ({result.missing_information.length})
          </p>
          <ul className="space-y-0.5">
            {result.missing_information.map((m, i) => (
              <li key={i} className="flex items-start gap-1.5 text-muted-foreground">
                <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-500" />
                <span>
                  <code className="text-xs bg-muted px-1 rounded">{m.field}</code>
                  {" — "}{m.criterion}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

// ─── Main card ────────────────────────────────────────────────────────────────

interface Props {
  scholarship: Scholarship;
  result?: EligibilityResult;
}

export function ScholarshipCard({ scholarship: s, result }: Props) {
  const [expanded, setExpanded] = useState(false);
  const score = result ? Math.round(result.match_score * 100) : null;
  const eligible = result?.eligible;

  const portalUrl = s.application_url ?? s.website_url ?? s.url ?? null;

  return (
    <Card
      className={cn(
        "transition-colors",
        result ? scoreBg(result.match_score, result.eligible) : "hover:border-primary/30"
      )}
    >
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <CardTitle className="text-base leading-snug">{s.name}</CardTitle>
              {s.is_demo && (
                <Badge variant="outline" className="text-[10px] px-1.5 py-0 shrink-0">
                  DEMO
                </Badge>
              )}
            </div>
            {s.provider && (
              <p className="text-sm text-muted-foreground mt-0.5">{s.provider}</p>
            )}
          </div>

          {/* Score / eligibility badge */}
          <div className="flex items-center gap-2 shrink-0">
            {score !== null && (
              <span className={cn("text-sm font-semibold tabular-nums", scoreColor(result!.match_score))}>
                {score}%
              </span>
            )}
            {eligible === true && (
              <Badge className="bg-green-500/15 text-green-700 dark:text-green-300 border-green-500/30">
                <CheckCircle2 className="h-3 w-3 mr-1" /> Eligible
              </Badge>
            )}
            {eligible === false && (
              <Badge variant="destructive" className="bg-destructive/10 text-destructive border-destructive/30">
                <XCircle className="h-3 w-3 mr-1" /> Not eligible
              </Badge>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Key details row */}
        <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-muted-foreground">
          {s.amount && (
            <span className="flex items-center gap-1">
              <IndianRupee className="h-3.5 w-3.5" />
              {s.amount}
              {s.is_recurring && <span className="text-xs">(recurring)</span>}
            </span>
          )}
          {s.deadline && (
            <span className="flex items-center gap-1">
              <CalendarDays className="h-3.5 w-3.5" />
              Deadline: {s.deadline}
            </span>
          )}
          {s.max_annual_income != null && (
            <span className="flex items-center gap-1">
              <IndianRupee className="h-3.5 w-3.5" />
              Income ≤ {formatIncome(s.max_annual_income)}
            </span>
          )}
        </div>

        {/* Eligibility tag chips */}
        <div className="flex flex-wrap gap-1.5">
          {s.eligible_categories.map((c) => (
            <Badge key={c} variant="secondary" className="text-xs uppercase">{c}</Badge>
          ))}
          {s.eligible_genders.map((g) => (
            <Badge key={g} variant="secondary" className="text-xs capitalize">{g} only</Badge>
          ))}
          {s.eligible_states.length > 0 && (
            <Badge variant="outline" className="text-xs">
              {s.eligible_states.length === 1 ? s.eligible_states[0] : `${s.eligible_states.length} states`}
            </Badge>
          )}
          {s.min_percentage != null && (
            <Badge variant="outline" className="text-xs">Min {s.min_percentage}%</Badge>
          )}
          {s.min_cgpa != null && (
            <Badge variant="outline" className="text-xs">Min CGPA {s.min_cgpa}</Badge>
          )}
          {s.for_differently_abled && (
            <Badge variant="outline" className="text-xs">Differently-abled</Badge>
          )}
          {s.min_education_level && (
            <Badge variant="outline" className="text-xs uppercase">{s.min_education_level}+</Badge>
          )}
        </div>

        {/* Description */}
        {s.description && !expanded && (
          <p className="text-sm text-muted-foreground line-clamp-2">{s.description}</p>
        )}

        {/* Expanded: eligibility breakdown + full description + documents */}
        {expanded && (
          <div className="space-y-3 pt-1">
            {s.description && (
              <p className="text-sm text-muted-foreground">{s.description}</p>
            )}

            {result && (
              <>
                <Separator />
                <EligibilityBreakdown result={result} />
              </>
            )}

            {s.required_documents.length > 0 && (
              <>
                <Separator />
                <div>
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1.5 flex items-center gap-1">
                    <FileText className="h-3.5 w-3.5" /> Required documents
                  </p>
                  <ul className="text-sm text-muted-foreground list-disc list-inside space-y-0.5">
                    {s.required_documents.map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </div>
              </>
            )}

            {s.additional_rules && (
              <>
                <Separator />
                <div>
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1">
                    Additional rules
                  </p>
                  <p className="text-sm text-muted-foreground">{s.additional_rules}</p>
                </div>
              </>
            )}
          </div>
        )}

        {/* Actions row */}
        <div className="flex items-center gap-2 pt-1 flex-wrap">
          <LinkButton href={`/scholarships/${s.id}`} size="sm">
            View &amp; Apply
          </LinkButton>
          {portalUrl && (
            <AnchorButton
              href={portalUrl}
              target="_blank"
              rel="noopener noreferrer"
              size="sm"
              variant="ghost"
            >
              <ExternalLink className="h-3.5 w-3.5 mr-1" /> Portal
            </AnchorButton>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setExpanded((v) => !v)}
            className="ml-auto text-muted-foreground"
          >
            {expanded ? (
              <><ChevronUp className="h-4 w-4 mr-1" />Less</>
            ) : (
              <><ChevronDown className="h-4 w-4 mr-1" />Details{result ? " & eligibility" : ""}</>
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
