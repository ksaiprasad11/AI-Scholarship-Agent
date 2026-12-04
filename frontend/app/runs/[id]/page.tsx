import { RunViewPage } from "@/components/RunViewPage";

export default async function RunView({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <RunViewPage runId={id} />;
}
