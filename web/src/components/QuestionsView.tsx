"use client";

import { useEffect, useRef, useState } from "react";
import { api, type HrRequest, type Me } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorNotice,
  IconButton,
  Skeleton,
  errorMessage,
  formatDay,
  plural,
  useAsync,
  useToast,
} from "./ui";

export function QuestionsView({ me, go, refresh }: { me: Me; go: (to: string) => void; refresh: () => void }) {
  const requests = useAsync(api.myRequests, "requests");
  const history = useAsync(() => api.history(200), "history");
  const [removed, setRemoved] = useState<string[]>([]);
  const toast = useToast();
  const marked = useRef(false);
  const hasUnread = requests.data?.items.some((r) => r.unread);

  // Seeing the page counts as reading the replies; they stay marked "New" until the next visit.
  useEffect(() => {
    if (!hasUnread || marked.current) return;
    marked.current = true;
    api.markSeen().then(refresh, () => {});
  }, [hasUnread, refresh]);

  const remove = async (id: string) => {
    setRemoved((ids) => [...ids, id]);
    try {
      await api.deleteQuery(id);
      toast("Question deleted");
    } catch (err) {
      setRemoved((ids) => ids.filter((i) => i !== id));
      toast(errorMessage(err));
    }
  };
  const asked = history.data?.items.filter((q) => !removed.includes(q.query_id));

  return (
    <div className="max-w-3xl space-y-10">
      <section aria-labelledby="sent-heading">
        <h2 id="sent-heading" className="mb-3 text-xl font-semibold">
          Sent to HR
        </h2>
        {requests.error ? (
          <ErrorNotice title="Your requests didn’t load" message={requests.error} onRetry={requests.reload} />
        ) : !requests.data ? (
          <Card>
            <Skeleton label="Loading your requests" rows={3} />
          </Card>
        ) : requests.data.items.length === 0 ? (
          <p className="text-muted">Nothing yet. If an answer is missing or unclear, you can send the question to HR from there.</p>
        ) : (
          <ul className="space-y-3">
            {requests.data.items.map((r) => (
              <li key={r.id}>
                <Request request={r} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="asked-heading">
        <h2 id="asked-heading" className="text-xl font-semibold">
          Asked
        </h2>
        <p className="mt-1 mb-3 text-sm text-muted">
          Only you can see this list.
          {me.retention_days > 0 ? ` Questions are deleted after ${plural(me.retention_days, "day")}.` : ""}
        </p>
        <Card>
          {history.error ? (
            <div className="p-4">
              <ErrorNotice title="Your questions didn’t load" message={history.error} onRetry={history.reload} />
            </div>
          ) : !asked ? (
            <Skeleton label="Loading your questions" rows={6} />
          ) : asked.length === 0 ? (
            <EmptyState
              title="No questions yet"
              action={
                <Button variant="primary" onClick={() => go("ask")}>
                  Ask a question
                </Button>
              }
            >
              Answers you get are kept here so you can find them again.
            </EmptyState>
          ) : (
            <ul className="divide-y divide-line">
              {asked.map((q) => (
                <li key={q.query_id} className="flex items-center gap-1 pr-2 transition hover:bg-surface-2">
                  <button type="button" onClick={() => go(`ask/${q.query_id}`)} className="min-w-0 flex-1 px-5 py-3.5 text-left">
                    <span className="flex items-baseline justify-between gap-4">
                      <span className="min-w-0 font-medium break-words">{q.question}</span>
                      <span className="shrink-0 text-sm text-muted">{formatDay(q.created_at)}</span>
                    </span>
                    <span className="mt-0.5 line-clamp-2 text-sm text-muted">
                      {q.abstained ? "The policies don’t cover this." : q.answer.replace(/\s*\[\d+\]/g, "")}
                    </span>
                  </button>
                  <IconButton icon="trash" label={`Delete “${q.question}”`} onClick={() => remove(q.query_id)} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </section>
    </div>
  );
}

function Request({ request }: { request: HrRequest }) {
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <p className="min-w-0 font-medium break-words">{request.question}</p>
        {request.reply ? (
          <Badge tone={request.unread ? "info" : "ok"}>{request.unread ? "New reply" : "Answered"}</Badge>
        ) : (
          <Badge tone="neutral">Waiting</Badge>
        )}
      </div>
      {request.note ? <p className="mt-1 text-sm break-words whitespace-pre-line text-muted">{request.note}</p> : null}
      {request.reply && request.replied_at ? (
        <div className="mt-4 border-l-4 border-accent pl-4">
          <p className="break-words whitespace-pre-line">{request.reply}</p>
          <p className="mt-1 text-sm text-muted">
            {request.replied_by}, {formatDay(request.replied_at)}
          </p>
        </div>
      ) : (
        <p className="mt-2 text-sm text-muted">Sent {formatDay(request.created_at)}</p>
      )}
    </Card>
  );
}
