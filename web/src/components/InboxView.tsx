"use client";

import { useState } from "react";
import { api, type InboxItem } from "@/lib/api";
import {
  Avatar,
  Button,
  Card,
  EmptyState,
  ErrorNotice,
  Field,
  Skeleton,
  errorMessage,
  formatDay,
  inputClass,
  useAsync,
  useToast,
} from "./ui";

export function InboxView({ refresh }: { refresh: () => void }) {
  const { data, error, reload } = useAsync(api.inbox, "inbox");
  const waiting = data?.items.filter((r) => !r.reply) ?? [];
  const answered = data?.items.filter((r) => r.reply) ?? [];
  const done = () => {
    reload();
    refresh();
  };
  if (error && !data) return <ErrorNotice title="The inbox didn’t load" message={error} onRetry={reload} />;
  if (!data) {
    return (
      <Card>
        <Skeleton label="Loading the inbox" rows={6} />
      </Card>
    );
  }
  return (
    <div className="max-w-3xl space-y-10">
      <section aria-labelledby="waiting-heading">
        <h2 id="waiting-heading" className="mb-3 text-xl font-semibold">
          Waiting for a reply
        </h2>
        {waiting.length === 0 ? (
          <Card>
            <EmptyState title="Nobody is waiting">When an employee sends a question to HR, it appears here with their name.</EmptyState>
          </Card>
        ) : (
          <ul className="space-y-3">
            {waiting.map((item) => (
              <li key={item.id}>
                <Waiting item={item} onDone={done} />
              </li>
            ))}
          </ul>
        )}
      </section>
      {answered.length ? (
        <section aria-labelledby="answered-heading">
          <h2 id="answered-heading" className="mb-3 text-xl font-semibold">
            Answered
          </h2>
          <Card>
            <ul className="divide-y divide-line">
              {answered.map((item) => (
                <li key={item.id} className="p-5">
                  <p className="font-medium break-words">{item.question}</p>
                  <p className="mt-1 break-words whitespace-pre-line text-ink-2">{item.reply}</p>
                  <p className="mt-1 text-sm text-muted">
                    {item.replied_by} to {item.from.name}
                    {item.replied_at ? `, ${formatDay(item.replied_at)}` : ""}
                  </p>
                </li>
              ))}
            </ul>
          </Card>
        </section>
      ) : null}
    </div>
  );
}

function Waiting({ item, onDone }: { item: InboxItem; onDone: () => void }) {
  const [reply, setReply] = useState("");
  const [share, setShare] = useState(false);
  const [question, setQuestion] = useState(item.question.slice(0, 300));
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();
  const ready = reply.trim() && (!share || (question.trim().length >= 3 && answer.trim().length >= 3));

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.reply(item.id, reply, share ? { question, answer } : null);
      toast(share ? "Reply sent and answer published" : `Reply sent to ${item.from.name}`);
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  return (
    <Card className="p-5">
      <div className="flex items-center gap-3">
        <Avatar name={item.from.name} />
        <p className="min-w-0 text-sm leading-tight">
          <span className="block font-medium">{item.from.name}</span>
          <span className="block break-all text-muted">
            {item.from.email} · {formatDay(item.created_at)}
          </span>
        </p>
      </div>
      <p className="mt-4 text-lg font-medium break-words">{item.question}</p>
      {item.note ? <p className="mt-1 break-words whitespace-pre-line text-ink-2">{item.note}</p> : null}

      <form onSubmit={send} className="mt-4 space-y-4">
        <Field label={`Reply to ${item.from.name}`}>
          {(id) => <textarea id={id} rows={3} maxLength={4000} value={reply} onChange={(e) => setReply(e.target.value)} className={`${inputClass} w-full py-2.5`} />}
        </Field>
        <label className="flex min-h-11 items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={share}
            onChange={(e) => {
              setShare(e.target.checked);
              if (e.target.checked && !answer) setAnswer(reply);
            }}
            className="size-4 accent-accent"
          />
          Also publish an answer, so everyone who asks this gets it
        </label>
        {share ? (
          <div className="animate-rise space-y-4 rounded-md bg-surface-2 p-4">
            <p className="text-sm text-warn">Everyone can read this version. Take out names and personal details.</p>
            <Field label="Public question">
              {(id) => <textarea id={id} rows={2} maxLength={300} value={question} onChange={(e) => setQuestion(e.target.value)} className={`${inputClass} w-full py-2.5`} />}
            </Field>
            <Field label="Public answer">
              {(id) => <textarea id={id} rows={4} maxLength={4000} value={answer} onChange={(e) => setAnswer(e.target.value)} className={`${inputClass} w-full py-2.5`} />}
            </Field>
          </div>
        ) : null}
        {error ? <ErrorNotice title="Not sent" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} disabled={!ready}>
          {busy ? "Sending…" : share ? "Send and publish" : "Send reply"}
        </Button>
      </form>
    </Card>
  );
}
