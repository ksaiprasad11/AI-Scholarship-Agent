import { ProfileDetailPage } from "@/components/ProfileDetailPage";

export default async function ProfileDetailRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ProfileDetailPage profileId={id} />;
}
