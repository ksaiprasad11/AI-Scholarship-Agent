import { ScholarshipDetailPage } from "@/components/ScholarshipDetailPage";

export default async function ScholarshipDetail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ScholarshipDetailPage scholarshipId={id} />;
}
