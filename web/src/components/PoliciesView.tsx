"use client";

import { useState } from "react";
import { api, fileUrl, type Me, type Policy } from "@/lib/api";
import {
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorNotice,
  Icon,
  Skeleton,
  addedOn,
  buttonClass,
  formatDay,
  inputClass,
  plural,
  useAsync,
} from "./ui";

const matches = (text: string, filter: string) => text.toLowerCase().includes(filter.trim().toLowerCase());

/** Every policy in use, readable here without downloading. */
export function PoliciesView({ me, openId, go }: { me: Me; openId: string; go: (to: string) => void }) {
  const [filter, setFilter] = useState("");
  const { data, error, reload } = useAsync(() => api.listDocuments(), "library");
  // Admins are also sent files that failed or were replaced; those belong on Documents.
  const inUse = (data?.items ?? []).filter((d) => !("status" in d) || (d.status === "indexed" && !("superseded" in d && d.superseded)));
  const shown = inUse.filter((d) => matches(d.title, filter)).sort((a, b) => a.title.localeCompare(b.title));
  const policies = shown.filter((d) => d.source !== "answer");
  const answers = shown.filter((d) => d.source === "answer");
  const open = inUse.find((d) => d.id === openId);

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <p className="text-ink-2">Everything {me.workspace.name} uses to answer questions.</p>
        <input
          type="search"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          aria-label="Find a policy by title"
          placeholder="Find by title"
          className={`${inputClass} w-full sm:w-72`}
        />
      </div>

      {error ? (
        <ErrorNotice title="The policies didn’t load" message={error} onRetry={reload} />
      ) : !data ? (
        <Card>
          <Skeleton label="Loading policies" rows={6} />
        </Card>
      ) : shown.length === 0 ? (
        <Card>
          <EmptyState
            title={filter ? "No title matches" : "No policies yet"}
            action={filter ? <Button onClick={() => setFilter("")}>Show all</Button> : null}
          >
            {filter ? "Titles only are searched here. To search the text, ask a question." : "They will appear here once HR adds them."}
          </EmptyState>
        </Card>
      ) : (
        <div className="space-y-10">
          {policies.length ? (
            <ul aria-label="Policies" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {policies.map((d) => (
                <li key={d.id}>
                  <button
                    type="button"
                    onClick={() => go(`policies/${d.id}`)}
                    className="flex h-full min-h-32 w-full flex-col rounded-md border border-line bg-surface p-5 text-left transition hover:border-accent"
                  >
                    <span className="font-serif text-xl leading-snug font-medium break-words">{d.title}</span>
                    <span className="mt-auto pt-4 text-sm text-muted">
                      {d.source === "sample" ? "Sample · " : ""}
                      {d.page_count ? `${plural(d.page_count, "page")} · ` : ""}{addedOn(d.created_at)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          {answers.length ? (
            <section aria-labelledby="answers-heading">
              <h2 id="answers-heading" className="mb-3 text-xl font-semibold">
                Answers from HR
              </h2>
              <Card>
                <ul className="divide-y divide-line">
                  {answers.map((d) => (
                    <li key={d.id}>
                      <button
                        type="button"
                        onClick={() => go(`policies/${d.id}`)}
                        className="flex min-h-12 w-full items-center justify-between gap-4 px-5 py-2.5 text-left transition hover:bg-surface-2"
                      >
                        <span className="min-w-0 font-medium break-words">{d.title}</span>
                        <span className="shrink-0 text-sm text-muted">{formatDay(d.created_at)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </Card>
            </section>
          ) : null}
        </div>
      )}

      <Dialog kind="sheet" title={open?.title ?? "Policy"} open={Boolean(open)} onClose={() => go("policies")}>
        {open ? <Reader key={open.id} policy={open} /> : null}
      </Dialog>
    </div>
  );
}

export function Reader({ policy }: { policy: Policy }) {
  const { data, error, reload } = useAsync(() => api.getDocument(policy.id), policy.id);
  return (
    <article className="p-5 sm:p-7">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          {policy.source === "answer" ? "Written by HR" : policy.filename} · {addedOn(policy.created_at)}
        </p>
        {policy.source === "answer" ? null : (
          <a href={fileUrl(policy.id)} download={policy.filename} className={buttonClass()}>
            <Icon name="download" size={16} />
            Original file
          </a>
        )}
      </div>
      {error ? (
        <ErrorNotice title="The text didn’t load" message={error} onRetry={reload} />
      ) : !data ? (
        <Skeleton label="Loading the text" rows={8} />
      ) : data.passages.length === 0 ? (
        <p className="text-muted">No text could be read from this file.</p>
      ) : (
        <div className="space-y-5 font-serif text-lg leading-7">
          {data.passages.map((p) => {
            // The section title is repeated as the first line of its text.
            const lines = p.content.split("\n");
            const headed = lines.length > 1 && (lines[0].replace(/[:. ]+$/, "") === p.section || lines[0] === lines[0].toUpperCase());
            return (
              <section key={p.id}>
                {headed ? <h3 className="mb-1 font-sans text-base font-semibold">{lines[0]}</h3> : null}
                <p className="break-words whitespace-pre-line">{(headed ? lines.slice(1) : lines).join("\n")}</p>
              </section>
            );
          })}
        </div>
      )}
    </article>
  );
}
