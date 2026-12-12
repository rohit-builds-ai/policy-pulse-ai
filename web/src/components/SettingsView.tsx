"use client";

import { useState, type ReactNode } from "react";
import { api, type Me, type Stats } from "@/lib/api";
import { EvaluationView } from "./EvaluationView";
import { Button, Card, ErrorNotice, Facts, Field, Icon, Skeleton, errorMessage, inputClass, plural, useAsync, useToast } from "./ui";

export function SettingsView({ me, refresh }: { me: Me; refresh: () => void }) {
  const stats = useAsync(api.stats, "stats");
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        <WorkspaceForm me={me} refresh={refresh} />
        {stats.error ? (
          <ErrorNotice title="The service details didn’t load" message={stats.error} onRetry={stats.reload} />
        ) : !stats.data ? (
          <Card>
            <Skeleton label="Loading service details" rows={8} />
          </Card>
        ) : (
          <div className="space-y-6">
            <Privacy stats={stats.data} />
            <Services stats={stats.data} />
          </div>
        )}
      </div>
      <details className="group">
        <summary className="flex min-h-12 list-none items-center gap-2 text-xl font-semibold">
          <Icon name="chevron" className="transition-transform group-open:rotate-90" />
          Answer quality test
        </summary>
        <div className="pt-3">
          <EvaluationView />
        </div>
      </details>
    </div>
  );
}

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <Card className="p-5">
      <h2 className="font-semibold">{title}</h2>
      {note ? <p className="text-sm text-muted">{note}</p> : null}
      <div className="mt-3">{children}</div>
    </Card>
  );
}

function WorkspaceForm({ me, refresh }: { me: Me; refresh: () => void }) {
  const [name, setName] = useState(me.workspace.name);
  const [contact, setContact] = useState(me.workspace.hr_contact ?? "");
  const [suggestions, setSuggestions] = useState(me.workspace.suggestions.join("\n"));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const questions = suggestions.split("\n").map((s) => s.trim()).filter(Boolean);
    if (questions.length > 6) return setError("Keep it to six suggested questions.");
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateWorkspace({ name, hr_contact: contact, suggestions: questions });
      setSuggestions(saved.suggestions.join("\n")); // cleared: shows the ones picked from the policies
      toast("Settings saved");
      refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title="Workspace">
      <form onSubmit={save} className="space-y-4">
        <Field label="Company name">
          {(id) => <input id={id} required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} className={`${inputClass} w-full`} />}
        </Field>
        <Field label="HR contact email" hint="Shown next to sensitive questions, so people can reach a person.">
          {(id, hint) => (
            <input id={id} aria-describedby={hint} type="email" value={contact} onChange={(e) => setContact(e.target.value)} className={`${inputClass} w-full`} />
          )}
        </Field>
        <Field
          label="Suggested questions"
          hint={
            me.workspace.suggestions_own
              ? "Shown on the Ask page. You wrote these, so they stay as they are. Clear the box to have them picked from your policies again."
              : "Shown on the Ask page. Picked from your policies, only where they give an answer, and updated when policies change. Edit them to write your own, one per line, up to six."
          }
        >
          {(id, hint) => (
            <textarea id={id} aria-describedby={hint} rows={5} value={suggestions} onChange={(e) => setSuggestions(e.target.value)} className={`${inputClass} w-full py-2.5`} />
          )}
        </Field>
        {error ? <ErrorNotice title="Not saved" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} disabled={!name.trim()}>
          {busy ? "Saving…" : "Save"}
        </Button>
      </form>
    </Section>
  );
}

const quotesOnly = (s: Stats) => ["mock", "demo"].includes(s.llm_provider);

function Privacy({ stats }: { stats: Stats }) {
  const sends = [
    stats.embedding_provider === "offline" ? null : "policy text and questions go to the search model provider",
    quotesOnly(stats) ? null : "questions and the passages found go to the AI model provider",
  ].filter(Boolean);
  return (
    <Section title="Privacy">
      <ul className="list-disc space-y-2 pl-5 text-sm text-ink-2 marker:text-faint">
        <li>
          {sends.length
            ? `Some data leaves this server: ${sends.join("; ")}.`
            : "No outside AI service is connected. Questions and policies aren’t sent to one."}
        </li>
        <li>Admins can’t open anyone’s question history. Names appear only when someone sends a question to HR.</li>
        <li>
          {stats.retention_days > 0
            ? `Questions and ratings are deleted after ${plural(stats.retention_days, "day")}. Requests sent to HR are kept.`
            : "Questions, ratings and requests are kept until deleted."}
        </li>
      </ul>
    </Section>
  );
}

function Services({ stats }: { stats: Stats }) {
  const ms = (value: number | null) => (value == null ? "Not measured yet" : `${value} ms`);
  return (
    <Section title="Service" note="Set on the server.">
      <Facts
        items={[
          ["Answers", quotesOnly(stats) ? "Quoted from policies" : `Written by ${stats.llm_model}`],
          ["Search by meaning", stats.embedding_provider === "offline" ? "Built in, basic" : stats.embedding_backend],
          ["Search index", stats.vector_backend === "qdrant" ? "Qdrant" : "In memory"],
          ["API tokens", stats.api_tokens ? "On, with full access" : "Off"],
          ["Median answer time", ms(stats.latency_p50_ms)],
          ["95% answered within", ms(stats.latency_p95_ms)],
          ["Version", stats.version],
        ]}
      />
    </Section>
  );
}
