"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Skeleton } from "@/components/ui/skeleton";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { ProfileForm } from "@/components/ProfileForm";
import { DocumentUpload } from "@/components/DocumentUpload";
import { getProfile } from "@/lib/api";
import type { Profile } from "@/lib/types";

export function ProfileDetailPage({ profileId }: { profileId: string }) {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getProfile(profileId)
      .then(setProfile)
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, [profileId]);

  if (loading) return <Skeleton className="h-96 w-full max-w-2xl mx-auto" />;
  if (error) return <p className="text-destructive mx-auto max-w-2xl">{error}</p>;
  if (!profile) return null;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      {/* Profile edit form */}
      <ProfileForm
        profile={profile}
        onSuccess={(updated) => setProfile(updated)}
        onCancel={() => router.push("/profile")}
      />

      {/* Document upload section */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Supporting Documents</CardTitle>
          <p className="text-sm text-muted-foreground">
            These documents will be available to the agent when filling scholarship application forms.
          </p>
        </CardHeader>
        <Separator />
        <CardContent className="pt-4">
          <DocumentUpload profileId={profileId} />
        </CardContent>
      </Card>
    </div>
  );
}
