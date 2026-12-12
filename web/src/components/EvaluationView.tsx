"use client";

import { useState } from "react";
import { api, saveFile, type EvalCaseResult, type EvalRunSummary } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorNotice,
  Icon,
  Skeleton,
  errorMessage,
  formatDateTime,
  inputClass,
  plural,
  useAsync,
} from "./ui";

const CONFIGS: Record<string, string> = {
  bm25: "Keyword only (BM25)",
  dense: "Similarity only",
  hybrid: "Combined",
  hybrid_rerank: "Combined + rerank",
};

const METRICS: { key: string; label: string; help: string; latency?: boolean }[] = [
  { key: "answer_accuracy", label: "Correct answers", help: "Answerable questions answered with every expected fact and a right source" },
  { key: "abstention_recall", label: "Declined correctly", help: "Unanswerable questions the system refused to answer" },
  { key: "recall@5", label: "Recall@5", help: "Expected passages found in the top 5" },
  { key: "mrr", label: "MRR", help: "How high the first right passage ranks" },
  { key: "ndcg@10", label: "nDCG@10", help: "Ranking quality over the top 10" },
  { key: "p95_latency_ms", label: "p95 time", help: "95% of questions finish within this time", latency: true },
];

type Metrics = Record<string, Record<string, number | null>>;

export function EvaluationView() {
  const [configs, setConfigs] = useState(Object.keys(CONFIGS));
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const runs = useAsync(() => api.listEvalRuns(), "runs");
  const completed = (runs.data?.items ?? []).filter((r) => r.status === "completed");
  const run = completed.find((r) => r.id === selectedId) ?? completed[0];

  const start = async () => {
    setRunning(true);
    setRunError(null);
    try {
      const res = await api.startEvalRun(configs);
      setSelectedId(res.id);
    } catch (err) {
      setRunError(errorMessage(err));
    } finally {
      setRunning(false);
      runs.reload();
    }
  };

  return (
    <div>
      <p className="mb-5 max-w-2xl text-ink-2">
        Asks a fixed set of questions about a fictional company, using the same steps that answer your employees, and checks every
        answer. Your own documents are not used or changed.
      </p>

      <Card className="mb-5 flex flex-wrap items-end justify-between gap-4 p-4">
        <fieldset disabled={running}>
          <legend className="text-sm font-semibold">Search methods to compare</legend>
          <div className="mt-1 flex flex-wrap gap-x-5">
            {Object.entries(CONFIGS).map(([id, label]) => (
              <label key={id} className="flex min-h-11 items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={configs.includes(id)}
                  onChange={(e) =>
                    setConfigs((c) => Object.keys(CONFIGS).filter((k) => (k === id ? e.target.checked : c.includes(k))))
                  }
                  className="size-4 accent-accent"
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        <Button variant="primary" busy={running} disabled={configs.length === 0} onClick={start}>
          {running ? "Running…" : "Run quality test"}
        </Button>
      </Card>

      <div className="space-y-5" aria-live="polite">
        {runError ? <ErrorNotice title="The quality test didn’t finish" message={runError} onRetry={start} /> : null}
        {runs.error ? (
          <ErrorNotice title="Past runs didn’t load" message={runs.error} onRetry={runs.reload} />
        ) : !runs.data ? (
          <Card>
            <Skeleton label="Loading past tests" rows={6} />
          </Card>
        ) : !run ? (
          <Card>
            <EmptyState title="Not evaluated yet">
              Run the test to see results. If a paid AI model is connected, it is called once per question and method.
            </EmptyState>
          </Card>
        ) : (
          <>
            <Comparison run={run} runs={completed} onSelect={setSelectedId} />
            <Cases key={run.id} run={run} />
          </>
        )}
      </div>
    </div>
  );
}

function Comparison({ run, runs, onSelect }: { run: EvalRunSummary; runs: EvalRunSummary[]; onSelect: (id: string) => void }) {
  const rows = Object.entries((run.metrics?.summary ?? {}) as Metrics);
  const best = Object.fromEntries(
    METRICS.map((m) => {
      const values = rows.map(([, row]) => row[m.key]).filter((v): v is number => v != null);
      return [m.key, m.latency ? Math.min(...values) : Math.max(...values)];
    }),
  );
  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4">
        <div>
          <h2 className="font-semibold">Results</h2>
          <p className="text-sm text-muted">
            {plural(run.case_count, "question")}. Too few to treat small differences as meaningful.
          </p>
        </div>
        <select
          aria-label="Past tests"
          value={run.id}
          onChange={(e) => onSelect(e.target.value)}
          className={`${inputClass} max-w-full`}
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {formatDateTime(r.created_at)}
            </option>
          ))}
        </select>
      </div>
      <div className="scroll-thin overflow-x-auto" tabIndex={0} role="region" aria-label="Results by search method">
        <table className="w-full text-sm">
          <thead className="border-b border-line text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 text-left font-medium">
                Search method
              </th>
              {METRICS.map((m) => (
                <th key={m.key} scope="col" className="px-4 py-2.5 text-right font-medium whitespace-nowrap">
                  {m.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map(([name, row]) => (
              <tr key={name}>
                <th scope="row" className="px-4 py-3 text-left font-medium whitespace-nowrap">
                  {CONFIGS[name] ?? name}
                </th>
                {METRICS.map((m) => {
                  const value = row[m.key];
                  const top = rows.length > 1 && value != null && value === best[m.key];
                  return (
                    <td
                      key={m.key}
                      className={`px-4 py-3 text-right whitespace-nowrap tabular-nums ${top ? "font-bold text-ink" : "text-ink-2"}`}
                    >
                      {value == null ? "—" : m.latency ? `${value.toFixed(0)} ms` : value.toFixed(3)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="grid gap-x-8 gap-y-2 border-t border-line p-4 text-sm sm:grid-cols-2">
        {METRICS.map((m) => (
          <div key={m.key}>
            <dt className="inline font-medium">{m.label}: </dt>
            <dd className="inline text-muted">{m.help}.</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function outcome(c: EvalCaseResult): string {
  if (c.answerable === false) return c.abstained ? "Declined, as it should" : "Answered, but should have declined";
  if (c.abstained) return "Declined, but the documents cover it";
  return c.correct ? "Answered correctly" : "Missed a fact or the right source";
}

function Cases({ run }: { run: EvalRunSummary }) {
  const names = run.configuration.split(",");
  const [config, setConfig] = useState(names[names.length - 1]);
  const [failuresOnly, setFailuresOnly] = useState(false);
  const { data, error, reload } = useAsync(() => api.getEvalRunCases(run.id), run.id);
  const all = (data?.items ?? []).filter((c) => !c.configuration || c.configuration === config);
  const shown = failuresOnly ? all.filter((c) => !c.correct) : all;

  const exportRun = () =>
    saveFile(
      new Blob([JSON.stringify({ run, cases: data?.items }, null, 2)], { type: "application/json" }),
      `evaluation-${run.id.slice(0, 8)}.json`,
    );

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
        <h2 className="mr-auto font-semibold">Question by question</h2>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={failuresOnly}
            onChange={(e) => setFailuresOnly(e.target.checked)}
            className="size-4 accent-accent"
          />
          Failures only
        </label>
        <select aria-label="Search method" value={config} onChange={(e) => setConfig(e.target.value)} className={inputClass}>
          {names.map((n) => (
            <option key={n} value={n}>
              {CONFIGS[n] ?? n}
            </option>
          ))}
        </select>
        <Button disabled={!data} onClick={exportRun}>
          <Icon name="download" size={16} />
          Export
        </Button>
      </div>
      {error ? (
        <div className="p-4">
          <ErrorNotice title="The questions didn’t load" message={error} onRetry={reload} />
        </div>
      ) : !data ? (
        <Skeleton label="Loading questions" rows={6} />
      ) : shown.length === 0 ? (
        <EmptyState title={failuresOnly ? "No failures" : "No questions stored"}>
          {failuresOnly ? "Every question passed with this search method." : "This run has no question-level results."}
        </EmptyState>
      ) : (
        <ul className="divide-y divide-line">
          {shown.map((c, i) => (
            <li
              key={`${c.case_id}-${i}`}
              className="flex flex-col gap-2 p-4 sm:flex-row sm:items-start sm:justify-between sm:gap-6"
            >
              <div className="min-w-0 text-sm">
                <p className="font-medium">{c.question}</p>
                <p className="text-muted">{outcome(c)}</p>
                {c.answer ? <p className="mt-1 line-clamp-2 text-ink-2">{c.answer}</p> : null}
              </div>
              <div className="shrink-0">{c.correct ? <Badge tone="ok">Pass</Badge> : <Badge tone="danger">Fail</Badge>}</div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
