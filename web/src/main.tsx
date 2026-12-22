import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  BookOpen,
  Box,
  Check,
  ChevronDown,
  ChevronUp,
  CircleCheck,
  Clock3,
  Download,
  FileCode2,
  FileText,
  History,
  Layers3,
  Loader2,
  MessageSquare,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  X,
  Plus,
  Minus,
  ShieldCheck,
  Cpu,
  FileBox,
  ArrowUpRight,
  Activity,
  Info,
} from "lucide-react";
import type { Model, Spec, Review } from "./types";
import Viewer from "./Viewer";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/jetbrains-mono/index.css";
import "./style.css";

const examples = [
  [
    "Standard · 16 pins",
    "Design a 16-pin shrouded PCB header with two rows, 2.54 mm pitch, and a centered keyway.",
  ],
  [
    "Compact · 10 pins",
    "Create a compact 2 × 5 header with 2 mm pitch, 3 mm tails and no keyway.",
  ],
  [
    "Fine pitch · 12 pins",
    "Make a 12-pin single-row vertical header at 1.27 mm pitch with a center keyway.",
  ],
  [
    "LLM demo · 14 terminals",
    "Arrange fourteen terminals in two parallel rows on 2.00 mm centers, with no keyway.",
  ],
  [
    "Fit conflict · 8 pins",
    "Build an 8-pin dual row header, 2.54 mm pitch, with a 0.8 mm hole.",
  ],
];
const tabs = ["Validation", "Sources", "Parts", "Run details", "Review"];
const rev = (n: number) => "Rev " + String(n).padStart(2, "0");
const date = (s: string) =>
  new Date(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
async function api(path: string, body?: object) {
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      (data.stage ? data.stage + " · " : "") +
        (typeof data.detail === "string"
          ? data.detail
          : "Check the input values."),
    );
  return data;
}

function App() {
  const [model, setModel] = useState<Model>(),
    [prompt, setPrompt] = useState(""),
    [edits, setEdits] = useState<Partial<Spec>>({});
  const [busy, setBusy] = useState(true),
    [error, setError] = useState(""),
    [menu, setMenu] = useState(""),
    [tab, setTab] = useState(0);
  const [more, setMore] = useState(false),
    [full, setFull] = useState(false),
    [ollama, setOllama] = useState(false),
    [claude, setClaude] = useState(false),
    [remote, setRemote] = useState(false),
    [mode, setMode] = useState("local");
  const [history, setHistory] = useState<Model[]>([]),
    [decision, setDecision] = useState("In review"),
    [note, setNote] = useState("");
  function load(m: Model) {
    setModel(m);
    setPrompt(m.prompt);
    setEdits({});
    setError("");
    setMenu("");
    setTab(0);
    setMore(false);
    setNote("");
    setDecision("In review");
  }
  useEffect(() => {
    api("start")
      .then((r) => {
        load(r.design);
        setRemote(r.remote);
        setOllama(r.ollama);
        setClaude(r.claude);
        if (r.ollama && r.design.mode === "ollama") setMode("ollama");
      })
      .catch((e) => setError(String(e)))
      .finally(() => setBusy(false));
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMenu("");
        setFull(false);
        setMore(false);
      }
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);
  if (!model)
    return (
      <div className="splash">
        {error ? (
          <>
            {error}
            <button className="primary" onClick={() => location.reload()}>
              Retry
            </button>
          </>
        ) : (
          <>
            <Loader2 className="spin" />
            Building the first assembly…
          </>
        )}
      </div>
    );
  const m = model,
    s = { ...m.spec, ...edits },
    changed = Object.keys(edits).length > 0,
    fresh = prompt !== m.prompt;
  const current = prompt.trim().length >= 3;
  function edit<K extends keyof Spec>(k: K, v: Spec[K]) {
    const next = { ...edits, [k]: v };
    if (k === "pitch") {
      const [hole, wall, tail] =
        v === 2.54
          ? [1.1, 1.1, 3.2]
          : v === 2
            ? [0.9, 0.9, 2.8]
            : [0.75, 0.7, 2.4];
      Object.assign(next, { hole, wall, tail });
    }
    setEdits(next);
    setError("");
  }
  async function generate() {
    setBusy(true);
    setMenu("");
    setError("");
    try {
      const overrides = changed
        ? { ...m.overrides, ...edits }
        : fresh
          ? {}
          : m.overrides;
      load(await api("designs", { prompt, mode, parent: m.rev, overrides }));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  function changePrompt(p: string) {
    setPrompt(p);
    setEdits({});
    setError("");
    setMenu("");
  }
  function field(label: string, key: "wall" | "tail" | "hole") {
    return (
      <label className="row">
        {label}
        <span className="unit">
          <input
            aria-label={label}
            type="number"
            step=".05"
            value={Number.isNaN(s[key]) ? "" : s[key]}
            onChange={(e) => edit(key, e.target.valueAsNumber)}
          />
          mm
        </span>
      </label>
    );
  }
  async function save() {
    try {
      const reviews: Review[] = await api("designs/" + m.rev + "/review", {
        decision,
        note,
      });
      setModel({ ...m, reviews });
      setNote("");
      setMenu("");
    } catch (e: any) {
      setError(e.message);
      setMenu("");
    }
  }
  const trigger = (name: string) => setMenu(menu === name ? "" : name);
  return (
    <div
      className={"app " + (full ? "full" : "")}
      onMouseDown={(e) => {
        if (!(e.target as Element).closest(".dropdown,.modal")) setMenu("");
      }}
    >
      <header>
        <div className="brand">
          <svg
            width="32"
            height="34"
            viewBox="0 0 32 34"
            fill="none"
            aria-hidden
          >
            <path
              d="M2 8 15.5 1 30 8.6 16.4 16 11.2 13.3 19.8 8.7 15.6 6.5 6.7 11.2Z"
              fill="#5284ff"
            />
            <path
              d="M2 8 7.1 10.7V27.4L2 24.4ZM10 12.3 15.3 15.2V33L10 30Z"
              fill="#2053eb"
            />
            <path
              d="M15.3 15.2 30 8V20L18.1 26.2V20.7L24.8 17.2V15.3L15.3 20.2Z"
              fill="#103fc8"
            />
          </svg>
          Pinform
        </div>
        <span className="slash">/</span>
        <div className="title">Shrouded header</div>
        <span className="version">{rev(m.rev)}</span>
        <div className="spacer" />
        <button
          className="history"
          disabled={busy}
          onClick={async () => {
            try {
              setHistory(await api("designs"));
              setMenu("history");
            } catch (e: any) {
              setError(e.message);
            }
          }}
        >
          <History />
          <span>History</span>
        </button>
        <div className="dropdown exports">
          <button className="dark" onClick={() => trigger("export")}>
            <Download />
            <span>Export</span>
            <ChevronDown size={14} />
          </button>
          {menu === "export" && (
            <div className="menu right">
              <small>{rev(m.rev)} · Built model</small>
              {["STEP assembly", "STL mesh", "JSON design record"].map(
                (name, i) => (
                  <a
                    key={name}
                    href={
                      "/api/designs/" +
                      m.rev +
                      "/export/" +
                      ["step", "stl", "json"][i]
                    }
                    onClick={() => setMenu("")}
                  >
                    {i === 0 ? <FileBox /> : i === 1 ? <Box /> : <FileCode2 />}
                    {name}
                    <ArrowUpRight />
                  </a>
                ),
              )}
            </div>
          )}
        </div>
      </header>
      <aside>
        <section className="brief">
          <div className="heading">
            <Sparkles className="blue" />
            Design brief
            <div className="spacer" />
            <div className="dropdown">
              <button className="link" onClick={() => trigger("examples")}>
                Examples <ChevronDown size={14} />
              </button>
              {menu === "examples" && (
                <div className="menu right">
                  {examples.map(([label, p]) => (
                    <button key={label} onClick={() => changePrompt(p)}>
                      {label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
          <textarea
            aria-label="Design brief"
            value={prompt}
            spellCheck={false}
            maxLength={1600}
            disabled={busy}
            onChange={(e) => changePrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && current)
                generate();
            }}
          />
          {(ollama || claude || remote) && (
            <label className="extractor">
              <Cpu />{" "}
              <select
                aria-label="Extraction engine"
                disabled={busy}
                value={mode}
                onChange={(e) => setMode(e.target.value)}
              >
                <option value="local">Rule parser · Local</option>
                {ollama && (
                  <option value="ollama">Qwen3.5 4B · Local LLM</option>
                )}
                {claude && (
                  <option value="claude">Claude Opus 5.6 · Cloud</option>
                )}
                {remote && <option value="openai">OpenAI · Cloud</option>}
              </select>
              <ChevronDown />
            </label>
          )}
          {mode === "claude" && (
            <p className="remote">
              Generating sends this brief to Anthropic and uses your API credit.
            </p>
          )}
          {mode === "openai" && (
            <p>Generating sends the brief and public references to OpenAI.</p>
          )}
          <button
            className="primary"
            disabled={busy || !current}
            onClick={generate}
          >
            {busy ? <Loader2 className="spin" /> : <Sparkles />}
            {busy
              ? "Building model…"
              : changed
                ? "Apply parameters"
                : "Generate model"}
          </button>
          {error && (
            <div className="error" role="alert">
              {error}
              <button onClick={() => load(m)}>Restore {rev(m.rev)}</button>
            </div>
          )}
          {!error && !busy && !!m.unused?.length && (
            <div className="error" role="status">
              Not used in {rev(m.rev)}:{" "}
              {m.unused.map((word) => `“${word}”`).join(", ")}. Check that
              nothing important was missed.
            </div>
          )}
        </section>
        <section className="params">
          <div className="heading">
            <SlidersHorizontal className="blue" />
            Parameters
            <div className="spacer" />
            <button
              className="reset"
              title="Reset changes"
              onClick={() => load(m)}
            >
              <RotateCcw />
            </button>
          </div>
          {fresh && (
            <div className="hint">
              Generate to extract the new parameters. Showing {rev(m.rev)}.
            </div>
          )}
          <fieldset disabled={busy || fresh}>
            <div className="row">
              Pin count
              <div className="stepper">
                <button
                  aria-label="Fewer pins"
                  disabled={s.pins <= 2 * s.rows}
                  onClick={() => edit("pins", s.pins - s.rows)}
                >
                  <Minus />
                </button>
                <input
                  aria-label="Pin count"
                  type="number"
                  value={s.pins || ""}
                  onChange={(e) => edit("pins", Number(e.target.value))}
                />
                <button
                  aria-label="More pins"
                  disabled={s.pins >= 20 * s.rows}
                  onClick={() => edit("pins", s.pins + s.rows)}
                >
                  <Plus />
                </button>
              </div>
            </div>
            <div className="row">
              Rows
              <div className="seg">
                {[1, 2].map((i) => (
                  <button
                    data-on={s.rows === i}
                    key={i}
                    onClick={() => edit("rows", i)}
                  >
                    {i}
                  </button>
                ))}
              </div>
            </div>
            <label className="row">
              Pitch
              <div className="select">
                <select
                  aria-label="Pitch"
                  value={s.pitch}
                  onChange={(e) => edit("pitch", Number(e.target.value))}
                >
                  {[1.27, 2, 2.54].map((i) => (
                    <option key={i} value={i}>
                      {i.toFixed(2)} mm
                    </option>
                  ))}
                </select>
                <ChevronDown />
              </div>
            </label>
            {field("Wall thickness", "wall")}
            {field("Tail length", "tail")}
            {field("PCB hole", "hole")}
            <div className="row">
              Center keyway
              <button
                role="switch"
                aria-label="Center keyway"
                aria-checked={s.keyed}
                className="switch"
                onClick={() => edit("keyed", !s.keyed)}
              >
                <i />
              </button>
            </div>
          </fieldset>
        </section>
        <div className="engine">
          <span className="dot" />
          {rev(m.rev)} · {m.usage.model}
          <div className="spacer" />
          <button title="About this workspace" onClick={() => setMenu("about")}>
            <Info />
          </button>
        </div>
      </aside>
      <main>
        <Viewer
          key={m.rev}
          model={m}
          full={full}
          toggle={() => setFull(!full)}
        />
        {busy && (
          <div className="veil">
            <Loader2 className="spin" />
            {mode === "local"
              ? "Building and checking solids…"
              : "Extracting dimensions and checking solids…"}
          </div>
        )}
        <footer className={more ? "more" : ""}>
          <nav>
            {[ShieldCheck, BookOpen, Layers3, Activity, MessageSquare].map(
              (Icon, i) => (
                <button
                  key={i}
                  data-on={tab === i}
                  onClick={() => {
                    if (i === tab) setMore(!more);
                    else {
                      setTab(i);
                      setMore(i !== 0);
                    }
                  }}
                >
                  <Icon />
                  {tabs[i]}
                  {i === 0 ? (
                    <b>
                      {m.checks.length}/{m.checks.length}
                    </b>
                  ) : i === 1 ? (
                    <em>{m.evidence.length}</em>
                  ) : null}
                </button>
              ),
            )}
            <div className="spacer" />
            <button
              aria-label="Expand inspector"
              onClick={() => setMore(!more)}
            >
              {more ? <ChevronDown /> : <ChevronUp />}
            </button>
          </nav>
          <div className="inspection">
            {tab === 0 && (
              <>
                <div className="checks">
                  {(more ? m.checks : m.checks.slice(0, 3)).map(
                    ([name, value, desc]) => (
                      <div key={name} title={desc}>
                        <CircleCheck />
                        <span>
                          {name}
                          <strong>{value}</strong>
                          {more && <small>{desc}</small>}
                        </span>
                      </div>
                    ),
                  )}
                </div>
                {more && (
                  <p>
                    These checks cover the solid, not whether the brief was
                    understood. Compare the parameters with your request, and
                    verify tolerances, retention and electrical performance
                    before prototyping.
                  </p>
                )}
              </>
            )}
            {tab === 1 && (
              <>
                <p>
                  Approved synthetic references · Defaults used for{" "}
                  {m.defaults.join(", ") || "no fields"}.
                </p>
                {m.evidence.map((doc) => (
                  <article key={doc.source}>
                    <FileText />
                    <div>
                      <strong>
                        {doc.source} · p. {doc.page}
                      </strong>
                      <p>{doc.text}</p>
                    </div>
                  </article>
                ))}
              </>
            )}
            {tab === 2 && (
              <>
                <article>
                  <Box />
                  <div>
                    <strong>01 · Insulating shroud × 1</strong>
                    <p>
                      Overall assembly {m.size.join(" × ")} mm · {m.volume} mm³
                    </p>
                  </div>
                </article>
                <article>
                  <Layers3 />
                  <div>
                    <strong>02 · Square contact × {m.spec.pins}</strong>
                    <p>
                      {m.width} mm stock · {m.spec.rows} ×{" "}
                      {m.spec.pins / m.spec.rows} pattern ·{" "}
                      {m.spec.pitch.toFixed(2)} mm centers
                    </p>
                  </div>
                </article>
              </>
            )}
            {tab === 3 && (
              <>
                <article>
                  <Cpu />
                  <div>
                    <strong>
                      {m.usage.model} · {m.interpretation_ms} ms{" "}
                      {(m.mode === "ollama" || m.mode === "claude") &&
                        "· Guard passed"}
                    </strong>
                    <p>
                      {m.usage.input} input / {m.usage.output} output tokens ·{" "}
                      {m.mode === "ollama"
                        ? "Local inference"
                        : m.usage.usd == null
                          ? "Cost unconfigured"
                          : "$" + m.usage.usd.toFixed(6)}{" "}
                      · Overrides:{" "}
                      {Object.keys(m.overrides).join(", ") || "none"}
                    </p>
                  </div>
                </article>
                {m.extraction && (
                  <section className="trace">
                    <div>
                      <strong>Model response</strong>
                      <pre>{JSON.stringify(m.extraction, null, 2)}</pre>
                    </div>
                    <div>
                      <strong>Resolved CAD inputs</strong>
                      <pre>{JSON.stringify(m.spec, null, 2)}</pre>
                      <small>
                        Defaults · {m.defaults.join(", ") || "none"}
                      </small>
                    </div>
                  </section>
                )}
                <article>
                  <Clock3 />
                  <div>
                    <strong>CAD + verification · {m.cad_ms} ms</strong>
                    <p>
                      CadQuery / OpenCascade · {date(m.created)} ·{" "}
                      {m.parent ? "From " + rev(m.parent) : "Initial design"}
                    </p>
                  </div>
                </article>
                <p>
                  Brief retrieval ·{" "}
                  {m.hits
                    .map((d) => d.source + " (" + d.score + ")")
                    .join(", ") || "No keyword matches"}
                </p>
              </>
            )}
            {tab === 4 && (
              <>
                <button
                  className="primary small"
                  onClick={() => setMenu("review")}
                >
                  <Plus />
                  Add review
                </button>
                {m.reviews.length === 0 ? (
                  <p>No reviews for this revision.</p>
                ) : (
                  m.reviews
                    .slice()
                    .reverse()
                    .map((r) => (
                      <article key={r.created}>
                        <MessageSquare />
                        <div>
                          <strong>
                            {r.decision} · {date(r.created)}
                          </strong>
                          <p>{r.note}</p>
                        </div>
                      </article>
                    ))
                )}
              </>
            )}
          </div>
        </footer>
      </main>
      {["history", "about", "review"].includes(menu) && (
        <div
          className="backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setMenu("");
          }}
        >
          <div className="modal" role="dialog" aria-modal>
            <div className="heading">
              {menu === "history"
                ? "Revision history"
                : menu === "review"
                  ? "Review · " + rev(m.rev)
                  : "About Pinform"}
              <div className="spacer" />
              <button aria-label="Close" onClick={() => setMenu("")}>
                <X />
              </button>
            </div>
            {menu === "history" ? (
              history.map((item) => (
                <button
                  className="entry"
                  key={item.rev}
                  onClick={async () => {
                    try {
                      load(await api("designs/" + item.rev));
                      setMode(
                        ollama && item.mode === "ollama" ? "ollama" : "local",
                      );
                    } catch (e: any) {
                      setError(e.message);
                      setMenu("");
                    }
                  }}
                >
                  <span>
                    <strong>
                      {rev(item.rev)} · {item.spec.pins} pins ·{" "}
                      {item.spec.pitch.toFixed(2)} mm
                    </strong>
                    <small>
                      {date(item.created)} ·{" "}
                      {item.mode === "ollama"
                        ? "Qwen3.5"
                        : item.mode === "claude"
                          ? "Claude"
                          : item.mode === "openai"
                            ? "OpenAI"
                            : "Rules"}{" "}
                      · {item.reviews.at(-1)?.decision || "Unreviewed"}
                    </small>
                  </span>
                  {item.rev === m.rev ? (
                    <Check className="blue" />
                  ) : (
                    <ArrowRight />
                  )}
                </button>
              ))
            ) : menu === "review" ? (
              <>
                <select
                  value={decision}
                  onChange={(e) => setDecision(e.target.value)}
                >
                  {[
                    "In review",
                    "Ready for prototype",
                    "Changes requested",
                  ].map((i) => (
                    <option key={i}>{i}</option>
                  ))}
                </select>
                <textarea
                  placeholder="Record a fit concern or a change to test…"
                  value={note}
                  maxLength={1500}
                  onChange={(e) => setNote(e.target.value)}
                />
                <button className="primary" onClick={save}>
                  Save review
                </button>
              </>
            ) : (
              <>
                <p>
                  Pinform models vertical shrouded PCB headers from synthetic
                  design rules. This local demo supports one or two rows, 2–20
                  contacts per row, and pitches of 1.27, 2.00 or 2.54 mm.
                </p>
                <p>
                  Drag to orbit, right-drag to pan and scroll to zoom. Blue
                  labels show overall dimensions in millimeters.
                </p>
                <p>
                  The local parser uses patterns and can miss unsupported
                  requirements. Always compare the parameters with the brief.
                  Changing the brief clears manual edits. A pitch change resets
                  series defaults.
                </p>
                <p>
                  For the local LLM, run Ollama with qwen3.5:4b and choose it
                  under the brief. Claude is off until the app starts with
                  PINFORM_CLAUDE=1. The initial sample uses rules. Run details
                  shows what generated the current revision. All designs require
                  engineering review.
                </p>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
