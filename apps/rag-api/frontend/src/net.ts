import { useState, useEffect } from "react";
import { toast } from "sonner";
export type Row = Record<string, any>;
export function reportError(error: unknown) {
  const message = error instanceof Error ? error.message : String(error);
  toast.error(message, { id: message });
}
export const headers = {
  "X-Local-RAG": "1",
  "Content-Type": "application/json",
};
export async function api(path: string, method = "GET", data?: unknown) {
  const res = await fetch("/api/" + path, {
    headers,
    method,
    body: JSON.stringify(data),
  });
  const body = await res.json();
  if (!res.ok) {
    if (res.status === 401 && path !== "session") window.location.reload();
    throw Error(body.detail || res.statusText);
  }
  return body;
}
export async function run(fn: () => Promise<unknown>) {
  try {
    await fn();
  } catch (e) {
    reportError(e);
  }
}
export function useData<T>(url: string, initial: T, interval = 0) {
  const [state, set] = useState<T>(initial);
  const load = () => run(async () => set(await api(url)));
  useEffect(() => {
    load();
    if (interval) {
      const t = setInterval(load, interval);
      return () => clearInterval(t);
    }
  }, [url, interval]);
  return [state, load] as const;
}
export function bytes(n: number) {
  return n == null
    ? "Unavailable"
    : n > 1e9
      ? (n / 1e9).toFixed(2) + " GB"
      : n > 1e6
        ? (n / 1e6).toFixed(1) + " MB"
        : n > 1000
          ? (n / 1000).toFixed(1) + " KB"
          : n + " B";
}

export function useUpload(load: () => void) {
  const [upload, progress] = useState("");
  async function send(files: File[]) {
    if (upload || !files.length) return;
    progress("Uploading…");
    for (const file of files) {
      const data = new FormData();
      data.append("files", file);
      await new Promise<void>((resolve) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/documents");
        xhr.setRequestHeader("X-Local-RAG", "1");
        xhr.responseType = "json";
        xhr.upload.onprogress = (e) =>
          progress(
            file.name + " · " + Math.round((e.loaded / e.total) * 100) + "%",
          );
        xhr.onloadend = () => {
          if (xhr.status !== 200)
            toast.error(
              file.name + " · " + (xhr.response?.detail || "Upload failed"),
            );
          else if (xhr.response[0].duplicate)
            toast.info(file.name + " already exists");
          else toast.success(file.name + " uploaded for indexing");
          resolve();
          load();
        };
        xhr.send(data);
      });
    }
    progress("");
  }
  return { upload, send };
}
