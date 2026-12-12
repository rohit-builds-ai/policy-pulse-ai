"use client";

import { useState, type ReactNode } from "react";
import { api, type Insights, type ManagedDocument } from "@/lib/api";
import { AnswerEditor } from "./AnswerEditor";
import {
  Button,
  Card,
  ErrorNotice,
  Icon,
  Skeleton,
  errorMessage,
  formatCalendarDate,
  formatDay,
  inputClass,
  plural,
  useAsync,
  useToast,
} from "./ui";

const RANGES = [7, 30, 90];

export function OverviewView({ go, refresh, setupPaused }: { go: (to: string) => void; refresh: () => void; setupPaused: boolean }) {
  const [days, setDays] = useState(30);
  const [gap, setGap] = useState<{ question: string; open: boolean }>({ question: "", open: false });
  const { data, error, loading, reload } = useAsync(() => api.insights(days), String(days));
  const toast = useToast();

  const dismiss = async (question: string) => {
    try {
      await api.dismissGap(question);
      reload();
    } catch (err) {
      toast(errorMessage(err));
    }
  };

  return (
    <div>
      {setupPaused ? <ResumeSetup refresh={refresh} /> : <Checklist go={go} />}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-xl text-ink-2">What people ask, and where the policies fall short. Nobody is named, and sensitive questions are left out.</p>
        <select aria-label="Period" value={days} onChange={(e) => setDays(Number(e.target.value))} className={inputClass}>
          {RANGES.map((d) => (
            <option key={d} value={d}>
              Last {d} days
            </option>
          ))}
        </select>
      </div>

      {error ? (
        <div className="mb-5">
          <ErrorNotice title="The overview didn’t load" message={error} onRetry={reload} />
        </div>
      ) : null}
      {!data ? (
        error ? null : (
          <Card>
            <Skeleton label="Loading the overview" rows={8} />
          </Card>
        )
      ) : (
        <div className={`space-y-6 transition-opacity ${loading ? "opacity-60" : ""}`}>
          <Figures data={data} go={go} />
          <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div className="space-y-6">
              <Panel title="Unanswered questions" empty={data.gaps.length === 0 ? "No open gaps in this period." : null}>
                {data.gaps.map((g) => (
                  <li key={g.question} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3">
                    <p className="min-w-0 flex-1 basis-56">
                      <span className="block font-medium break-words">{g.question}</span>
                      <span className="block text-sm text-muted">
                        Asked {g.count === 1 ? "once" : `${g.count} times`}, last {formatDay(g.last_asked).toLowerCase()}
                      </span>
                    </p>
                    <Button onClick={() => setGap({ question: g.question, open: true })}>Write an answer</Button>
                    <Button variant="ghost" aria-label={`Dismiss “${g.question}”`} onClick={() => dismiss(g.question)}>
                      Dismiss
                    </Button>
                  </li>
                ))}
              </Panel>
              <QuestionChart series={data.series} />
            </div>
            <div className="space-y-6">
              <Panel title="Policies to review" empty={data.review_due.length === 0 ? "Nothing is due in the next 30 days. Set review dates on Documents." : null}>
                {data.review_due.map((d) => (
                  <li key={d.id}>
                    <button type="button" onClick={() => go("documents")} className="flex min-h-12 w-full items-center justify-between gap-4 px-5 py-2.5 text-left transition hover:bg-surface-2">
                      <span className="min-w-0 font-medium break-words">{d.title}</span>
                      <span className="shrink-0 text-sm text-warn">{formatCalendarDate(d.review_on)}</span>
                    </button>
                  </li>
                ))}
              </Panel>
              <Panel title="Rated unhelpful" empty={data.complaints.length === 0 ? "No answer was rated unhelpful." : null}>
                {data.complaints.map((c, i) => (
                  <li key={i} className="px-5 py-3">
                    <p className="font-medium break-words">{c.question}</p>
                    <p className="line-clamp-2 text-sm text-muted">{c.answer.replace(/\s*\[\d+\]/g, "")}</p>
                    {c.comment ? <p className="mt-1 text-sm break-words">“{c.comment}”</p> : null}
                  </li>
                ))}
              </Panel>
              <Panel title="Most used sources" empty={data.top_documents.length === 0 ? "No answers yet." : null}>
                {data.top_documents.map((d) => (
                  <li key={d.id} className="flex min-h-12 items-center justify-between gap-4 px-5 py-2.5">
                    <span className="min-w-0 break-words">{d.title}</span>
                    <span className="shrink-0 text-sm text-muted">{plural(d.count, "answer")}</span>
                  </li>
                ))}
              </Panel>
            </div>
          </div>
        </div>
      )}

      <AnswerEditor
        key={gap.question}
        question={gap.question}
        open={gap.open}
        onClose={() => setGap((g) => ({ ...g, open: false }))}
        onPublished={() => {
          reload();
          refresh();
        }}
      />
    </div>
  );
}

/** First steps, shown until the workspace has its own policies and people. */
function ResumeSetup({ refresh }: { refresh: () => void }) {
  const toast = useToast();
  const resume = () => api.assistant.setStatus("active").then(refresh, (err) => toast(errorMessage(err)));
  return (
    <Card className="mb-8 flex flex-wrap items-center justify-between gap-4 p-5">
      <div>
        <h2 className="font-semibold">Setup isn’t finished</h2>
        <p className="text-sm text-muted">The assistant kept everything from last time.</p>
      </div>
      <Button variant="primary" onClick={resume}>
        Continue setup
      </Button>
    </Card>
  );
}

function Checklist({ go }: { go: (to: string) => void }) {
  const documents = useAsync(() => api.listDocuments<ManagedDocument>(), "checklist-documents");
  const people = useAsync(api.people, "checklist-people");
  if (!documents.data || !people.data) return null;
  const steps = [
    {
      done: documents.data.items.some((d) => d.source === "uploaded" && d.status === "indexed"),
      label: "Add your own policies",
      to: "documents",
    },
    { done: !documents.data.items.some((d) => d.source === "sample"), label: "Remove the sample policies", to: "documents" },
    { done: people.data.items.length > 1, label: "Invite your people", to: "people" },
  ];
  if (steps.every((s) => s.done)) return null;
  return (
    <Card className="mb-8 p-5">
      <h2 className="font-semibold">Get ready for your team</h2>
      <ul className="mt-2 grid gap-x-6 sm:grid-cols-3">
        {steps.map((s) => (
          <li key={s.label}>
            {s.done ? (
              <p className="flex min-h-11 items-center gap-2.5 text-muted">
                <Icon name="check" className="text-ok" />
                <span>
                  {s.label}
                  <span className="sr-only">: done</span>
                </span>
              </p>
            ) : (
              <button type="button" onClick={() => go(s.to)} className="flex min-h-11 items-center gap-2.5 text-left font-medium text-accent hover:underline">
                <span aria-hidden className="size-4.5 shrink-0 rounded-full border-2 border-line-strong" />
                {s.label}
              </button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Figures({ data, go }: { data: Insights; go: (to: string) => void }) {
  const rated = data.helpful + data.unhelpful;
  const share = (part: number, whole: number) => (whole ? `${Math.round((part / whole) * 100)}%` : "—");
  const figures: [label: string, value: string, note: ReactNode][] = [
    ["Questions asked", data.questions.toLocaleString(), `in ${data.days} days`],
    ["Answered from policies", share(data.answered, data.questions), data.questions ? `${data.answered} of ${data.questions}` : "No questions yet"],
    ["Rated helpful", share(data.helpful, rated), rated ? `${data.helpful} of ${plural(rated, "rating")}` : "No ratings yet"],
    [
      "Waiting for HR",
      data.waiting.toLocaleString(),
      <button key="inbox" type="button" onClick={() => go("inbox")} className="-my-3 min-h-11 font-medium text-accent hover:underline">
        Open inbox
      </button>,
    ],
  ];
  return (
    <Card>
      <dl className="grid grid-cols-2 lg:grid-cols-4">
        {figures.map(([label, value, note]) => (
          <div key={label} className="p-5">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="mt-1 text-3xl font-semibold">{value}</dd>
            <dd className="text-sm text-muted">{note}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function Panel({ title, empty, children }: { title: string; empty: string | null; children: ReactNode }) {
  return (
    <Card>
      <h2 className="border-b border-line px-5 py-3.5 font-semibold">{title}</h2>
      {empty ? <p className="px-5 py-5 text-muted">{empty}</p> : <ul className="divide-y divide-line">{children}</ul>}
    </Card>
  );
}

/** A round axis top that splits into whole numbers. */
function niceTop(max: number) {
  for (let scale = 1; ; scale *= 10) {
    for (const step of [2, 4, 10]) if (step * scale >= max) return step * scale;
  }
}

/** Questions per day as stacked columns, with the same numbers in a table. */
function QuestionChart({ series }: { series: Insights["series"] }) {
  const [active, setActive] = useState<number | null>(null);
  const top = niceTop(Math.max(...series.map((d) => d.answered + d.declined)));
  const day = active === null ? null : series[active];
  const label = (date: string) => new Date(`${date}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  const ticks = [0, Math.floor((series.length - 1) / 2), series.length - 1];

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="font-semibold">Questions per day</h2>
        <ul className="flex gap-4 text-sm text-ink-2">
          <li className="flex items-center gap-2">
            <span aria-hidden className="size-3 rounded-[3px] bg-chart-1" />
            Answered
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden className="size-3 rounded-[3px] bg-chart-2" />
            Not covered
          </li>
        </ul>
      </div>
      <div className="mt-5 flex gap-2">
        <div aria-hidden className="flex h-44 flex-col justify-between text-right text-xs text-muted tabular-nums">
          {[top, top / 2, 0].map((t) => (
            <span key={t} className="-my-2">
              {t.toLocaleString()}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            role="group"
            tabIndex={0}
            aria-label="Questions per day. Use the left and right arrow keys to read each day."
            className="relative flex h-44"
            onMouseLeave={() => setActive(null)}
            onBlur={() => setActive(null)}
            onFocus={() => setActive((i) => i ?? series.length - 1)}
            onKeyDown={(e) => {
              const step = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
              if (!step) return;
              e.preventDefault();
              setActive((i) => Math.min(series.length - 1, Math.max(0, (i ?? series.length - 1) + step)));
            }}
          >
            {[0, 50, 100].map((y) => (
              <span key={y} aria-hidden className="absolute inset-x-0 h-px bg-line" style={{ top: `${y}%` }} />
            ))}
            {series.map((d, i) => (
              <div
                key={d.date}
                onMouseEnter={() => setActive(i)}
                className={`relative flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-0.5 px-px ${active === i ? "bg-surface-muted/70" : ""}`}
              >
                {d.declined ? (
                  <span className="w-full max-w-6 rounded-t-[4px] bg-chart-2" style={{ height: `${(d.declined / top) * 100}%` }} />
                ) : null}
                {d.answered ? (
                  <span
                    className={`w-full max-w-6 bg-chart-1 ${d.declined ? "" : "rounded-t-[4px]"}`}
                    style={{ height: `${(d.answered / top) * 100}%` }}
                  />
                ) : null}
              </div>
            ))}
            {day && active !== null ? (
              <div
                className="pointer-events-none absolute top-0 z-10 w-36 rounded-sm border border-line bg-surface p-2.5 text-sm shadow-lg"
                style={active < series.length / 2 ? { left: `${((active + 1) / series.length) * 100}%` } : { right: `${(1 - active / series.length) * 100}%` }}
              >
                <p className="text-muted">{label(day.date)}</p>
                <p>
                  <strong className="font-semibold">{day.answered}</strong> answered
                </p>
                <p>
                  <strong className="font-semibold">{day.declined}</strong> not covered
                </p>
              </div>
            ) : null}
          </div>
          <div aria-hidden className="mt-2 flex justify-between text-xs text-muted">
            {ticks.map((i) => (
              <span key={i}>{label(series[i].date)}</span>
            ))}
          </div>
        </div>
      </div>
      <p role="status" className="sr-only">
        {day ? `${label(day.date)}: ${day.answered} answered, ${day.declined} not covered` : ""}
      </p>
      <details className="group mt-3">
        <summary className="flex min-h-11 list-none items-center gap-2 text-sm font-medium text-muted hover:text-ink">
          <Icon name="chevron" size={14} className="transition-transform group-open:rotate-90" />
          Show as a table
        </summary>
        <table className="w-full text-sm">
          <thead className="text-left text-muted">
            <tr>
              <th scope="col" className="py-1.5 font-medium">Day</th>
              <th scope="col" className="py-1.5 text-right font-medium">Answered</th>
              <th scope="col" className="py-1.5 text-right font-medium">Not covered</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line tabular-nums">
            {series
              .filter((d) => d.answered + d.declined > 0)
              .map((d) => (
                <tr key={d.date}>
                  <td className="py-1.5">{label(d.date)}</td>
                  <td className="py-1.5 text-right">{d.answered}</td>
                  <td className="py-1.5 text-right">{d.declined}</td>
                </tr>
              ))}
          </tbody>
        </table>
        <p className="pt-2 text-sm text-muted">Days without questions are left out. Days are in UTC.</p>
      </details>
    </Card>
  );
}
