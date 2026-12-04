"use client";

import { useState } from "react";
import { Loader2, Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import { createProfile, updateProfile } from "@/lib/api";
import type {
  Profile,
  ProfileCreate,
  GenderType,
  CategoryType,
  EducationLevelType,
  DegreeType,
  CollegeType,
} from "@/lib/types";
import { toast } from "sonner";

export { Label };

// ─── Constants ────────────────────────────────────────────────────────────────

const INDIAN_STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
  "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
  "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
  "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
  "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
  "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu",
  "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
];

const GENDER_OPTIONS: { value: GenderType; label: string }[] = [
  { value: "male", label: "Male" },
  { value: "female", label: "Female" },
  { value: "other", label: "Other" },
  { value: "prefer_not_to_say", label: "Prefer not to say" },
];

const CATEGORY_OPTIONS: { value: CategoryType; label: string }[] = [
  { value: "general", label: "General" },
  { value: "obc", label: "OBC" },
  { value: "obc_ncl", label: "OBC (Non-Creamy Layer)" },
  { value: "sc", label: "SC (Scheduled Caste)" },
  { value: "st", label: "ST (Scheduled Tribe)" },
  { value: "ews", label: "EWS (Economically Weaker Section)" },
  { value: "minority", label: "Minority" },
  { value: "other", label: "Other" },
];

const EDUCATION_LEVEL_OPTIONS: { value: EducationLevelType; label: string }[] = [
  { value: "10th", label: "10th / SSC" },
  { value: "12th", label: "12th / HSC" },
  { value: "diploma", label: "Diploma" },
  { value: "ug", label: "Undergraduate (UG)" },
  { value: "pg", label: "Postgraduate (PG)" },
  { value: "phd", label: "PhD / Research" },
  { value: "other", label: "Other" },
];

const DEGREE_OPTIONS: { value: DegreeType; label: string }[] = [
  { value: "diploma", label: "Diploma" },
  { value: "bachelor", label: "Bachelor's" },
  { value: "master", label: "Master's" },
  { value: "phd", label: "PhD" },
  { value: "other", label: "Other" },
];

const COLLEGE_TYPE_OPTIONS: { value: CollegeType; label: string }[] = [
  { value: "government", label: "Government" },
  { value: "central", label: "Central Government" },
  { value: "aided", label: "Government-Aided" },
  { value: "private", label: "Private" },
  { value: "deemed", label: "Deemed University" },
  { value: "other", label: "Other" },
];

// ─── Client-side validation ───────────────────────────────────────────────────

interface FormErrors {
  [key: string]: string;
}

function validate(form: ProfileCreate): FormErrors {
  const errors: FormErrors = {};

  if (form.full_name && form.full_name.trim().length < 2) {
    errors.full_name = "Name must be at least 2 characters.";
  }
  if (form.dob) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(form.dob)) {
      errors.dob = "Date must be in YYYY-MM-DD format.";
    }
  }
  if (form.phone) {
    const digits = form.phone.replace(/[\s\-()+ ]/g, "");
    if (!/^\d{7,15}$/.test(digits)) {
      errors.phone = "Enter a valid mobile number (7-15 digits).";
    }
  }
  if (form.email && !form.email.includes("@")) {
    errors.email = "Enter a valid email address.";
  }
  if (form.percentage != null && (form.percentage < 0 || form.percentage > 100)) {
    errors.percentage = "Percentage must be between 0 and 100.";
  }
  if (form.cgpa != null && (form.cgpa < 0 || form.cgpa > 10)) {
    errors.cgpa = "CGPA must be between 0 and 10.";
  }
  if (form.gpa != null && (form.gpa < 0 || form.gpa > 4)) {
    errors.gpa = "GPA must be between 0 and 4.";
  }
  if (
    form.current_year != null &&
    form.total_years != null &&
    form.current_year > form.total_years
  ) {
    errors.current_year = "Current year cannot exceed total years.";
  }
  if (form.annual_income != null && form.annual_income < 0) {
    errors.annual_income = "Annual income cannot be negative.";
  }

  return errors;
}

// ─── Component ────────────────────────────────────────────────────────────────

interface Props {
  profile?: Profile;
  onSuccess: (profile: Profile) => void;
  onCancel: () => void;
}

const EMPTY_FORM: ProfileCreate = {
  full_name: null, dob: null, gender: null, nationality: null,
  domicile_state: null, state: null, district: null, phone: null, email: null,
  category: null, religion: null, is_differently_abled: null,
  education_level: null, college_name: null, college_type: null, university: null,
  course: null, branch: null, current_year: null, total_years: null,
  percentage: null, cgpa: null, gpa: null, twelfth_percentage: null, tenth_percentage: null,
  field: null, degree: null,
  annual_income: null,
  languages: null, activities: null, essays: null, financial: null,
};

function profileToForm(p: Profile): ProfileCreate {
  const { id: _id, created_at: _c, updated_at: _u, ...rest } = p;
  return rest;
}

export function ProfileForm({ profile, onSuccess, onCancel }: Props) {
  const isEdit = !!profile;
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<ProfileCreate>(
    profile ? profileToForm(profile) : EMPTY_FORM
  );
  const [errors, setErrors] = useState<FormErrors>({});

  // Text helpers for comma-separated array fields
  const [languagesText, setLanguagesText] = useState(
    profile?.languages?.join(", ") ?? ""
  );
  const [activitiesText, setActivitiesText] = useState(
    profile?.activities?.join(", ") ?? ""
  );

  function set<K extends keyof ProfileCreate>(key: K, value: ProfileCreate[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
    // Clear error for this field on change
    setErrors((prev) => { const e = { ...prev }; delete e[key]; return e; });
  }

  function numOrNull(s: string): number | null {
    return s === "" ? null : Number(s);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const payload: ProfileCreate = {
      ...form,
      languages: languagesText
        ? languagesText.split(",").map((s) => s.trim()).filter(Boolean)
        : null,
      activities: activitiesText
        ? activitiesText.split(",").map((s) => s.trim()).filter(Boolean)
        : null,
    };

    const clientErrors = validate(payload);
    if (Object.keys(clientErrors).length > 0) {
      setErrors(clientErrors);
      toast.error("Please fix the highlighted fields.");
      return;
    }

    setSaving(true);
    try {
      const result = isEdit
        ? await updateProfile(profile.id, payload)
        : await createProfile(payload);
      toast.success(isEdit ? "Profile updated." : "Profile created.");
      onSuccess(result);
    } catch (err) {
      const msg = (err as Error).message;
      // Try to parse FastAPI validation error details
      try {
        const parsed = JSON.parse(msg);
        if (Array.isArray(parsed)) {
          const fieldErrors: FormErrors = {};
          for (const item of parsed) {
            const loc = item.loc?.slice(1).join(".") ?? "unknown";
            fieldErrors[loc] = item.msg;
          }
          setErrors(fieldErrors);
        }
      } catch {
        // Not JSON — show as toast
      }
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  // ── Helpers ──────────────────────────────────────────────────────────────
  function FieldError({ field }: { field: string }) {
    return errors[field] ? (
      <p className="text-xs text-destructive mt-1">{errors[field]}</p>
    ) : null;
  }

  function OptionalBadge() {
    return (
      <Badge variant="outline" className="text-[10px] px-1 py-0 ml-1 font-normal">
        optional
      </Badge>
    );
  }

  function SectionHeader({ children }: { children: React.ReactNode }) {
    return (
      <h3 className="font-medium text-sm text-muted-foreground uppercase tracking-wide">
        {children}
      </h3>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle>{isEdit ? "Edit Profile" : "New Student Profile"}</CardTitle>
          <p className="text-sm text-muted-foreground flex items-center gap-1">
            <Info className="h-3.5 w-3.5 shrink-0" />
            Fields marked <Badge variant="outline" className="text-[10px] px-1 py-0 mx-1">optional</Badge>
            are never required. Only provide what you are comfortable sharing.
          </p>
        </CardHeader>

        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-8">

            {/* ── Personal Information ──────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Personal Information</SectionHeader>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">

                <div className="space-y-1.5">
                  <Label htmlFor="full_name">Full Name *</Label>
                  <Input
                    id="full_name"
                    value={form.full_name ?? ""}
                    onChange={(e) => set("full_name", e.target.value || null)}
                    placeholder="Rahul Kumar"
                    aria-invalid={!!errors.full_name}
                  />
                  <FieldError field="full_name" />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="dob">Date of Birth<OptionalBadge /></Label>
                  <Input
                    id="dob"
                    type="date"
                    value={form.dob ?? ""}
                    onChange={(e) => set("dob", e.target.value || null)}
                    aria-invalid={!!errors.dob}
                  />
                  <FieldError field="dob" />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="gender">Gender<OptionalBadge /></Label>
                  <Select
                    value={form.gender ?? ""}
                    onValueChange={(v) => set("gender", (v || null) as GenderType | null)}
                  >
                    <SelectTrigger id="gender">
                      <SelectValue placeholder="Select gender" />
                    </SelectTrigger>
                    <SelectContent>
                      {GENDER_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="phone">Mobile Number<OptionalBadge /></Label>
                  <Input
                    id="phone"
                    value={form.phone ?? ""}
                    onChange={(e) => set("phone", e.target.value || null)}
                    placeholder="9876543210"
                    aria-invalid={!!errors.phone}
                  />
                  <FieldError field="phone" />
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="email">Email Address<OptionalBadge /></Label>
                  <Input
                    id="email"
                    type="email"
                    value={form.email ?? ""}
                    onChange={(e) => set("email", e.target.value || null)}
                    placeholder="rahul@example.com"
                    aria-invalid={!!errors.email}
                  />
                  <FieldError field="email" />
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Location ─────────────────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Location</SectionHeader>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">

                <div className="space-y-1.5">
                  <Label htmlFor="state">Current State *</Label>
                  <Select
                    value={form.state ?? ""}
                    onValueChange={(v) => set("state", v || null)}
                  >
                    <SelectTrigger id="state">
                      <SelectValue placeholder="Select state" />
                    </SelectTrigger>
                    <SelectContent>
                      {INDIAN_STATES.map((s) => (
                        <SelectItem key={s} value={s}>{s}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="district">District<OptionalBadge /></Label>
                  <Input
                    id="district"
                    value={form.district ?? ""}
                    onChange={(e) => set("district", e.target.value || null)}
                    placeholder="e.g. Pune"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="domicile_state">Domicile State<OptionalBadge /></Label>
                  <Select
                    value={form.domicile_state ?? ""}
                    onValueChange={(v) => set("domicile_state", v || null)}
                  >
                    <SelectTrigger id="domicile_state">
                      <SelectValue placeholder="Select domicile state" />
                    </SelectTrigger>
                    <SelectContent>
                      {INDIAN_STATES.map((s) => (
                        <SelectItem key={s} value={s}>{s}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-xs text-muted-foreground">
                    Required for some state-specific scholarships
                  </p>
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Category & Social ─────────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Category & Social Background</SectionHeader>
              <p className="text-xs text-muted-foreground">
                Most Indian scholarships require category information. All fields are optional.
              </p>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">

                <div className="space-y-1.5">
                  <Label htmlFor="category">Caste / Social Category<OptionalBadge /></Label>
                  <Select
                    value={form.category ?? ""}
                    onValueChange={(v) => set("category", (v || null) as CategoryType | null)}
                  >
                    <SelectTrigger id="category">
                      <SelectValue placeholder="Select category" />
                    </SelectTrigger>
                    <SelectContent>
                      {CATEGORY_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="religion">Religion<OptionalBadge /></Label>
                  <Input
                    id="religion"
                    value={form.religion ?? ""}
                    onChange={(e) => set("religion", e.target.value || null)}
                    placeholder="e.g. Hindu, Muslim, Christian…"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label>Differently Abled<OptionalBadge /></Label>
                  <Select
                    value={form.is_differently_abled === null ? "" : String(form.is_differently_abled)}
                    onValueChange={(v) =>
                      set("is_differently_abled", v === "" ? null : v === "true")
                    }
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="false">No</SelectItem>
                      <SelectItem value="true">Yes</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Academic Background ───────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Academic Background</SectionHeader>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">

                <div className="space-y-1.5">
                  <Label htmlFor="education_level">Education Level *</Label>
                  <Select
                    value={form.education_level ?? ""}
                    onValueChange={(v) =>
                      set("education_level", (v || null) as EducationLevelType | null)
                    }
                  >
                    <SelectTrigger id="education_level">
                      <SelectValue placeholder="Select level" />
                    </SelectTrigger>
                    <SelectContent>
                      {EDUCATION_LEVEL_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="degree">Degree Type<OptionalBadge /></Label>
                  <Select
                    value={form.degree ?? ""}
                    onValueChange={(v) =>
                      set("degree", (v || null) as DegreeType | null)
                    }
                  >
                    <SelectTrigger id="degree">
                      <SelectValue placeholder="Select degree" />
                    </SelectTrigger>
                    <SelectContent>
                      {DEGREE_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="college_name">College / Institution Name<OptionalBadge /></Label>
                  <Input
                    id="college_name"
                    value={form.college_name ?? ""}
                    onChange={(e) => set("college_name", e.target.value || null)}
                    placeholder="e.g. College of Engineering Pune"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="college_type">Institution Type<OptionalBadge /></Label>
                  <Select
                    value={form.college_type ?? ""}
                    onValueChange={(v) =>
                      set("college_type", (v || null) as CollegeType | null)
                    }
                  >
                    <SelectTrigger id="college_type">
                      <SelectValue placeholder="Select type" />
                    </SelectTrigger>
                    <SelectContent>
                      {COLLEGE_TYPE_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="university">Affiliating University<OptionalBadge /></Label>
                  <Input
                    id="university"
                    value={form.university ?? ""}
                    onChange={(e) => set("university", e.target.value || null)}
                    placeholder="e.g. Savitribai Phule Pune University"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="course">Course / Programme<OptionalBadge /></Label>
                  <Input
                    id="course"
                    value={form.course ?? ""}
                    onChange={(e) => set("course", e.target.value || null)}
                    placeholder="e.g. B.Tech, MBBS, B.Sc."
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="branch">Branch / Specialisation<OptionalBadge /></Label>
                  <Input
                    id="branch"
                    value={form.branch ?? ""}
                    onChange={(e) => set("branch", e.target.value || null)}
                    placeholder="e.g. Computer Science, Cardiology"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="current_year">Current Year<OptionalBadge /></Label>
                  <Input
                    id="current_year"
                    type="number"
                    min="1"
                    max="10"
                    value={form.current_year ?? ""}
                    onChange={(e) => set("current_year", numOrNull(e.target.value))}
                    placeholder="e.g. 2"
                    aria-invalid={!!errors.current_year}
                  />
                  <FieldError field="current_year" />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="total_years">Total Years in Course<OptionalBadge /></Label>
                  <Input
                    id="total_years"
                    type="number"
                    min="1"
                    max="10"
                    value={form.total_years ?? ""}
                    onChange={(e) => set("total_years", numOrNull(e.target.value))}
                    placeholder="e.g. 4"
                  />
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Academic Scores ───────────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Academic Scores</SectionHeader>
              <p className="text-xs text-muted-foreground">
                Provide at least one score. Most Indian scholarships use percentage (0–100).
              </p>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">

                <div className="space-y-1.5">
                  <Label htmlFor="percentage">Latest Percentage (0–100)<OptionalBadge /></Label>
                  <Input
                    id="percentage"
                    type="number"
                    step="0.01"
                    min="0"
                    max="100"
                    value={form.percentage ?? ""}
                    onChange={(e) => set("percentage", numOrNull(e.target.value))}
                    placeholder="e.g. 82.5"
                    aria-invalid={!!errors.percentage}
                  />
                  <FieldError field="percentage" />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="cgpa">CGPA (0–10 scale)<OptionalBadge /></Label>
                  <Input
                    id="cgpa"
                    type="number"
                    step="0.01"
                    min="0"
                    max="10"
                    value={form.cgpa ?? ""}
                    onChange={(e) => set("cgpa", numOrNull(e.target.value))}
                    placeholder="e.g. 8.2"
                    aria-invalid={!!errors.cgpa}
                  />
                  <FieldError field="cgpa" />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="twelfth_percentage">12th Percentage<OptionalBadge /></Label>
                  <Input
                    id="twelfth_percentage"
                    type="number"
                    step="0.01"
                    min="0"
                    max="100"
                    value={form.twelfth_percentage ?? ""}
                    onChange={(e) => set("twelfth_percentage", numOrNull(e.target.value))}
                    placeholder="e.g. 78.0"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tenth_percentage">10th Percentage<OptionalBadge /></Label>
                  <Input
                    id="tenth_percentage"
                    type="number"
                    step="0.01"
                    min="0"
                    max="100"
                    value={form.tenth_percentage ?? ""}
                    onChange={(e) => set("tenth_percentage", numOrNull(e.target.value))}
                    placeholder="e.g. 85.0"
                  />
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Financial Information ─────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Financial Information</SectionHeader>
              <p className="text-xs text-muted-foreground">
                Annual family income is required by most need-based scholarships. Leave blank if not applicable.
              </p>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="annual_income">Annual Family Income (INR)<OptionalBadge /></Label>
                  <Input
                    id="annual_income"
                    type="number"
                    min="0"
                    step="1000"
                    value={form.annual_income ?? ""}
                    onChange={(e) => set("annual_income", numOrNull(e.target.value))}
                    placeholder="e.g. 350000"
                    aria-invalid={!!errors.annual_income}
                  />
                  <FieldError field="annual_income" />
                  <p className="text-xs text-muted-foreground">
                    Enter the total annual income of your family in rupees.
                  </p>
                </div>
              </div>
            </section>

            <Separator />

            {/* ── Additional Information ────────────────────────────── */}
            <section className="space-y-4">
              <SectionHeader>Additional Information</SectionHeader>
              <div className="space-y-4">

                <div className="space-y-1.5">
                  <Label htmlFor="languages">Languages Known<OptionalBadge /></Label>
                  <Input
                    id="languages"
                    value={languagesText}
                    onChange={(e) => setLanguagesText(e.target.value)}
                    placeholder="Hindi, English, Marathi"
                  />
                  <p className="text-xs text-muted-foreground">Comma-separated</p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="activities">Activities, Awards & Achievements<OptionalBadge /></Label>
                  <Input
                    id="activities"
                    value={activitiesText}
                    onChange={(e) => setActivitiesText(e.target.value)}
                    placeholder="NSS volunteer, State-level chess player, Hackathon winner…"
                  />
                  <p className="text-xs text-muted-foreground">Comma-separated</p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="essay_main">
                    Personal Statement<OptionalBadge />
                  </Label>
                  <Textarea
                    id="essay_main"
                    rows={5}
                    value={form.essays?.["main"] ?? ""}
                    onChange={(e) =>
                      set("essays", { ...(form.essays ?? {}), main: e.target.value })
                    }
                    placeholder="Briefly describe your background, goals, and why you are applying for scholarships…"
                  />
                </div>
              </div>
            </section>

            {/* ── Actions ───────────────────────────────────────────── */}
            <div className="flex gap-3 pt-2 border-t border-border">
              <Button type="submit" disabled={saving}>
                {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                {isEdit ? "Save Changes" : "Create Profile"}
              </Button>
              <Button type="button" variant="outline" onClick={onCancel}>
                Cancel
              </Button>
            </div>

          </form>
        </CardContent>
      </Card>
    </div>
  );
}
