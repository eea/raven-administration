import { format } from "date-fns";

export const STATUS = {
  queued: { label: "Queued", cls: "text-nord3" },
  running: { label: "Running", cls: "text-nord10" },
  success: { label: "Done", cls: "text-nord14" },
  failed: { label: "Failed", cls: "text-nord11" },
  interrupted: { label: "Interrupted", cls: "text-[#b7791f]" }
};

// The API sends the log's own times as UTC ISO strings; show them in local time.
export const fmtTime = (iso) => (iso ? format(new Date(iso), "yyyy-MM-dd HH:mm:ss") : "");

export const fmtDuration = (s) => {
  if (s == null) return "";
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ${s % 60} s`;
  return `${Math.floor(m / 60)} h ${m % 60} min`;
};

export const fmtSize = (b) => {
  if (b == null) return "";
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(0)} kB`;
  return `${(b / 1024 / 1024).toFixed(1)} MB`;
};

export const ENDPOINTS = {
  observations: "Observations (E1a)",
  logger: "Logger push",
  pnsd: "PNSD"
};
export const fmtEndpoint = (e) => ENDPOINTS[e] ?? (e?.startsWith("metadata:") ? `Metadata: ${e.slice(9)}` : e);
