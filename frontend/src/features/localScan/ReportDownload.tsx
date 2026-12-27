import { useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";
type DownloadProps = { path: string; filename: string; label?: string; body?: unknown; className?: string };

export function ReportDownload({ path, filename, label = "Export PDF", body, className }: DownloadProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function download() {
    setBusy(true);
    setError("");
    try {
      const token = localStorage.getItem("eq_access_token");
      const headers = new Headers();
      if (token) headers.set("Authorization", "Bearer " + token);
      if (body !== undefined) headers.set("Content-Type", "application/json");
      const response = await fetch(API_BASE + path, {
        credentials: "include", headers, signal: AbortSignal.timeout(120000),
        method: body === undefined ? "GET" : "POST", body: JSON.stringify(body),
      });
      if (!response.ok) throw new Error("Report download is unavailable. Check sign-in, access and expiry.");
      const url = URL.createObjectURL(await response.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button type="button" className={className} onClick={() => void download()} disabled={busy}>{busy ? "Downloading…" : label}</button>
    {error && <span role="alert">{error}</span>}
  </>;
}
