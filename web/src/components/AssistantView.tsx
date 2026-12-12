"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { api, inviteUrl, type AssistantFact, type AssistantLog, type AssistantState, type AssistantTest, type Me, type PersonWithLink } from "@/lib/api";
import { BrandMark } from "./Entry";
import { Button, Card, ErrorNotice, Field, Icon, IconButton, Notice, Skeleton, errorMessage, inputClass, plural, useToast } from "./ui";

const EMAIL = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g;
const GAPS_SHOWN = 3;
const ACCEPT = ".pdf,.docx,.txt";
const input = `${inputClass} w-full`;
const withoutMarkers = (answer: string) => answer.replace(/\s*\[\d+\]/g, "");

/** Runs something that returns the assistant's new state, then lets it work until it needs someone. */
type Act = (action: () => Promise<AssistantState>) => Promise<boolean>;

/** The first visit: the assistant sets the workspace up, and asks only for what it cannot find. */
export function AssistantView({ me, onLeave }: { me: Me; onLeave: () => void }) {
  const [state, setState] = useState<AssistantState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState<string | null>(null);
  const [rejected, setRejected] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const working = useRef(false);
  const queue = useRef<{ action: () => Promise<AssistantState>; resolve: (ok: boolean) => void }[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);

  const act: Act = useCallback(
    (action) =>
      new Promise((resolve) => {
        queue.current.push({ action, resolve });
        if (working.current) return; // picked up between two steps
        working.current = true;
        setBusy(true);
        setError(null);
        void (async () => {
          let running = false;
          while (queue.current.length || running) {
            const job = queue.current.shift();
            try {
              const next = await (job?.action ?? api.assistant.step)();
              setState(next);
              running = next.running;
              job?.resolve(true);
            } catch (err) {
              setError(errorMessage(err));
              if (!job) running = false;
              job?.resolve(false);
            }
          }
          working.current = false;
          setBusy(false);
        })();
      }),
    [],
  );

  useEffect(() => {
    // Deferred, so a remount in development does not start twice.
    const timer = setTimeout(() => void act(api.assistant.state));
    return () => clearTimeout(timer);
  }, [act]);

  useEffect(() => {
    document.title = "Setup · Policy Pulse";
  }, []);

  // Follow the conversation, and hand the keyboard to whatever is needed next.
  const size = state ? state.log.length + state.tests.length : 0;
  const waiting = state?.running ? "" : (state?.waiting ?? "");
  const before = useRef("");
  useEffect(() => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // While it works, follow the work. When it needs something, start at what it said.
    const target = waiting ? [...document.querySelectorAll("[data-said]")].at(-1) : endRef.current;
    if (size > 1) target?.scrollIntoView({ block: waiting ? "start" : "end", behavior: calm ? "auto" : "smooth" });
    // Only when the button that was pressed is gone: never take focus from someone typing.
    const lost = document.activeElement === document.body;
    if (lost && waiting && before.current && before.current !== waiting) cardRef.current?.focus({ preventScroll: true });
    if (waiting) before.current = waiting;
  }, [size, waiting, uploading]);

  const addFiles = (files: File[]) =>
    act(async () => {
      const failed: string[] = [];
      for (const [i, file] of files.entries()) {
        setUploading(`Opening ${file.name}${files.length > 1 ? ` (${i + 1} of ${files.length})` : ""}`);
        try {
          await api.uploadDocument(file);
        } catch (err) {
          failed.push(`${file.name}: ${errorMessage(err)}`);
        }
      }
      setUploading(null);
      setRejected(failed);
      return api.assistant.state();
    });

  const leave = async (status: "paused" | "done") => {
    try {
      await api.assistant.setStatus(status);
      window.location.hash = "ask";
      onLeave();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const choose = () => fileRef.current?.click();
  const progress =
    uploading ??
    (state?.running
      ? state.tests.length || state.log.at(-1)?.text.startsWith("Read")
        ? `Asking myself what employees ask: ${state.tests.length} of ${state.test_count}`
        : "Reading your policies"
      : null);

  return (
    <div
      className="flex min-h-dvh flex-col"
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => e.currentTarget.contains(e.relatedTarget as Node) || setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (e.dataTransfer.files.length) void addFiles([...e.dataTransfer.files]);
      }}
    >
      <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 bg-nav px-4 text-nav-ink sm:px-6">
        <p className="flex items-center gap-3 font-semibold">
          <BrandMark />
          Policy Pulse
        </p>
        <button type="button" onClick={() => leave("paused")} className="min-h-11 rounded-sm px-3 text-sm font-medium text-nav-muted transition hover:bg-nav-hover hover:text-nav-ink focus-visible:outline-pen">
          Finish later
        </button>
      </header>

      <div className="grid flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <main className="flex min-w-0 flex-col">
          <div className="mx-auto w-full max-w-2xl flex-1 px-4 pt-8 pb-6 sm:px-6 lg:pt-12">
            <h1 className="font-serif text-4xl leading-tight font-medium text-balance">Let’s get your workspace ready.</h1>
            {!state ? (
              error ? (
                <div className="mt-8">
                  <ErrorNotice title="Setup didn’t open" message={error} onRetry={() => act(api.assistant.state)} />
                </div>
              ) : (
                <Skeleton label="Opening setup" />
              )
            ) : (
              <>
                <div role="log" aria-label="Setup conversation" className="mt-8 space-y-5">
                  {grouped(state.log).map((entries, i) => (
                    <Entries key={i} entries={entries} />
                  ))}
                </div>
                {progress ? (
                  <div role="status" className="mt-5 ml-11">
                    <p className="animate-pulse-soft text-ink-2">{progress}</p>
                    {state.running ? (
                      <div aria-hidden className="mt-2 h-1.5 max-w-xs overflow-hidden rounded-full bg-surface-muted">
                        <div className="h-full rounded-full bg-accent transition-[width] duration-200" style={{ width: `${(state.tests.length / state.test_count) * 100}%` }} />
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {rejected.length ? (
                  <div className="mt-5 sm:ml-11">
                    <Notice tone="warn" title={`${plural(rejected.length, "file")} couldn’t be used`}>
                      <ul>
                        {rejected.map((r) => (
                          <li key={r} className="break-words">
                            {r}
                          </li>
                        ))}
                      </ul>
                    </Notice>
                  </div>
                ) : null}
                {error ? (
                  <div className="mt-5 sm:ml-11">
                    <ErrorNotice title="That didn’t work" message={error} onRetry={state.running ? () => act(api.assistant.step) : undefined} />
                  </div>
                ) : null}
                {waiting && !uploading ? (
                  <div ref={cardRef} key={waiting} tabIndex={-1} className="animate-rise mt-5 space-y-4 outline-none sm:ml-11">
                    {waiting === "policies" ? (
                      <PoliciesCard busy={busy} dragging={dragging} maxMb={me.max_upload_mb} choose={choose} act={act} />
                    ) : waiting === "plan" ? (
                      <PlanCard key={JSON.stringify(state.plan)} state={state} busy={busy} act={act} />
                    ) : waiting === "gaps" ? (
                      <GapsCard state={state} busy={busy} act={act} choose={choose} />
                    ) : waiting === "people" ? (
                      <PeopleCard key={state.draft_emails.join()} drafts={state.draft_emails} google={me.google} busy={busy} act={act} setState={setState} />
                    ) : (
                      <Button variant="primary" onClick={() => leave("done")} className="text-base">
                        Open your workspace
                        <Icon name="arrow" />
                      </Button>
                    )}
                    {waiting !== "policies" && state.tests.length ? <TestResults tests={state.tests} busy={busy} act={act} /> : null}
                  </div>
                ) : null}
                <div ref={endRef} className="scroll-mb-28" />
              </>
            )}
          </div>
          {state ? <Composer busy={busy} choose={choose} act={act} model={state.model} /> : null}
          <input
            ref={fileRef}
            type="file"
            multiple
            accept={ACCEPT}
            aria-label="Choose policies"
            className="sr-only"
            tabIndex={-1}
            onChange={(e) => {
              const files = [...(e.target.files ?? [])];
              e.target.value = "";
              if (files.length) void addFiles(files);
            }}
          />
        </main>
        {state ? <SoFar state={state} /> : null}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------- conversation */

/** Consecutive pieces of work read as one list. */
function grouped(log: AssistantLog[]) {
  const groups: AssistantLog[][] = [];
  for (const entry of log) {
    const last = groups.at(-1);
    if (entry.kind === "did" && last?.[0].kind === "did") last.push(entry);
    else groups.push([entry]);
  }
  return groups;
}

function Entries({ entries }: { entries: AssistantLog[] }) {
  const [first] = entries;
  if (first.kind === "user") {
    return (
      <p className="animate-rise ml-auto w-fit max-w-[85%] rounded-lg bg-accent-soft px-4 py-2.5 break-words whitespace-pre-wrap">
        <span className="sr-only">You: </span>
        {first.text}
      </p>
    );
  }
  if (first.kind === "did") {
    return (
      <ul className="ml-11 space-y-2">
        {entries.map((e, i) => (
          <li key={i} className="animate-rise flex gap-2.5 text-sm">
            <Icon name="check" size={16} className="mt-0.5 text-ok" />
            <span className="min-w-0 break-words">
              <span className="font-medium">{e.text}</span>
              {e.detail ? <span className="text-muted"> · {e.detail}</span> : null}
            </span>
          </li>
        ))}
      </ul>
    );
  }
  return (
    <div data-said className="animate-rise flex scroll-mt-24 gap-3">
      <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-nav">
        <BrandMark size={18} />
      </span>
      {first.kind === "answer" ? (
        <figure className="min-w-0 pt-0.5">
          <blockquote className="font-serif text-xl leading-relaxed break-words">{withoutMarkers(first.text)}</blockquote>
          <figcaption className="mt-1 text-sm text-muted">From {first.detail}</figcaption>
        </figure>
      ) : (
        <p className="min-w-0 pt-1 text-base break-words">{first.text}</p>
      )}
    </div>
  );
}

function Composer({ busy, choose, act, model }: { busy: boolean; choose: () => void; act: Act; model: boolean }) {
  const [text, setText] = useState("");
  const send = async () => {
    const message = text.trim();
    if (!message) return;
    setText("");
    // Put it back if it failed, unless something new was typed meanwhile.
    if (!(await act(() => api.assistant.message(message)))) setText((now) => now || message);
  };
  return (
    <div className="sticky bottom-0 z-10 border-t border-line bg-canvas px-4 py-3 sm:px-6">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
        className="mx-auto flex max-w-2xl items-center gap-1 rounded-md border border-line-strong bg-surface p-1 focus-within:border-accent"
      >
        <IconButton icon="upload" label="Add policies" onClick={choose} disabled={busy} />
        <input
          aria-label="Message the assistant"
          value={text}
          maxLength={4000}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask a policy question, or tell me what to change"
          className="min-h-11 min-w-0 flex-1 bg-transparent px-1 text-base text-ellipsis outline-none placeholder:text-faint"
        />
        <IconButton type="submit" icon="send" label="Send" disabled={!text.trim()} className="disabled:opacity-40" />
      </form>
      {model ? <p className="mx-auto mt-1.5 max-w-2xl text-sm text-muted">Messages and policy passages are sent to your AI provider.</p> : null}
    </div>
  );
}

/* ------------------------------------------------------------ what it needs */

function PoliciesCard({ busy, dragging, maxMb, choose, act }: { busy: boolean; dragging: boolean; maxMb: number; choose: () => void; act: Act }) {
  return (
    <>
      <div className={`rounded-md border-2 border-dashed px-6 py-10 text-center transition ${dragging ? "border-accent bg-accent-soft" : "border-line-strong bg-surface"}`}>
        <p className="text-lg font-semibold">Drop your policies here</p>
        <p className="mt-1 text-sm text-muted">PDF, Word or text, up to {maxMb} MB each. Handbooks work well.</p>
        <Button variant="primary" onClick={choose} disabled={busy} className="mt-5">
          Choose files
        </Button>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => act(api.assistant.samples)} disabled={busy}>
          Try it with sample policies
        </Button>
        <Button variant="ghost" onClick={() => act(api.assistant.skip)} disabled={busy}>
          Add policies later
        </Button>
      </div>
    </>
  );
}

/** The line a fact was read from, with the fact marked as in any other answer. */
function Evidence({ fact }: { fact: AssistantFact }) {
  if (!fact.quote) return fact.source ? <p className="mt-1 text-sm text-muted">From {fact.source}</p> : null;
  const at = fact.quote.toLowerCase().indexOf(fact.value.toLowerCase());
  const end = at + fact.value.length;
  return (
    <p className="mt-1 text-sm text-muted">
      {fact.source}:{" "}
      <q className="font-serif text-base text-ink-2">
        {at < 0 ? (
          fact.quote
        ) : (
          <>
            {fact.quote.slice(0, at)}
            <mark className="rounded-xs bg-mark px-0.5 text-ink">{fact.quote.slice(at, end)}</mark>
            {fact.quote.slice(end)}
          </>
        )}
      </q>
    </p>
  );
}

/** Something found, to confirm at a glance. It becomes a field only when it is missing or wrong. */
function Finding({ label, fact, type = "text", value, onChange }: { label: string; fact: AssistantFact; type?: "text" | "email"; value: string; onChange: (v: string) => void }) {
  const [editing, setEditing] = useState(!fact.value);
  if (editing) {
    return (
      <div className="py-4">
        <Field label={label} hint={fact.value ? undefined : "I couldn’t find this, so I need it from you."}>
          {(id, hint) => (
            <input id={id} aria-describedby={hint} type={type} required maxLength={120} autoFocus={Boolean(fact.value)} value={value} onChange={(e) => onChange(e.target.value)} className={input} />
          )}
        </Field>
      </div>
    );
  }
  return (
    <div className="flex items-start justify-between gap-4 py-4">
      <div className="min-w-0">
        <p className="text-sm text-muted">{label}</p>
        <p className="text-lg font-semibold break-words">{value}</p>
        <Evidence fact={fact} />
      </div>
      <Button variant="ghost" aria-label={`Change ${label.toLowerCase()}`} onClick={() => setEditing(true)} className="-mr-2">
        Change
      </Button>
    </div>
  );
}

function PlanCard({ state, busy, act }: { state: AssistantState; busy: boolean; act: Act }) {
  const plan = state.plan!;
  const [company, setCompany] = useState(plan.company.value);
  const [contact, setContact] = useState(plan.hr_contact.value);
  const [name, setName] = useState(plan.name);
  const [reminders, setReminders] = useState(true);
  const own = state.documents.some((d) => d.source === "uploaded" && d.in_use);
  return (
    <Card className="px-5 pt-1 pb-5">
      <form
        className="divide-y divide-line"
        onSubmit={(e) => {
          e.preventDefault();
          void act(() => api.assistant.approve({ name, company, hr_contact: contact, reminders: own && reminders }));
        }}
      >
        <Finding label="Company" fact={plan.company} value={company} onChange={setCompany} />
        <Finding label="HR contact" type="email" fact={plan.hr_contact} value={contact} onChange={setContact} />
        <Finding label="Your name" fact={{ value: plan.name, quote: null, source: plan.name_source }} value={name} onChange={setName} />
        {state.suggestions.length ? (
          <div className="py-4">
            <p className="text-sm text-muted">Suggested to employees on the home page</p>
            <ul className="mt-1.5 space-y-1">
              {state.suggestions.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {own ? (
          <label className="flex gap-3 py-4">
            <input type="checkbox" checked={reminders} onChange={(e) => setReminders(e.target.checked)} className="mt-1 size-4 accent-accent" />
            <span>
              <span className="block font-medium">Remind HR to review each policy</span>
              <span className="block text-sm text-muted">
                {plan.stated_reviews ? `On the date the policy gives (${plural(plan.stated_reviews, "policy", "policies")}), otherwise a year from now.` : "A year from now. You can change each date."}
              </span>
            </span>
          </label>
        ) : null}
        <div className="pt-5">
          <Button type="submit" variant="primary" busy={busy}>
            Looks right, set it up
          </Button>
        </div>
      </form>
    </Card>
  );
}

function AnswerForm({ question, initial = "", busy, act, onDone }: { question: string; initial?: string; busy: boolean; act: Act; onDone?: () => void }) {
  const [text, setText] = useState(initial);
  return (
    <form
      className="mt-2 pb-2"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await act(() => api.assistant.answer(question, text))) onDone?.();
      }}
    >
      <textarea aria-label={`Answer to “${question}”`} required rows={3} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} className={`${input} py-2.5`} />
      <Button type="submit" variant="primary" busy={busy} disabled={!text.trim()} className="mt-2">
        Publish answer
      </Button>
    </form>
  );
}

function GapsCard({ state, busy, act, choose }: { state: AssistantState; busy: boolean; act: Act; choose: () => void }) {
  const gaps = state.tests.filter((t) => !t.answered);
  const draft = state.draft_answer;
  const [picked, setPicked] = useState<string | null>(null);
  const open = draft?.question ?? picked;
  const [all, setAll] = useState(false);
  const shown = gaps.filter((g, i) => all || i < GAPS_SHOWN || g.question === open);
  return (
    <>
      <Card>
        <ul className="divide-y divide-line">
          {shown.map((g) => (
            <li key={g.question} className="px-5 py-2">
              <button
                type="button"
                aria-expanded={open === g.question}
                onClick={() => setPicked(open === g.question ? null : g.question)}
                className="flex min-h-11 w-full items-center justify-between gap-4 text-left font-medium"
              >
                {g.question}
                <Icon name="chevron" size={16} className={`text-muted transition ${open === g.question ? "rotate-90" : ""}`} />
              </button>
              {open === g.question ? <AnswerForm key={draft?.answer} question={g.question} initial={draft?.question === g.question ? draft.answer : ""} busy={busy} act={act} /> : null}
            </li>
          ))}
          {shown.length < gaps.length ? (
            <li className="px-5 py-1">
              <button type="button" onClick={() => setAll(true)} className="min-h-11 text-sm font-medium text-accent hover:underline">
                Show {gaps.length - shown.length} more
              </button>
            </li>
          ) : null}
        </ul>
      </Card>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => act(api.assistant.skip)} disabled={busy}>
          Continue
        </Button>
        <Button variant="ghost" onClick={choose} disabled={busy}>
          <Icon name="upload" size={16} />
          Add a policy
        </Button>
      </div>
    </>
  );
}

function PeopleCard({ drafts, google, busy, act, setState }: { drafts: string[]; google: boolean; busy: boolean; act: Act; setState: (s: AssistantState) => void }) {
  const [text, setText] = useState(drafts.join("\n"));
  const [links, setLinks] = useState<PersonWithLink[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const toast = useToast();
  const emails = [...new Set((text.match(EMAIL) ?? []).map((e) => e.toLowerCase()))];

  const copy = async (value: string, message: string) => {
    try {
      await navigator.clipboard.writeText(value);
      toast(message);
    } catch {
      setProblem("The browser blocked copying. Select the link and copy it yourself.");
    }
  };

  if (links.length) {
    return (
      <Card className="p-5">
        <p className="font-semibold">Copy these now. They won’t be shown again.</p>
        {google ? <p className="mt-1 text-sm text-muted">People whose work email is with Google can also just choose “Continue with Google”, without a link.</p> : null}
        <ul className="mt-3 space-y-3">
          {links.map((p) => (
            <li key={p.id}>
              <label htmlFor={`link-${p.id}`} className="text-sm font-medium break-all">
                {p.email}
              </label>
              <div className="mt-1 flex gap-1">
                <input id={`link-${p.id}`} readOnly value={inviteUrl(p.token)} onFocus={(e) => e.target.select()} className={`${input} text-muted`} />
                <IconButton icon="copy" label={`Copy link for ${p.email}`} onClick={() => copy(inviteUrl(p.token), "Link copied")} />
              </div>
            </li>
          ))}
        </ul>
        {problem ? <p className="mt-3 text-sm text-danger">{problem}</p> : null}
        <div className="mt-5 flex flex-wrap gap-2">
          <Button onClick={() => copy(links.map((p) => `${p.email}\t${inviteUrl(p.token)}`).join("\n"), "All links copied")}>Copy all</Button>
          <Button variant="primary" busy={busy} onClick={() => act(api.assistant.step)}>
            I’ve copied them
          </Button>
        </div>
      </Card>
    );
  }
  return (
    <Card className="p-5">
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setSaving(true);
          setProblem(null);
          try {
            const made = await api.assistant.invite(emails);
            setLinks(made.links);
            // The same card stays on screen: its key does not change until the drafts do.
            setState({ ...made.state, draft_emails: drafts });
          } catch (err) {
            setProblem(errorMessage(err));
          } finally {
            setSaving(false);
          }
        }}
      >
        <Field label="Email addresses" hint="They join as employees. You can make someone an HR admin on the People page.">
          {(id, hint) => <textarea id={id} aria-describedby={hint} rows={4} value={text} onChange={(e) => setText(e.target.value)} className={`${input} py-2.5`} />}
        </Field>
        {problem ? (
          <div className="mt-4">
            <ErrorNotice title="No links made" message={problem} />
          </div>
        ) : null}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="submit" variant="primary" busy={saving || busy} disabled={!emails.length}>
            {emails.length ? `Create ${plural(emails.length, "link")}` : "Create links"}
          </Button>
          <Button variant="ghost" onClick={() => act(api.assistant.skip)} disabled={busy || saving}>
            Invite people later
          </Button>
        </div>
      </form>
    </Card>
  );
}

/** Finding an answer is not the same as finding the right one, so the admin can check each. */
function TestResults({ tests, busy, act }: { tests: AssistantTest[]; busy: boolean; act: Act }) {
  const [fixing, setFixing] = useState<string | null>(null);
  const answered = tests.filter((t) => t.answered);
  if (!answered.length) return null;
  return (
    <details className="group rounded-md border border-line bg-surface">
      <summary className="flex min-h-12 list-none items-center justify-between gap-4 px-5 font-medium [&::-webkit-details-marker]:hidden">
        Check the {plural(answered.length, "answer")} I found
        <Icon name="chevron" size={16} className="text-muted transition group-open:rotate-90" />
      </summary>
      <ul className="divide-y divide-line border-t border-line">
        {answered.map((t) => (
          <li key={t.question} className="px-5 py-3">
            <p className="text-sm font-medium">{t.question}</p>
            <p className="mt-1 font-serif text-lg leading-snug break-words">{withoutMarkers(t.answer)}</p>
            <div className="flex flex-wrap items-center justify-between gap-x-4">
              <p className="text-sm text-muted">{t.title}</p>
              <Button variant="ghost" aria-expanded={fixing === t.question} aria-label={`Correct the answer to “${t.question}”`} onClick={() => setFixing(fixing === t.question ? null : t.question)}>
                Not right?
              </Button>
            </div>
            {fixing === t.question ? <AnswerForm question={t.question} busy={busy} act={act} onDone={() => setFixing(null)} /> : null}
          </li>
        ))}
      </ul>
    </details>
  );
}

/* ---------------------------------------------------------- progress so far */

function SoFar({ state }: { state: AssistantState }) {
  const answered = state.tests.filter((t) => t.answered).length;
  const done = state.tests.length === state.test_count;
  const row = (label: string, value: ReactNode, ready: boolean) => (
    <div className="py-4">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className={`mt-0.5 break-words ${ready ? "font-medium" : "text-muted"}`}>{value}</dd>
    </div>
  );
  return (
    <aside aria-label="Your workspace so far" className="sticky top-16 hidden h-[calc(100dvh-4rem)] overflow-y-auto border-l border-line bg-surface px-6 py-8 lg:block">
      <h2 className="font-semibold">Your workspace so far</h2>
      <dl className="mt-2 divide-y divide-line">
        {row("Company", state.plan?.company.value || "Not known yet", state.plan_done)}
        {row("HR contact", state.plan?.hr_contact.value ?? "Not known yet", state.plan_done)}
        {row(
          "Policies",
          state.documents.length ? (
            <ul className="space-y-1.5">
              {state.documents.map((d) => (
                <li key={d.id} className="animate-rise flex gap-2">
                  <Icon name="documents" size={16} className="mt-1 text-accent" />
                  <span className="min-w-0">
                    {d.title}
                    {d.in_use ? null : <span className="font-normal text-muted"> (replaced, not used)</span>}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            "None yet"
          ),
          state.documents.length > 0,
        )}
        {row("Common questions with an answer", state.tests.length ? `${answered} of ${state.tests.length}${done ? "" : " so far"}` : "Not tested yet", done)}
        {row("People", state.people > 1 ? `You and ${plural(state.people - 1, "other")}` : "Just you", state.people > 1)}
      </dl>
    </aside>
  );
}
