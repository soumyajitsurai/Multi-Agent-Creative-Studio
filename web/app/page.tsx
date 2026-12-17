"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

const blank = {
  brand: "",
  product: "",
  audience: "",
  voice: "",
  banned_words: "",
  launch_date: "",
  image_count: "1",
};

const agents = [
  { id: "strategist", label: "Strategist" },
  { id: "copywriter", label: "Copywriter" },
  { id: "designer", label: "Designer" },
  { id: "critic", label: "Critic" },
  { id: "pm", label: "Project Manager" },
] as const;

function RoleIcon({ id }: { id: (typeof agents)[number]["id"] }) {
  const common = {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.75,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (id === "strategist") {
    return (
      <svg {...common}>
        <circle cx="12" cy="12" r="8" />
        <path d="M12 8.2 14.2 12 12 15.8 9.8 12Z" fill="currentColor" stroke="none" />
        <path d="M12 4.5v1.4M12 18.1v1.4M4.5 12h1.4M18.1 12h1.4" />
      </svg>
    );
  }
  if (id === "copywriter") {
    return (
      <svg {...common}>
        <path d="M14.2 5.2 18.8 9.8 9.2 19.4 4.6 19.8 5 15.2Z" />
        <path d="M12.8 6.6 17.4 11.2" />
      </svg>
    );
  }
  if (id === "designer") {
    return (
      <svg {...common}>
        <rect x="4" y="5" width="16" height="14" rx="2" />
        <circle cx="9" cy="10" r="1.4" fill="currentColor" stroke="none" />
        <path d="M4.5 16.2 9 12.4l3.2 2.6 2.2-1.6 5.1 3.6" />
      </svg>
    );
  }
  if (id === "critic") {
    return (
      <svg {...common}>
        <path d="M12 4.8 14.2 9.2 19 9.9 15.5 13.2 16.4 18 12 15.7 7.6 18 8.5 13.2 5 9.9 9.8 9.2Z" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <rect x="6" y="4" width="12" height="16" rx="2" />
      <path d="M9 4.5h6V7H9Z" />
      <path d="M9 11h6M9 14.5h4" />
    </svg>
  );
}

type Brief = {
  brand_name?: string;
  brand?: string;
  product?: string;
  audience?: string;
  voice?: string;
  banned_words?: string[] | string;
  launch_date?: string;
  image_count?: number;
};

type Run = {
  id: string;
  round: number;
  stage: string;
  lane: string;
  lane_index: number;
  skip_images: boolean;
  outcome: string | null;
  run_status: string;
  feedback: string;
  verdict: {
    verdict?: string;
    redo?: string;
    feedback?: string;
    scores?: { on_brief?: number; brand_voice?: number; image_match?: number };
  } | null;
  steps: {
    round: number;
    agent: string;
    verdict: string;
    reply?: {
      verdict?: {
        verdict?: string;
        redo?: string;
        feedback?: string;
        scores?: { on_brief?: number; brand_voice?: number; image_match?: number };
      };
      insights?: Array<string | { text?: string; url?: string }>;
      captions?: string[];
      images?: { url?: string; prompt?: string }[];
      timeline?: { task?: string; owner?: string; due?: string }[];
      tone?: string;
    };
  }[];
  brief?: Brief;
  insights?: Array<string | { text?: string; url?: string }>;
  captions?: string[];
  images?: { url?: string; prompt?: string }[];
  notion_page_url?: string;
  cost?: number | null;
  blocked_word?: string | null;
  critic_comments?: {
    copywriter?: { round: number; verdict?: string; feedback: string }[];
    designer?: { round: number; verdict?: string; feedback: string }[];
  };
};

type FormValues = typeof blank;

function nextAgent(run: Run): string | null {
  if (run.run_status === "cancelled" || run.stage === "done" || run.stage === "review") {
    return null;
  }
  if (run.stage === "strategist") return "strategist";
  if (run.stage === "critic") return "critic";
  if (run.stage === "pm") return "pm";
  let names = run.lane === "image" ? ["designer"] : run.lane === "both" ? ["copywriter", "designer"] : ["copywriter"];
  if (run.skip_images) names = names.filter((name) => name !== "designer");
  return names[run.lane_index] ?? null;
}

function latest(run: { steps: Run["steps"] }, agent: string) {
  return [...(run.steps || [])].reverse().find((step) => step.agent === agent);
}

function brandOf(run: Run) {
  return run.brief?.brand_name || run.brief?.brand || run.brief?.product || "Untitled";
}

function canApprove(run: Run) {
  return (
    run.stage === "review" &&
    run.verdict?.verdict === "APPROVED" &&
    run.verdict?.redo === "none" &&
    run.outcome !== "IMAGES_MISSING" &&
    run.outcome !== "MAX_REVISIONS_REACHED" &&
    run.run_status !== "cancelled" &&
    !run.blocked_word
  );
}

function noteRoles(run: Run, steps: Run["steps"], index: number, redo: string | undefined) {
  const earlier = steps.slice(0, index);
  const saw = (agent: string) => earlier.some((item) => item.agent === agent);
  const roles: string[] = [];
  if (saw("copywriter") || redo === "copy" || redo === "both") roles.push("Copywriter");
  if (!run.skip_images && (saw("designer") || redo === "image" || redo === "both")) roles.push("Designer");
  return roles;
}

function redoLine(redo: string | undefined) {
  if (redo === "copy") return "The critic wants the copywriter to rewrite the captions.";
  if (redo === "image") return "The critic wants the designer to make the picture again.";
  if (redo === "both") return "The critic wants new captions and a new picture.";
  if (redo === "none") return "The critic is not sending anyone back for another pass.";
  return "";
}

function VerdictPanel({ run }: { run: Run | null }) {
  const verdict = run?.verdict;
  const scores = verdict?.scores;
  const decision = verdict?.verdict === "APPROVED" ? "Approved" : verdict?.verdict === "NEEDS_REVISION" ? "Needs another pass" : "";
  return (
    <section className="critic">
      <h2>Verdict</h2>
      <p className="hint">
        The Critic writes this. It is the text model, reading the brief, the three captions, and the picture. Each score is its opinion, from 1 to 5. The scores do not publish the campaign. You still press Approve before the Project Manager creates the Notion page.
      </p>
      {decision ? (
        <>
          <p className="verdict-line">{decision}</p>
          {redoLine(verdict?.redo) ? <p className="caption">{redoLine(verdict?.redo)}</p> : null}
          {verdict?.feedback ? <p className="caption">{verdict.feedback}</p> : null}
          {scores ? (
            <ul className="scores explained">
              <li>
                <span>
                  On brief
                  <span className="hint">Whether the captions stay on the product, the audience, and the topic in the brief.</span>
                </span>
                <span className="score-num">{scores.on_brief}</span>
              </li>
              <li>
                <span>
                  Brand voice
                  <span className="hint">Whether the tone matches the voice you asked for, and the captions avoid the banned words.</span>
                </span>
                <span className="score-num">{scores.brand_voice}</span>
              </li>
              <li>
                <span>
                  Image match
                  <span className="hint">Whether the picture fits the captions and the brief. The critic looks at the image. With no picture, or a picture it cannot open, this score is 1.</span>
                </span>
                <span className="score-num">{scores.image_match}</span>
              </li>
            </ul>
          ) : null}
        </>
      ) : (
        <p className="hint">The critic has not scored this run yet.</p>
      )}
    </section>
  );
}

function AgentInfo({ run }: { run: Run }) {
  const steps = run.steps || [];
  const criticSteps = steps.filter((step) => step.agent === "critic");
  const fallback = criticSteps.length === 0 && run.feedback?.trim() ? run.feedback.trim() : "";
  return (
    <div className="comments agents">
      {agents.map((agent) => {
        const own = steps.filter((step) => step.agent === agent.id);
        const count = agent.id === "critic" && fallback ? 1 : own.length;
        return (
          <details key={agent.id} className="agent">
            <summary>
              <span>{agent.label}</span>
              {count ? <span className="count">{count}</span> : null}
            </summary>
            {agent.id === "critic" && fallback ? (
              <p className="caption">
                Round {run.round}. {fallback}
              </p>
            ) : own.length ? (
              own.map((step, index) => (
                <div key={`${agent.id}-${step.round}-${index}`}>
                  <AgentStep
                    run={run}
                    agentId={agent.id}
                    step={step}
                    roles={agent.id === "critic" ? noteRoles(run, steps, steps.indexOf(step), step.reply?.verdict?.redo) : []}
                  />
                </div>
              ))
            ) : (
              <p className="hint">None yet.</p>
            )}
          </details>
        );
      })}
    </div>
  );
}

function AgentStep({
  run,
  agentId,
  step,
  roles,
}: {
  run: Run;
  agentId: string;
  step: Run["steps"][number];
  roles: string[];
}) {
  const reply = step.reply;
  if (agentId === "strategist") {
    const insights = reply?.insights || [];
    return (
      <>
        {reply?.tone ? <p className="caption">Round {step.round}. Tone: {reply.tone}</p> : null}
        {insights.length ? (
          <ul className="stack">
            {insights.map((insight, index) => {
              const item = trendOf(insight);
              return (
                <li key={`${step.round}-${index}`}>
                  {item.url ? <a href={item.url}>{item.text}</a> : item.text}
                </li>
              );
            })}
          </ul>
        ) : reply?.tone ? null : (
          <p className="hint">Round {step.round}. None yet.</p>
        )}
      </>
    );
  }
  if (agentId === "copywriter") {
    const captions = reply?.captions || [];
    if (!captions.length) return <p className="hint">Round {step.round}. None yet.</p>;
    return (
      <ul className="stack">
        {captions.map((caption) => (
          <li key={caption}>
            <p className="caption">Round {step.round}. {caption}</p>
          </li>
        ))}
      </ul>
    );
  }
  if (agentId === "designer") {
    const count = reply?.images?.length || 0;
    return (
      <p className="caption">
        Round {step.round}. {count === 1 ? "1 image." : `${count} images.`}
      </p>
    );
  }
  if (agentId === "critic") {
    const verdict = reply?.verdict;
    const feedback = verdict?.feedback?.trim() || (run.feedback?.trim() ?? "");
    const scores = verdict?.scores;
    const scoreLine = scores
      ? ` On brief ${scores.on_brief ?? "—"}. Brand voice ${scores.brand_voice ?? "—"}. Image match ${scores.image_match ?? "—"}.`
      : "";
    return (
      <>
        {roles.length ? <p className="hint">{roles.join(", ")}</p> : null}
        <p className="caption">
          Round {step.round}. {verdict?.verdict || step.verdict || "No verdict."}
          {feedback ? ` ${feedback}` : ""}
          {scoreLine}
        </p>
      </>
    );
  }
  const tasks = reply?.timeline || [];
  if (!tasks.length) return <p className="hint">Round {step.round}. None yet.</p>;
  return (
    <ul className="stack">
      {tasks.map((task, index) => (
        <li key={`${step.round}-${index}`}>
          <p className="caption">
            Round {step.round}. {task.task || "Task"}
            {task.owner ? `. ${task.owner}` : ""}
            {task.due ? `. ${task.due}` : ""}
          </p>
        </li>
      ))}
    </ul>
  );
}

function resultLine(run: Run) {
  if (run.run_status === "cancelled") return "cancelled";
  return run.verdict?.verdict || run.outcome || "None yet.";
}

function CampaignImage({ run }: { run: Run }) {
  if (!run.images || !run.images.length) return <p className="hint">None yet.</p>;
  return (
    <ul className="stack">
      {run.images.map((image) => (
        <li key={image.url || image.prompt}>
          <figure className="frame">
            {image.url ? <img src={image.url} alt={image.prompt || "Campaign image"} /> : null}
          </figure>
        </li>
      ))}
    </ul>
  );
}

function costOf(run: Run) {
  const cost = run.cost;
  if (typeof cost !== "number" || !(cost > 0)) return "—";
  const digits = cost >= 0.01 ? 2 : 4;
  return `$${cost.toFixed(digits)} est.`;
}

function trendOf(trend: string | { text?: string; url?: string }) {
  if (typeof trend === "string") return { text: trend, url: "" };
  return { text: trend.text || trend.url || "", url: trend.url || "" };
}

function LockedField({ id, label, value, type = "text" }: { id: string; label: string; value: string; type?: string }) {
  return (
    <div>
      <label htmlFor={id}>{label}</label>
      {type === "textarea" ? (
        <textarea id={id} value={value} rows={1} readOnly />
      ) : (
        <input id={id} type={type} value={value} readOnly />
      )}
    </div>
  );
}

function ReadOnlyBrief({ values, horizontal = false }: { values: FormValues; horizontal?: boolean }) {
  const fields = [
    ["ro-brand", "Brand", values.brand],
    ["ro-product", "Product", values.product],
    ["ro-audience", "Audience", values.audience, "textarea"],
    ["ro-voice", "Voice", values.voice],
    ["ro-banned", "Banned words", values.banned_words],
    ["ro-launch", "Launch date", values.launch_date, "date"],
    ["ro-images", "Images", values.image_count],
  ] as const;
  const cells = fields.map(([id, label, value, type]) => (
    <LockedField key={id} id={id} label={label} value={value} type={type} />
  ));
  return (
    <div className={horizontal ? "fields row" : "fields"}>
      <h2>Brief</h2>
      {horizontal ? cells : (
        <>
          {cells.slice(0, 5)}
          <div className="pair">{cells.slice(5)}</div>
        </>
      )}
    </div>
  );
}

function formFromRun(run: Run): FormValues {
  const brief = run.brief || {};
  const banned = brief.banned_words;
  return {
    brand: brief.brand_name || brief.brand || "",
    product: brief.product || "",
    audience: brief.audience || "",
    voice: brief.voice || "",
    banned_words: Array.isArray(banned) ? banned.join(", ") : String(banned || ""),
    launch_date: brief.launch_date || "",
    image_count: String(brief.image_count || 1),
  };
}

export default function HomePage() {
  const [screen, setScreen] = useState<"passcode" | "form" | "progress" | "review" | "results" | "past">("passcode");
  const [passcode, setPasscode] = useState("");
  const [error, setError] = useState("");
  const [run, setRun] = useState<Run | null>(null);
  const [past, setPast] = useState<Run[]>([]);
  const [working, setWorking] = useState<string | null>(null);
  const [copied, setCopied] = useState<number | null>(null);
  const [form, setForm] = useState<FormValues>(blank);
  const [cancelling, setCancelling] = useState(false);
  const [note, setNote] = useState("");
  const [pane, setPane] = useState<"work" | "agents" | "verdict">("work");
  const stopRef = useRef(false);
  const runIdRef = useRef<string | null>(null);

  useEffect(() => {
    setPane("work");
  }, [screen]);

  async function submitPasscode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const response = await fetch("/api/passcode", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ passcode }),
    });
    if (!response.ok) {
      setError("That passcode was refused.");
      return;
    }
    setScreen("form");
  }

  function updateForm(name: keyof FormValues, value: string) {
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function startRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const banned = form.banned_words
      .split(",")
      .map((word) => word.trim())
      .filter(Boolean);
    const brief = {
      brand_name: form.brand,
      product: form.product,
      audience: form.audience,
      voice: form.voice,
      banned_words: banned,
      launch_date: form.launch_date,
      image_count: 1,
    };
    stopRef.current = false;
    runIdRef.current = null;
    setCancelling(false);
    setRun(null);
    setScreen("progress");
    setWorking(null);
    const created = await fetch("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(brief),
    });
    if (!created.ok) {
      setScreen("form");
      setError("The run could not start.");
      return;
    }
    let current = (await created.json()) as Run;
    runIdRef.current = current.id;
    setRun(current);
    while (current.stage !== "done" && current.stage !== "review" && current.run_status !== "cancelled" && !stopRef.current) {
      const agent = nextAgent(current);
      setWorking(agent);
      const response = await fetch(`/api/runs/${current.id}/next`, { method: "POST" });
      if (stopRef.current) break;
      if (!response.ok) {
        setWorking(null);
        setError("The run could not continue.");
        return;
      }
      current = (await response.json()) as Run;
      setRun(current);
      setWorking(nextAgent(current));
    }
    if (stopRef.current) {
      const cancelled = await fetch(`/api/runs/${current.id}/cancel`, { method: "POST" });
      if (cancelled.ok) {
        current = (await cancelled.json()) as Run;
        setRun(current);
      }
    }
    setWorking(null);
    setCancelling(false);
    setCopied(null);
    setScreen(current.run_status === "cancelled" ? "results" : current.stage === "review" ? "review" : "results");
  }

  async function approveRun() {
    if (!run || !canApprove(run)) return;
    setError("");
    setScreen("progress");
    const accepted = await fetch(`/api/runs/${run.id}/approve`, { method: "POST" });
    if (!accepted.ok) {
      setScreen("review");
      setError("The run could not be approved.");
      return;
    }
    let current = (await accepted.json()) as Run;
    setRun(current);
    while (current.stage !== "done" && current.run_status !== "cancelled") {
      setWorking(nextAgent(current));
      const response = await fetch(`/api/runs/${current.id}/next`, { method: "POST" });
      if (!response.ok) {
        setWorking(null);
        setError("The run could not continue.");
        return;
      }
      current = (await response.json()) as Run;
      setRun(current);
    }
    setWorking(null);
    setScreen("results");
  }

  async function continueRun(current: Run) {
    stopRef.current = false;
    runIdRef.current = current.id;
    setRun(current);
    while (current.stage !== "done" && current.stage !== "review" && current.run_status !== "cancelled" && !stopRef.current) {
      setWorking(nextAgent(current));
      const response = await fetch(`/api/runs/${current.id}/next`, { method: "POST" });
      if (stopRef.current) break;
      if (!response.ok) {
        setWorking(null);
        setError("The run could not continue.");
        return;
      }
      current = (await response.json()) as Run;
      setRun(current);
    }
    setWorking(null);
    setCancelling(false);
    setScreen(current.run_status === "cancelled" ? "results" : current.stage === "review" ? "review" : "results");
  }

  async function sendBack(target: "copy" | "image") {
    if (!run || !note.trim()) return;
    setError("");
    setScreen("progress");
    const accepted = await fetch(`/api/runs/${run.id}/send-back`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target, note }),
    });
    if (!accepted.ok) {
      setScreen("review");
      setError("The run could not be sent back.");
      return;
    }
    setNote("");
    await continueRun((await accepted.json()) as Run);
  }

  async function openPast() {
    setError("");
    const response = await fetch("/api/runs");
    if (!response.ok) {
      setError("The runs could not be loaded.");
      return;
    }
    setPast((await response.json()) as Run[]);
    setScreen("past");
  }

  function openRun(chosen: Run) {
    setRun(chosen);
    setCopied(null);
    setError("");
    setScreen(chosen.stage === "review" ? "review" : "results");
  }

  async function cancelRun() {
    const runId = runIdRef.current;
    if (!runId || stopRef.current) return;
    stopRef.current = true;
    setCancelling(true);
    setError("");
    const response = await fetch(`/api/runs/${runId}/cancel`, { method: "POST" });
    if (!response.ok) {
      stopRef.current = false;
      setCancelling(false);
      setError("The run could not be cancelled.");
      return;
    }
    setRun((await response.json()) as Run);
    setScreen((current) => (current === "review" ? "results" : current));
  }

  function editRun() {
    if (!run) return;
    setForm(formFromRun(run));
    setError("");
    setScreen("form");
  }

  function copyCaption(text: string, index: number) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.focus();
    area.select();
    const copiedText = document.execCommand("copy");
    area.remove();
    if (copiedText) {
      setError("");
      setCopied(index);
      return;
    }
    navigator.clipboard.writeText(text).then(
      () => {
        setError("");
        setCopied(index);
      },
      () => setError("The caption could not be copied."),
    );
  }

  const view = run ?? {
    round: 1,
    outcome: null,
    run_status: "running",
    verdict: null,
    feedback: "",
    steps: [],
  };
  const pill =
    screen === "passcode"
      ? { text: "Locked", ok: false }
      : screen === "progress"
        ? { text: cancelling ? "Cancelling" : "Running", ok: !cancelling }
        : screen === "review"
          ? { text: "Review", ok: true }
          : screen === "results"
          ? run?.run_status === "cancelled"
            ? { text: "cancelled", ok: false }
            : { text: run?.outcome || "Done", ok: run?.outcome === "APPROVED" }
          : screen === "past"
            ? { text: "Archive", ok: false }
            : { text: "Ready", ok: true };

  function trackState(agentId: string) {
    if (screen === "results") return "done";
    const step = latest(view, agentId);
    if (working === agentId) return "active";
    if (step) return "done";
    return "waiting";
  }

  const track = (
    <ol className="track">
      {agents.map((agent) => (
        <li key={agent.id} data-state={trackState(agent.id)}>
          <span className="mark">
            <RoleIcon id={agent.id} />
          </span>
          {agent.label}
        </li>
      ))}
    </ol>
  );

  const sectionTabs =
    screen === "progress" || screen === "review" || screen === "results" ? (
      <div className="panes" role="tablist" aria-label="Sections">
        <button type="button" role="tab" aria-selected={pane === "work"} onClick={() => setPane("work")}>
          Campaign
        </button>
        <button type="button" role="tab" aria-selected={pane === "agents"} onClick={() => setPane("agents")}>
          Agents
        </button>
        <button type="button" role="tab" aria-selected={pane === "verdict"} onClick={() => setPane("verdict")}>
          Verdict
        </button>
      </div>
    ) : null;

  const agentPane = (
    <section className="critic">
      <h2>Agents</h2>
      <p className="hint">What each agent returned on this run.</p>
      {run ? <AgentInfo run={run} /> : <p className="hint">None yet.</p>}
    </section>
  );

  const verdictPane = <VerdictPanel run={run} />;

  return (
    <main className="shell">
      <header className="topbar">
        <p className="wordmark">
          <span className="badge">C</span>
          Creative<span>Studio</span>
        </p>
        <p className={`status-pill${pill.ok ? " ok" : ""}`}>
          <i />
          {pill.text}
        </p>
      </header>
      {screen === "passcode" ? (
        <form className="gate" onSubmit={submitPasscode}>
          <p className="eyebrow">Passcode</p>
          <h1>
            Enter the <em>passcode</em>
          </h1>
          <p className="lede">The studio stays closed until this matches.</p>
          <label htmlFor="passcode">Passcode</label>
          <input
            id="passcode"
            name="passcode"
            type="password"
            autoComplete="current-password"
            value={passcode}
            onChange={(event) => setPasscode(event.target.value)}
            required
          />
          {error ? (
            <p className="error" role="alert">
              {error}
            </p>
          ) : null}
          <button className="primary" type="submit">
            Continue
          </button>
        </form>
      ) : null}
      {screen === "form" ? (
        <>
          <section className="hero">
            <p className="eyebrow">New campaign</p>
            <h1>
              One brief, one <em>brand</em>
            </h1>
            <p className="lede">Trends, captions, and an image, then a page in Notion.</p>
          </section>
          <div className="workspace">
            <form className="brief" onSubmit={startRun}>
              <h2>Brief</h2>
              <p className="hint">The agents use every field you fill in.</p>
              <label htmlFor="brand">Brand</label>
              <input id="brand" name="brand" value={form.brand} onChange={(event) => updateForm("brand", event.target.value)} />
              <label htmlFor="product">Product</label>
              <input id="product" name="product" value={form.product} onChange={(event) => updateForm("product", event.target.value)} />
              <label htmlFor="audience">Audience</label>
              <textarea id="audience" name="audience" rows={3} value={form.audience} onChange={(event) => updateForm("audience", event.target.value)} />
              <label htmlFor="voice">Voice</label>
              <input id="voice" name="voice" value={form.voice} onChange={(event) => updateForm("voice", event.target.value)} />
              <label htmlFor="banned_words">Banned words</label>
              <input
                id="banned_words"
                name="banned_words"
                value={form.banned_words}
                onChange={(event) => updateForm("banned_words", event.target.value)}
              />
              <div className="pair">
                <div>
                  <label htmlFor="launch_date">Launch date</label>
                  <input
                    id="launch_date"
                    name="launch_date"
                    type="date"
                    value={form.launch_date}
                    onChange={(event) => updateForm("launch_date", event.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="image_count">Images</label>
                  <input id="image_count" name="image_count" value="1" readOnly />
                </div>
              </div>
              {error ? (
                <p className="error" role="alert">
                  {error}
                </p>
              ) : null}
              <button className="primary" type="submit">
                Start
              </button>
              <div className="actions">
                <button className="ghost" type="button" onClick={openPast}>
                  Past runs
                </button>
              </div>
            </form>
            <section className="panel">
              <h2>Campaign</h2>
              <p className="hint">The image, captions, and trends show up here when the run finishes.</p>
            </section>
          </div>
        </>
      ) : null}
      {screen === "progress" ? (
        <>
          <section className="hero">
            <p className="eyebrow">In progress</p>
            <h1>
              Round <em>{view.round}</em>
            </h1>
            <p className="lede">Each step lights up when that agent is working.</p>
          </section>
          {track}
          {sectionTabs}
          {pane === "agents" ? (
            agentPane
          ) : pane === "verdict" ? (
            verdictPane
          ) : (
            <>
              {run ? <ReadOnlyBrief values={formFromRun(run)} horizontal /> : null}
              <section className="critic">
                {error ? (
                  <p className="error" role="alert">
                    {error}
                  </p>
                ) : null}
                {view.outcome ? <p className="outcome">{view.outcome}</p> : null}
                {view.run_status === "cancelled" ? <p className="outcome">cancelled</p> : null}
                {run ? (
                  <div className="actions">
                    <button className="ghost" type="button" onClick={cancelRun} disabled={cancelling}>
                      {cancelling ? "Cancelling" : "Cancel"}
                    </button>
                  </div>
                ) : null}
              </section>
            </>
          )}
        </>
      ) : null}
      {screen === "review" && run ? (
        <>
          <section className="hero">
            <p className="eyebrow">Review</p>
            <h1>{brandOf(run)}</h1>
            <p className="lede">
              {run.blocked_word
                ? `A caption contains the banned word ${run.blocked_word}.`
                : canApprove(run)
                  ? "The critic approved this run. Approve it to create the Notion page."
                  : run.verdict?.feedback || run.outcome || "The critic has not approved this run."}
            </p>
          </section>
          {track}
          {sectionTabs}
          {pane === "agents" ? (
            agentPane
          ) : pane === "verdict" ? (
            verdictPane
          ) : (
          <section className="critic">
            {error ? (
              <p className="error" role="alert">
                {error}
              </p>
            ) : null}
            <h2>Image</h2>
            <CampaignImage run={run} />
            <ul className="stack">
              {(run.captions || []).map((caption) => (
                <li key={caption}>
                  <p className="caption">{caption}</p>
                </li>
              ))}
            </ul>
            {canApprove(run) ? (
              <button className="primary" type="button" onClick={approveRun}>
                Approve
              </button>
            ) : null}
            {run.run_status !== "cancelled" && run.round < 5 ? (
              <>
                <label htmlFor="send-note">Note</label>
                <textarea id="send-note" rows={3} value={note} onChange={(event) => setNote(event.target.value)} />
                <div className="actions">
                  <button className="ghost" type="button" onClick={() => sendBack("copy")} disabled={!note.trim()}>
                    Send to copywriter
                  </button>
                  {run.skip_images ? null : (
                    <button className="ghost" type="button" onClick={() => sendBack("image")} disabled={!note.trim()}>
                      Send to designer
                    </button>
                  )}
                </div>
              </>
            ) : null}
            <div className="actions">
              <button className="ghost" type="button" onClick={editRun}>
                Edit and rerun
              </button>
              <button className="ghost" type="button" onClick={cancelRun} disabled={cancelling}>
                {cancelling ? "Cancelling" : "Cancel"}
              </button>
            </div>
          </section>
          )}
        </>
      ) : null}
      {screen === "results" && run ? (
        <>
          <section className="hero">
            <p className="eyebrow">Campaign</p>
            <h1>{brandOf(run)}</h1>
            <p className="lede">{resultLine(run)}</p>
          </section>
          {track}
          {sectionTabs}
          {pane === "agents" ? (
            agentPane
          ) : pane === "verdict" ? (
            verdictPane
          ) : (
          <div className="workspace">
            <section className="side">
              <ReadOnlyBrief values={formFromRun(run)} />
              {error ? (
                <p className="error" role="alert">
                  {error}
                </p>
              ) : null}
              {run.notion_page_url ? (
                <a className="primary" href={run.notion_page_url}>
                  Open in Notion
                </a>
              ) : (
                <button className="primary" type="button" disabled>
                  Open in Notion
                </button>
              )}
              <div className="actions">
                <button className="ghost" type="button" onClick={editRun}>
                  Edit and rerun
                </button>
                <button className="ghost" type="button" onClick={openPast}>
                  Past runs
                </button>
              </div>
            </section>
            <section className="panel">
              <h2>Image</h2>
              <CampaignImage run={run} />
              <h2>Captions</h2>
              <ul className="stack">
                {(run.captions || []).map((caption, index) => (
                  <li key={caption}>
                    <p className="caption">{caption}</p>
                    <button className="quiet" type="button" onClick={() => copyCaption(caption, index)}>
                      {copied === index ? "Copied" : "Copy"}
                    </button>
                  </li>
                ))}
              </ul>
              <h2>Trends</h2>
              {run.insights && run.insights.length ? (
                <ul className="stack">
                  {run.insights.map((trend, index) => {
                    const item = trendOf(trend);
                    return (
                      <li key={`${index}-${item.url || item.text}`}>
                        {item.url ? <a href={item.url}>{item.text}</a> : item.text}
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p className="hint">None yet.</p>
              )}
            </section>
          </div>
          )}
        </>
      ) : null}
      {screen === "past" ? (
        <section className="gate wide">
          <p className="eyebrow">Archive</p>
          <h1>Past runs</h1>
          <div className="actions">
            <button className="ghost" type="button" onClick={() => { setForm(blank); setScreen("form"); }}>
              New campaign
            </button>
          </div>
          {error ? (
            <p className="error" role="alert">
              {error}
            </p>
          ) : null}
          {past.length ? (
            <ul className="past">
              <li className="past-head" aria-hidden="true">
                <span>Brand</span>
                <span>Result</span>
                <span>Estimate</span>
              </li>
              {past.map((item) => (
                <li key={item.id}>
                  <button className="past-row" type="button" onClick={() => openRun(item)}>
                    <span>{brandOf(item)}</span>
                    <span>{item.run_status === "cancelled" ? "cancelled" : item.outcome || "—"}</span>
                    <span>{costOf(item)}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="hint">No runs yet.</p>
          )}
        </section>
      ) : null}
    </main>
  );
}
