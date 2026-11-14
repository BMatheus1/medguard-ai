import { MediaWorkspace } from "@/features/media/workspace";
export default async function Page({ searchParams }: { searchParams: Promise<{ analysis?: string }> }) {
  const { analysis } = await searchParams;
  return <MediaWorkspace modality="video" initialId={typeof analysis === "string" ? analysis : undefined} />;
}
