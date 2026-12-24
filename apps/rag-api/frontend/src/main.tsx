import { DialogProvider, useDialog } from "./dialog";
import { toast, Toaster } from "sonner";
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Settings2,
  MessageCircle,
  Files,
  Moon,
  Sun,
  Menu,
  X,
  Plus,
  MoreHorizontal,
  Send,
  Paperclip,
  CircleHelp,
  ChevronDown,
  BookOpen,
  Lightbulb,
  CodeXml,
  MessagesSquare,
  Check,
  Copy,
  Square,
  FileText,
  ArrowRight,
  LockKeyhole,
} from "lucide-react";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import { Row, api, run, useData, reportError, headers, useUpload } from "./net";
import { Documents, Settings } from "./manage";
import "@fontsource-variable/inter";
import "./style.css";

function Brand() {
  return (
    <div className="brand">
      <b>
        <Layers size={22} />
      </b>
      Local RAG
    </div>
  );
}
function Login({ done }: { done: (u: Row) => void }) {
  const [busy, set] = useState(false);
  return (
    <main className="login">
      <form
        className="card"
        onSubmit={(e) => {
          e.preventDefault();
          const data = Object.fromEntries(new FormData(e.currentTarget));
          set(true);
          run(async () => done(await api("session", "POST", data))).finally(
            () => set(false),
          );
        }}
      >
        <Brand />
        <h1>Welcome back</h1>
        <p>Sign in to your local workspace.</p>
        <label>
          Username
          <input
            name="username"
            defaultValue="admin"
            autoComplete="username"
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            required
          />
        </label>
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
          <ArrowRight />
        </button>
        <small>
          <LockKeyhole /> Runs on this computer
        </small>
      </form>
    </main>
  );
}
const page = location.pathname;
const starters = [
  { icon: BookOpen, text: "Summarize the main ideas in my documents" },
  { icon: Lightbulb, text: "Help me brainstorm a project" },
  { icon: CodeXml, text: "Explain a concept in simple terms" },
];

function ModelPicker({ model, disabled }: { model?: Row; disabled: boolean }) {
  const [models, setModels] = useState<Row[]>([]);
  const ask = useDialog();
  const popup = useRef<HTMLDivElement>(null);
  return (
    <>
      <button
        className="model-trigger"
        aria-label="Language model"
        popoverTarget="models"
        onClick={() => run(async () => setModels(await api("models")))}
      >
        <i className={model?.ready ? "on" : ""} />
        {model?.key || "LLM offline"}
        <ChevronDown />
      </button>
      <div className="popup model-popup" popover="auto" id="models" ref={popup}>
        <strong>Language model</strong>
        {models
          .filter((m) => !m.dim && m.installed)
          .map((m) => (
            <button
              key={m.key}
              disabled={disabled || m.key === model?.key}
              onClick={() =>
                run(async () => {
                  popup.current?.hidePopover();
                  if (
                    await ask({
                      title: "Activate " + m.key + "?",
                      description:
                        "Inference will restart with the selected model.",
                      action: "Activate",
                    })
                  ) {
                    await api("models/activate", "POST", { key: m.key });
                    toast.info(
                      "Model switch queued. Check Settings for progress.",
                    );
                  }
                })
              }
            >
              {m.key}
              {m.key === model?.key && <Check />}
            </button>
          ))}
        <a href="/settings">
          Manage models <ArrowRight />
        </a>
      </div>
    </>
  );
}
function Workspace({
  user,
  dark,
  toggleTheme,
}: {
  user: Row;
  dark: boolean;
  toggleTheme: () => void;
}) {
  const ask = useDialog();
  const [history, reload] = useData<Row[]>("conversations", []);
  const [status, refreshStatus] = useData<Row>("system/status", {}, 8000);
  const count = status.indexed_documents;
  const library =
    count == null
      ? "Checking documents…"
      : count + " indexed document" + (count === 1 ? "" : "s");
  const attachment = useRef<HTMLInputElement>(null);
  const { upload, send: uploadFiles } = useUpload(refreshStatus);
  const [mobile, open] = useState(false);
  const [cid, select] = useState<string | null>(
    new URLSearchParams(location.search).get("chat"),
  );
  const [messages, show] = useState<Row[]>([]);
  const [menu, toggle] = useState("");
  const [busy, setBusy] = useState(false);
  const [input, setInput] = useState("");
  const [source, setSource] = useState<Row | null>(null);

  const cancel = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (cid && page === "/") load(cid);
    return () => cancel.current?.abort();
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView();
  }, [messages]);
  function load(id: string | null) {
    if (page !== "/") {
      location.href = id ? "/?chat=" + id : "/";
      return;
    }
    if (busy) return;
    open(false);
    select(id);
    toggle("");
    setInput("");
    show([]);
    if (id) run(async () => show((await api("conversations/" + id)).messages));
    window.history.replaceState(null, "", id ? "/?chat=" + id : "/");
  }
  async function send() {
    if (!input.trim() || busy) return;
    const msg: Row = { role: "assistant", content: "" };
    const items = [...messages, { role: "user", content: input }];
    show([...items, msg]);
    setBusy(true);
    setInput("");
    const abort = new AbortController();
    cancel.current = abort;
    try {
      const response = await fetch("/api/chat", {
        headers,
        method: "POST",
        signal: abort.signal,
        body: JSON.stringify({ message: input, conversation_id: cid }),
      });
      if (!response.ok) throw Error((await response.json()).detail);
      const reader = response
        .body!.pipeThrough(new TextDecoderStream())
        .getReader();
      let buf = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += value;
        const events = buf.split("\n\n");
        buf = events.pop()!;
        for (const event of events) {
          const [key, line] = event.split("\n");
          const data = JSON.parse(line.slice(6));
          if (key === "event: meta") {
            Object.assign(msg, data);
            select(data.conversation_id);
            window.history.replaceState(
              null,
              "",
              "/?chat=" + data.conversation_id,
            );
            reload();
          }
          if (key === "event: token") msg.content += data.text;
          if (key === "event: done") msg.content = data.content;
          if (key === "event: error") throw Error(data.reason);
          show([...items, { ...msg }]);
        }
      }
    } catch (err) {
      msg.status = abort.signal.aborted ? "stopped" : "failed";
      if (!abort.signal.aborted) reportError(err);
      show([...items, msg]);
    } finally {
      setBusy(false);
      reload();
      cancel.current = null;
    }
  }
  return (
    <div className="shell">
      {mobile && <div className="shade" onClick={() => open(false)} />}
      <aside className={mobile ? "open" : ""}>
        <Brand />
        <button className="primary" disabled={busy} onClick={() => load(null)}>
          <Plus />
          New chat
        </button>
        <nav>
          {[
            ["/", "Chat", MessageCircle],
            ["/documents", "Documents", Files],
            ["/settings", "Settings", Settings2],
          ].map(([url, title, Icon]: any) => (
            <a href={url} key={url} className={page === url ? "current" : ""}>
              <Icon />
              {title}
            </a>
          ))}
        </nav>
        <div className="eyebrow">Recent chats</div>
        <section className="history">
          {history.length === 0 && <p>No conversations yet</p>}
          {history.map((c) => (
            <div key={c.id}>
              <div className={"flex " + (cid === c.id ? "current" : "")}>
                <button
                  className="history-link grow"
                  title={c.title}
                  disabled={busy}
                  onClick={() => load(c.id)}
                >
                  <MessagesSquare />
                  <span className="truncate">{c.title}</span>
                </button>
                <button
                  aria-label="Conversation options"
                  disabled={busy}
                  onClick={() => toggle(menu === c.id ? "" : c.id)}
                >
                  <MoreHorizontal />
                </button>
              </div>
              {menu === c.id && (
                <div className="flex">
                  <button
                    onClick={() =>
                      run(async () => {
                        const title = await ask({
                          title: "Rename conversation",
                          action: "Save",
                          initialTitle: c.title,
                        });
                        if (title)
                          await api("conversations/" + c.id, "PATCH", {
                            title,
                          });
                        toggle("");
                        reload();
                      })
                    }
                  >
                    Rename
                  </button>
                  <button
                    className="danger"
                    onClick={() =>
                      run(async () => {
                        if (
                          await ask({
                            title: "Delete conversation?",
                            description: (
                              <>
                                This permanently deletes{" "}
                                <strong>{c.title}</strong> and all its messages.
                              </>
                            ),
                            action: "Delete",
                            destructive: true,
                          })
                        ) {
                          await api("conversations/" + c.id, "DELETE");
                          if (cid === c.id) load(null);
                          reload();
                        }
                      })
                    }
                  >
                    Delete
                  </button>
                </div>
              )}
            </div>
          ))}
        </section>
        <a className="account" href="/settings#account">
          <b>{user.username[0].toUpperCase()}</b>
          <div>
            {user.username}
            <small>{user.admin ? "Administrator" : "Member"}</small>
          </div>
          <MoreHorizontal />
        </a>
      </aside>
      <main className={page === "/" ? "workspace" : "workspace management"}>
        <header>
          <button
            className="mobile"
            aria-label="Open menu"
            onClick={() => open(true)}
          >
            <Menu />
          </button>
          <strong>{page === "/" ? "Chat" : "Local RAG"}</strong>
          <span className="grow" />
          {page === "/" && <ModelPicker model={status.llm} disabled={busy} />}
          <button aria-label="Toggle theme" onClick={toggleTheme}>
            {dark ? <Sun /> : <Moon />}
          </button>
          <button aria-label="Help" popoverTarget="help">
            <CircleHelp />
          </button>
          <div id="help" className="popup help" popover="auto">
            <strong>Using Local RAG</strong>
            <p>
              Upload files with the paperclip or on the Documents page. Once
              indexed, they’re available to every chat.
            </p>
            <p>
              Press Enter to send or Shift + Enter for a new line. Open a source
              to check the passage behind an answer.
            </p>
            <a href="/documents">
              View documents <ArrowRight />
            </a>
          </div>
        </header>
        {page === "/documents" ? (
          <Documents />
        ) : page === "/settings" ? (
          <Settings user={user} status={status} />
        ) : (
          <>
            <div className={messages.length ? "thread" : "thread welcome"}>
              {!messages.length ? (
                <div className="intro">
                  <div className="symbol">
                    <Layers />
                  </div>
                  <h1>Ask a question</h1>
                  <p>
                    {count > 0
                      ? "Use your " + library + " to get grounded answers."
                      : "Ask a general question or upload documents to get started."}
                  </p>
                  <div className="suggestions">
                    {starters.map(({ text: s, icon: Icon }) => (
                      <button
                        key={s}
                        onClick={() => {
                          setInput(s);
                          field.current?.focus();
                        }}
                      >
                        <Icon />
                        <span>{s}</span>
                        <ArrowRight />
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="messages">
                  {messages.map((m, n) => (
                    <article key={n} className={m.role}>
                      {m.role === "user" ? (
                        m.content
                      ) : (
                        <>
                          <div className="row">
                            <b className="mini">
                              <Layers />
                            </b>
                            <strong>Local RAG</strong>
                            <small>
                              {m.mode === "documentation"
                                ? "Document sources"
                                : m.mode
                                  ? "General answer"
                                  : "Retrieving…"}
                            </small>
                          </div>
                          <div className="markdown">
                            <Markdown remarkPlugins={[gfm]}>
                              {m.content}
                            </Markdown>
                          </div>
                          {m.sources?.map((s: Row, i: number) => (
                            <button
                              className="chip"
                              key={s.id}
                              onClick={() =>
                                run(async () =>
                                  setSource(await api("sources/" + s.id)),
                                )
                              }
                            >
                              <FileText />[{i + 1}] {s.name}{" "}
                              {s.page ? "· p. " + s.page : ""}
                            </button>
                          ))}
                          {m.status && m.status !== "done" && <p>{m.status}</p>}
                          {m.content && (
                            <button
                              aria-label="Copy response"
                              onClick={() =>
                                run(async () => {
                                  await navigator.clipboard.writeText(
                                    m.content,
                                  );
                                  toast.success("Response copied");
                                })
                              }
                            >
                              <Copy />
                            </button>
                          )}
                        </>
                      )}
                    </article>
                  ))}
                  <div ref={bottom} />
                </div>
              )}
            </div>
            <footer>
              <div className="composer">
                <input
                  type="file"
                  multiple
                  hidden
                  ref={attachment}
                  accept=".txt,.md,.pdf,.docx"
                  onChange={(e) => {
                    uploadFiles(Array.from(e.target.files || []));
                    e.target.value = "";
                  }}
                />
                <button
                  aria-label="Upload documents"
                  title="Upload documents to the shared library"
                  className="attach"
                  disabled={!!upload}
                  onClick={() => attachment.current?.click()}
                >
                  <Paperclip />
                </button>
                <textarea
                  aria-label="Message"
                  rows={1}
                  ref={field}
                  placeholder="Ask a question…"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (
                      e.key === "Enter" &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault();
                      send();
                    }
                  }}
                />
                <small className="library" aria-live="polite">
                  <Files />
                  {upload ||
                    (status.embedding?.ready
                      ? library
                      : "Retrieval unavailable")}
                </small>
                {busy ? (
                  <button
                    aria-label="Stop generation"
                    className="primary"
                    onClick={() => cancel.current?.abort()}
                  >
                    <Square />
                  </button>
                ) : (
                  <button
                    className="primary"
                    aria-label="Send"
                    disabled={!input.trim()}
                    onClick={send}
                  >
                    <Send />
                  </button>
                )}
              </div>
              {messages.length > 0 && (
                <small>
                  Local models can make mistakes. Check important answers.
                </small>
              )}
            </footer>
          </>
        )}
      </main>
      {source && (
        <div className="overlay" onClick={() => setSource(null)}>
          <section className="card" onClick={(e) => e.stopPropagation()}>
            <div className="row">
              <h2 className="grow">{source.name}</h2>
              <button aria-label="Close" onClick={() => setSource(null)}>
                <X />
              </button>
            </div>
            <p>
              {source.heading} {source.page && "Page " + source.page}
            </p>
            <div className="whitespace-pre-wrap">{source.content}</div>
            <a href={"/api/documents/" + source.document + "/download"}>
              Download original
            </a>
          </section>
        </div>
      )}
    </div>
  );
}
function App() {
  const [user, set] = useState<Row | null>();
  const [dark, setDark] = useState(localStorage.theme === "dark");
  function toggleTheme() {
    document.documentElement.classList.toggle("dark", !dark);
    localStorage.theme = dark ? "light" : "dark";
    setDark(!dark);
  }
  useEffect(() => {
    api("session")
      .then(set)
      .catch(() => set(null));
  }, []);
  return (
    <>
      {user === undefined ? (
        <div className="login">Connecting…</div>
      ) : user ? (
        <Workspace user={user} dark={dark} toggleTheme={toggleTheme} />
      ) : (
        <Login
          done={(u) => {
            toast.dismiss();
            set(u);
          }}
        />
      )}
      <Toaster
        theme={dark ? "dark" : "light"}
        position="bottom-right"
        richColors
        closeButton
        duration={5000}
      />
    </>
  );
}
if (localStorage.theme === "dark")
  document.documentElement.classList.add("dark");
createRoot(document.getElementById("root")!).render(
  <DialogProvider>
    <App />
  </DialogProvider>,
);
