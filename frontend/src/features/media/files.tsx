"use client";

import { useState } from "react";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Empty, Feedback } from "@/components/common";
import { useSession } from "@/components/session";
import { errorMessage, request } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import type { MediaFile } from "@/types/clinical";

export function FileList({ files }: { files: MediaFile[] }) {
  const { key } = useSession();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  async function download(file: MediaFile) {
    setBusy(file.id);
    setError("");
    try {
      const response = await request(`/uploads/${file.id}/download`, key);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(null); }
  }
  if (!files.length) return <Empty>Nenhum arquivo recebido.</Empty>;
  return <>
    <Feedback error={error} />
    <ul className="activity-list">{files.map((file) => <li key={file.id}>
      <div className="min-w-0"><strong>{file.filename}</strong>
        <small>{file.mime} · {(file.size / 1024).toFixed(1)} KB · {dateTime(file.created_at)}</small></div>
      <Button variant="outline" className="pushed" disabled={busy !== null} onClick={() => download(file)}
        aria-label={`Baixar ${file.filename}`}><Download size={15} /></Button>
    </li>)}</ul>
  </>;
}
