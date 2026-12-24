import { useDialog } from "./dialog";
import { toast } from "sonner";
import { useState, useRef, useEffect } from "react";
import {
  CloudUpload,
  FileText,
  Download,
  RefreshCw,
  Trash2,
  Search,
  LogOut,
  Check,
  CircleCheck,
} from "lucide-react";
import { api, run, useData, Row, bytes, useUpload } from "./net";

async function reindexAll(ask: ReturnType<typeof useDialog>) {
  if (
    await ask({
      title: "Re-index all documents?",
      description: "Existing passages stay searchable during indexing.",
      action: "Re-index all",
    })
  ) {
    await api("documents/reindex", "POST");
    toast.info("Re-indexing queued");
  }
}
export function Documents() {
  const ask = useDialog();
  const [docs, load] = useData<Row[]>("documents", [], 2500);
  const [s] = useData<Row>("settings", {});
  const [query, search] = useState("");
  const [status, filter] = useState("");
  const { upload, send } = useUpload(load);
  const input = useRef<HTMLInputElement>(null);
  const counts = (k: string) => docs.filter((d) => d.status === k).length;
  const filtered = docs.filter(
    (d) =>
      (!status || status === d.status) &&
      d.name.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <div className="scroll">
      <div className="page">
        <div className="row wrap">
          <div className="grow">
            <h1>Documents</h1>
            <p>Manage the files your assistant can search.</p>
          </div>
          <button
            className="button-outline"
            onClick={() => run(() => reindexAll(ask))}
          >
            <RefreshCw />
            Re-index all
          </button>
        </div>
        <div className="stats">
          {Object.entries({
            "Total files": docs.length,
            Indexed: counts("indexed"),
            Processing: counts("processing"),
            Failed: counts("failed"),
            Storage: bytes(docs.reduce((a, d) => a + d.size, 0)),
          }).map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <strong>{v}</strong>
            </div>
          ))}
        </div>
        <button
          className="upload"
          onDrop={(e) => {
            e.preventDefault();
            send(Array.from(e.dataTransfer.files));
          }}
          onDragOver={(e) => e.preventDefault()}
          onClick={() => input.current?.click()}
        >
          <CloudUpload />
          <strong>{upload || "Drop files here or browse"}</strong>
          <small>
            {s.config?.formats.join(" · ").toUpperCase()} ·{" "}
            {bytes(s.config?.upload)} per file
          </small>
        </button>
        <input
          type="file"
          multiple
          hidden
          ref={input}
          onChange={(e) => {
            send(Array.from(e.target.files || []));
            e.target.value = "";
          }}
        />
        <div className="row my-5">
          <div className="search grow">
            <Search />
            <input
              aria-label="Search documents"
              placeholder="Search documents"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </div>
          <select
            aria-label="Filter status"
            value={status}
            onChange={(e) => filter(e.target.value)}
          >
            {["", "pending", "processing", "indexed", "failed", "deleting"].map(
              (s) => (
                <option key={s} value={s}>
                  {s || "All statuses"}
                </option>
              ),
            )}
          </select>
        </div>
        <section className="card list" aria-label="Document library">
          <div className="doc-head">
            <span>Name</span>
            <span>Size</span>
            <span>Status</span>
            <span>Actions</span>
          </div>
          {!filtered.length && (
            <p className="text-center py-8">
              {docs.length
                ? "No matching files"
                : "Upload a document to get started."}
            </p>
          )}
          {filtered.map((d) => (
            <div className="doc" key={d.id}>
              <details className="doc-name">
                <summary title="Show document details">
                  <FileText />
                  <strong>{d.name}</strong>
                </summary>
                <small>
                  {d.format.toUpperCase()} · {d.chunks} chunks
                </small>
                <small>Uploaded {new Date(d.uploaded).toLocaleString()}</small>
                {d.indexed && (
                  <small>Indexed {new Date(d.indexed).toLocaleString()}</small>
                )}
              </details>
              <span className="doc-size">{bytes(d.size)}</span>
              <span className={"pill " + d.status}>
                {d.status === "indexed" && <CircleCheck />}
                {d.status} {d.status === "processing" && d.progress + "%"}
              </span>
              {d.status !== "deleting" && (
                <div className="doc-actions">
                  <a
                    title="Download"
                    href={"/api/documents/" + d.id + "/download"}
                  >
                    <Download />
                  </a>
                  <button
                    title="Re-index"
                    onClick={() =>
                      run(async () => {
                        await api(
                          "documents/" +
                            d.id +
                            (d.status === "failed" ? "/retry" : "/reindex"),
                          "POST",
                        );
                        toast.info("Re-indexing queued");
                        load();
                      })
                    }
                  >
                    <RefreshCw />
                    {d.status === "failed" && "Retry"}
                  </button>
                  <button
                    title="Delete document"
                    className="danger"
                    onClick={() =>
                      run(async () => {
                        if (
                          await ask({
                            title: "Delete document?",
                            description: (
                              <>
                                This permanently deletes{" "}
                                <strong>{d.name}</strong> and all its indexed
                                passages.
                              </>
                            ),
                            action: "Delete document",
                            destructive: true,
                          })
                        ) {
                          await api("documents/" + d.id, "DELETE");
                          toast.info("Deletion queued for " + d.name);
                          load();
                        }
                      })
                    }
                  >
                    <Trash2 />
                  </button>
                </div>
              )}
              {d.error && <p className="danger">{d.error}</p>}
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
const fields: Record<string, Record<string, string>> = {
  Models: {
    temperature: "Temperature",
    output: "Maximum output tokens",
    context: "Context window",
    device: "Inference device",
    timeout: "Inference timeout (seconds)",
    prompt: "System prompt",
  },
  Retrieval: {
    top_k: "Top K chunks",
    similarity: "Similarity threshold",
    relevance: "Relevance threshold",
    budget: "Context budget (tokens)",
  },
  Ingestion: {
    chunk: "Chunk size (tokens)",
    overlap: "Overlap (tokens)",
    batch: "Embedding batch size",
    upload: "Maximum upload (bytes)",
  },
  System: {},
  Account: {},
};
export function Settings({ user, status: s }: { user: Row; status: Row }) {
  const ask = useDialog();
  const [tab, select] = useState(
    location.hash === "#account" ? "Account" : "Models",
  );
  const [cfg, set] = useState<Row>({});
  const [models, reload] = useData<Row[]>("models", [], 5000);
  const [ops, refresh] = useData<Row[]>("operations", [], 2500);
  const active = ops.filter((o) => ["activate", "install"].includes(o.kind));
  const latest = active[0];
  const pending = useRef<string | null>(null);
  const busy = latest && ["pending", "processing"].includes(latest.status);
  const load = () => run(async () => set((await api("settings")).config));
  useEffect(() => {
    load();
  }, []);
  useEffect(() => {
    if (busy) pending.current = latest.id;
    if (latest?.status === "done" && pending.current === latest.id) {
      pending.current = null;
      load();
      reload();
    }
  }, [latest?.id, latest?.status]);
  function update(path: string, data?: Row) {
    run(async () => {
      const result = await api(
        path,
        path === "settings" ? "PATCH" : "POST",
        data,
      );
      if (result.id) toast.info("Operation queued");
      else toast.success("Settings saved");
      if (result.id) pending.current = result.id;
      refresh();
      if (!result.id) load();
    });
  }
  const kind = tab === "Models" ? "llm" : "embedding";
  return (
    <div className="scroll">
      <div className="page narrow">
        <h1>Settings</h1>
        <p>Configure your local workspace.</p>
        <div className="tabs">
          {Object.keys(fields).map((t) => (
            <button
              key={t}
              className={t === tab ? "active" : ""}
              onClick={() => select(t)}
            >
              {t}
            </button>
          ))}
        </div>
        {latest && latest.status !== "done" && (
          <section className={"notice " + (latest.error ? "danger" : "")}>
            {latest.kind === "activate"
              ? "Configuration change"
              : "Model installation"}{" "}
            · {latest.status} {latest.progress}% {latest.error}
            {busy &&
              latest.kind === "activate" &&
              " · Retrieval may pause while the index is rebuilt."}
          </section>
        )}
        {["Models", "Retrieval"].includes(tab) && (
          <section className="card">
            <h2>{kind === "llm" ? "Language models" : "Embedding models"}</h2>
            {models
              .filter((m) => Boolean(m.dim) === (kind === "embedding"))
              .map((m) => (
                <div className="model row wrap" key={m.key}>
                  <div className="grow">
                    <strong>{m.key}</strong>
                    <small>
                      {m.repo} · {bytes(m.size)}{" "}
                      {m.dim > 0 && " · " + m.dim + " dimensions"}
                    </small>
                    <small>
                      {m.revision.slice(0, 12)} ·{" "}
                      {m.installed ? "Installed" : "Available"}
                    </small>
                  </div>
                  {m.key === cfg[kind] ? (
                    <span className="pill indexed">
                      <Check />
                      Active
                    </span>
                  ) : (
                    <button
                      className="button-outline"
                      disabled={busy}
                      onClick={async () => {
                        if (
                          !m.installed ||
                          (await ask({
                            title: "Activate " + m.key + "?",
                            description:
                              kind === "embedding"
                                ? "Retrieval will pause while the index is rebuilt."
                                : "Inference will restart with the selected model.",
                            action: "Activate",
                          }))
                        )
                          update(
                            "models/" + (m.installed ? "activate" : "install"),
                            { key: m.key },
                          );
                      }}
                    >
                      {m.installed ? "Activate" : "Install"}
                    </button>
                  )}
                </div>
              ))}
          </section>
        )}
        {tab === "Account" ? (
          <section className="card">
            <h2>{user.username}</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const data = Object.fromEntries(new FormData(e.currentTarget));
                run(async () => {
                  await api("account/password", "POST", data);
                  location.href = "/";
                });
              }}
            >
              <label>
                Current password
                <input
                  type="password"
                  name="current"
                  autoComplete="current-password"
                  required
                />
              </label>
              <label>
                New password · 12 characters minimum
                <input
                  type="password"
                  name="password"
                  minLength={12}
                  autoComplete="new-password"
                  required
                />
              </label>
              <button className="primary">Change password and sign out</button>
            </form>
            <button
              className="mt-4"
              onClick={() =>
                run(async () => {
                  await api("session", "DELETE");
                  location.href = "/";
                })
              }
            >
              <LogOut />
              Sign out
            </button>
          </section>
        ) : tab === "System" ? (
          <section className="card">
            <h2>System status</h2>
            {Object.entries({
              "RAG API": s.api,
              PostgreSQL: s.postgres,
              "Ingestion worker": s.worker,
              "llama.cpp": s.llm?.ready,
              TEI: s.embedding?.ready,
              "Language model":
                s.llm?.key + " · " + (s.llm?.revision || "").slice(0, 12),
              "Inference device":
                s.llm?.running_on === "gpu"
                  ? "GPU · " + s.llm.gpu?.name
                  : s.llm?.running_on && "CPU",
              "Embedding model":
                s.embedding?.key +
                " · " +
                (s.embedding?.revision || "").slice(0, 12),
              "Embedding device": s.embedding?.running_on?.toUpperCase(),
              "Pending jobs": s.pending_jobs,
              "API CPU": s.cpu == null ? "Unavailable" : s.cpu + "%",
              "API memory": bytes(s.memory_bytes),
              "Model cache": bytes(s.cache_bytes),
              "Document storage": bytes(s.document_bytes),
              Database: bytes(s.database_bytes),
              Version: s.version,
            }).map(([k, v]) => (
              <div key={k} className="model row wrap">
                <span className="grow">{k}</span>
                <strong>
                  {typeof v === "boolean"
                    ? v
                      ? "Healthy"
                      : "Unavailable"
                    : (v ?? "Unavailable")}
                </strong>
              </div>
            ))}
          </section>
        ) : (
          cfg.llm && (
            <form
              className="card"
              onSubmit={async (e) => {
                e.preventDefault();
                if (
                  tab !== "Ingestion" ||
                  (await ask({
                    title: "Save ingestion settings?",
                    description:
                      "Changing chunk size or overlap rebuilds the index.",
                    action: "Save changes",
                  }))
                )
                  update(
                    "settings",
                    Object.fromEntries(
                      [
                        ...Object.keys(fields[tab]),
                        ...(tab === "Ingestion" ? ["formats"] : []),
                      ].map((k) => [k, cfg[k]]),
                    ),
                  );
              }}
            >
              <h2>{tab === "Models" ? "Generation" : tab} preferences</h2>
              <div className="preferences">
                {Object.entries(fields[tab]).map(([k, label]) => (
                  <label key={k} className={"setting-" + k}>
                    {label}
                    {k === "device" ? (
                      <select
                        value={cfg.device}
                        onChange={(e) =>
                          set({ ...cfg, device: e.target.value })
                        }
                      >
                        <option value="cpu">CPU</option>
                        {(s.llm?.gpu || cfg.device === "gpu") && (
                          <option value="gpu">
                            {s.llm?.gpu
                              ? "GPU · " +
                                s.llm.gpu.name +
                                " · " +
                                bytes(s.llm.gpu.total)
                              : "GPU · unavailable, running on CPU"}
                          </option>
                        )}
                      </select>
                    ) : k === "prompt" ? (
                      <textarea
                        required
                        value={cfg[k]}
                        onChange={(e) => set({ ...cfg, [k]: e.target.value })}
                      />
                    ) : (
                      <input
                        type="number"
                        step={
                          ["temperature", "similarity", "relevance"].includes(k)
                            ? "0.01"
                            : "1"
                        }
                        min={0}
                        required
                        value={cfg[k]}
                        onChange={(e) =>
                          set({
                            ...cfg,
                            [k]:
                              e.target.value === ""
                                ? ""
                                : Number(e.target.value),
                          })
                        }
                      />
                    )}
                  </label>
                ))}
              </div>
              {tab === "Models" && (
                <small className="reload-note">
                  Changing the context window or device reloads the model.
                </small>
              )}{" "}
              {tab === "Ingestion" && (
                <>
                  <h3>Accepted formats</h3>
                  <div className="row wrap">
                    {["pdf", "docx", "md", "txt"].map((f) => (
                      <label className="row" key={f}>
                        <input
                          type="checkbox"
                          checked={cfg.formats.includes(f)}
                          onChange={(e) =>
                            set({
                              ...cfg,
                              formats: e.target.checked
                                ? [...cfg.formats, f]
                                : cfg.formats.filter((v: string) => v !== f),
                            })
                          }
                        />
                        {f.toUpperCase()}
                      </label>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="button-outline mb-4"
                    onClick={() => run(() => reindexAll(ask))}
                  >
                    Re-index all documents
                  </button>
                </>
              )}
              <div className="row wrap">
                <button disabled={busy} className="primary">
                  Save changes
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    if (
                      await ask({
                        title: "Restore defaults?",
                        description:
                          "All settings and models will return to their defaults. This may rebuild the index.",
                        action: "Restore defaults",
                      })
                    )
                      update("settings/reset");
                  }}
                >
                  Restore defaults
                </button>
              </div>
            </form>
          )
        )}
      </div>
    </div>
  );
}
