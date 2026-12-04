"use client";

import { useEffect, useState } from "react";
import { User, AlertCircle } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { ProfileForm } from "@/components/ProfileForm";
import { listProfiles } from "@/lib/api";
import type { Profile } from "@/lib/types";

export function ProfileListPage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setLoading(true);
      setError(null);
      const data = await listProfiles();
      // Get the first (and only) profile, or null if none exist
      setProfile(data.length > 0 ? data[0] : null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Student Profile</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Your scholarship application profile information
        </p>
      </div>

      {loading && (
        <Skeleton className="h-96 w-full rounded-lg" />
      )}

      {error && (
        <div className="flex items-center gap-2 text-destructive text-sm bg-destructive/10 p-4 rounded-lg border border-destructive/20">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {!loading && !error && profile === null && (
        <div className="rounded-lg border border-dashed border-muted-foreground/25 p-12 text-center">
          <User className="h-12 w-12 text-muted-foreground mx-auto mb-3" />
          <p className="text-muted-foreground mb-4">No profile created yet.</p>
          <p className="text-sm text-muted-foreground">
            Create your profile below to get started with scholarship applications.
          </p>
        </div>
      )}

      {!loading && !error && (
        <ProfileForm
          profile={profile ?? undefined}
          onSuccess={() => load()}
          onCancel={() => {}}
        />
      )}
    </div>
  );
}
