"use client";

import { useRef, useState, type CSSProperties } from "react";
import { api, type Citation, type Me, type QueryResult } from "@/lib/api";
import { QuotedText, SourceInspector, type Quoted } from "./SourceInspector";
import { SendToHr } from "./SendToHr";
import {
  Button,
  Card,
  EmptyState,
  ErrorNotice,
  Icon,
  IconButton,
  Notice,
  Skeleton,
  addedOn,
  buttonClass,
  errorMessage,
  formatDay,
  inputClass,
  location,
  plural,
  useAsync,
  useToast,
} from "./ui";

type Rating = "thumbs_up" | "thumbs_down";

function greeting(name: string) {
  const hour = new Date().getHours();
  const part = hour < 5 || hour >= 18 ? "evening" : hour < 12 ? "morning" : "afternoon";
  return `Good ${part}, ${name.split(" ")[0]}`;
}

export function HomeView({
  me,
  answerId,
  answers,
  onAnswer,
  go,
}: {
  me: Me;
  answerId: string;
  answers: Record<string, QueryResult>;
  onAnswer: (a: QueryResult) => void;
  go: (to: string) => void;
}) {
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [failed, setFailed] = useState<{ question: string; message: string } | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const idle = !pending && !failed && !answerId;

  const ask = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || pending) return;
    setPending(trimmed);
    setFailed(null);
    try {
      const answer = await api.ask(trimmed);
      onAnswer(answer);
      setQuestion("");
      go(`ask/${answer.query_id}`);
    } catch (err) {
      setFailed({ question: trimmed, message: errorMessage(err) });
    } finally {
      setPending(null);
    }
  };

  return (
    <div>
      {idle ? (
        <h2 className="mt-2 mb-6 font-serif text-4xl leading-tight font-medium text-balance sm:text-5xl lg:mt-6">
          {greeting(me.user.name)}.<br />
          <span className="text-muted">What do you need to know?</span>
        </h2>
      ) : null}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
        className="flex max-w-3xl items-end gap-2 rounded-lg border border-line-strong bg-surface p-2 shadow-sm transition focus-within:border-accent"
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          ref={inputRef}
          id="question"
          value={question}
          maxLength={me.max_query_chars}
          rows={1}
          placeholder="Ask about any policy"
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            // Shift+Enter adds a line; ignore Enter while an IME is composing.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              ask(question);
            }
          }}
          className="field-sizing-content max-h-40 min-h-11 w-full min-w-0 flex-1 resize-none rounded-sm bg-transparent px-3 py-2 text-lg outline-none placeholder:text-faint"
        />
        <Button type="submit" variant="primary" busy={Boolean(pending)} disabled={!question.trim()} className="px-5">
          {pending ? "Looking…" : "Ask"}
          {pending ? null : <Icon name="arrow" size={16} />}
        </Button>
      </form>

      {idle ? (
        <>
          <p className="mt-3 flex max-w-3xl items-start gap-2 text-sm text-muted">
            <Icon name="lock" size={16} className="mt-0.5" />
            Your history is private to you. HR sees unanswered and poorly rated questions without names, to fix what’s missing.
          </p>
          {me.workspace.suggestions.length ? (
            <ul aria-label="Suggested questions" className="mt-6 flex max-w-3xl flex-wrap gap-2">
              {me.workspace.suggestions.map((s) => (
                <li key={s}>
                  <Button onClick={() => ask(s)} className="py-2 text-left whitespace-normal">
                    {s}
                  </Button>
                </li>
              ))}
            </ul>
          ) : null}
          <Start me={me} go={go} />
        </>
      ) : null}

      <div aria-live="polite" className={idle ? "" : "mt-6"}>
        {pending ? (
          <Card className="max-w-3xl">
            <p className="px-5 pt-5 font-semibold break-words">{pending}</p>
            <Skeleton label="Looking through the policies" />
          </Card>
        ) : failed ? (
          <div className="max-w-3xl">
            <ErrorNotice title="That question didn’t go through" message={failed.message} onRetry={() => ask(failed.question)} />
          </div>
        ) : answerId ? (
          <LoadedAnswer
            key={answerId}
            id={answerId}
            cached={answers[answerId]}
            me={me}
            onRephrase={(text) => {
              setQuestion(text);
              inputRef.current?.focus();
            }}
          />
        ) : null}
      </div>
    </div>
  );
}

/** Recent questions and policies, under the question box. */
function Start({ me, go }: { me: Me; go: (to: string) => void }) {
  const history = useAsync(() => api.history(5), "recent");
  const policies = useAsync(() => api.listDocuments(), "policies");
  const listed = (policies.data?.items ?? []).filter((d) => d.source !== "answer");
  if (policies.data && policies.data.total === 0) {
    const admin = me.user.role === "admin";
    return (
      <Card className="mt-10 max-w-3xl">
        <EmptyState
          title="No policies yet"
          action={
            admin ? (
              <Button variant="primary" onClick={() => go("documents")}>
                Add policies
              </Button>
            ) : null
          }
        >
          {admin
            ? "Add your handbook or any policy. Questions can be answered as soon as it has been read."
            : "Your HR team hasn’t added any policies. Answers will be available once they do."}
        </EmptyState>
      </Card>
    );
  }
  const row = "flex min-h-12 w-full items-center gap-3 px-5 py-2 text-left transition hover:bg-surface-2";
  return (
    <div className="mt-12 grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <section aria-labelledby="policies-heading">
        <div className="mb-2 flex min-h-11 items-center justify-between gap-3">
          <h2 id="policies-heading" className="font-semibold">
            Policies
          </h2>
          <Button variant="ghost" onClick={() => go("policies")}>
            See all
          </Button>
        </div>
        <Card>
          {policies.error ? (
            <div className="p-4">
              <ErrorNotice title="The policies didn’t load" message={policies.error} onRetry={policies.reload} />
            </div>
          ) : !policies.data ? (
            <Skeleton label="Loading policies" />
          ) : (
            <ul className="divide-y divide-line">
              {listed.slice(0, 5).map((d) => (
                <li key={d.id}>
                  <button type="button" onClick={() => go(`policies/${d.id}`)} className={row}>
                    <Icon name="documents" className="text-accent" />
                    <span className="min-w-0 flex-1 truncate font-medium">{d.title}</span>
                    <span className="shrink-0 text-sm text-muted">{formatDay(d.created_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </section>
      <section aria-labelledby="recent-heading">
        <div className="mb-2 flex min-h-11 items-center justify-between gap-3">
          <h2 id="recent-heading" className="font-semibold">
            Your recent questions
          </h2>
          {history.data?.items.length ? (
            <Button variant="ghost" onClick={() => go("questions")}>
              See all
            </Button>
          ) : null}
        </div>
        <Card>
          {history.error ? (
            <div className="p-4">
              <ErrorNotice title="Your questions didn’t load" message={history.error} onRetry={history.reload} />
            </div>
          ) : !history.data ? (
            <Skeleton label="Loading your questions" />
          ) : history.data.items.length === 0 ? (
            <p className="px-5 py-6 text-muted">Questions you ask are kept here, so you can find an answer again.</p>
          ) : (
            <ul className="divide-y divide-line">
              {history.data.items.map((q) => (
                <li key={q.query_id}>
                  <button type="button" onClick={() => go(`ask/${q.query_id}`)} className={row}>
                    <span className="min-w-0 flex-1 truncate">{q.question}</span>
                    <span className="shrink-0 text-sm text-muted">{q.abstained ? "No answer" : formatDay(q.created_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </section>
    </div>
  );
}

function LoadedAnswer({
  id,
  cached,
  me,
  onRephrase,
}: {
  id: string;
  cached?: QueryResult;
  me: Me;
  onRephrase: (question: string) => void;
}) {
  const { data, error, reload } = useAsync(() => (cached ? Promise.resolve(cached) : api.getQuery(id)), id);
  const result = cached ?? data;
  if (result) return <Answer result={result} me={me} onRephrase={onRephrase} />;
  if (error) {
    return (
      <div className="max-w-3xl">
        <ErrorNotice title="This answer didn’t open" message={`${error} It may have been deleted.`} onRetry={reload} />
      </div>
    );
  }
  return (
    <Card className="max-w-3xl">
      <Skeleton label="Opening the answer" />
    </Card>
  );
}

function Answer({ result, me, onRephrase }: { result: QueryResult; me: Me; onRephrase: (question: string) => void }) {
  const [highlight, setHighlight] = useState<number | null>(null);
  const [asking, setAsking] = useState(false);
  const [source, setSource] = useState<{ id: string | null; quoted: Quoted | null; open: boolean }>({
    id: null,
    quoted: null,
    open: false,
  });
  const toast = useToast();
  const generated = !["mock", "demo", undefined].includes(result.retrieval.generator);
  const contact = me.workspace.hr_contact;

  const openSource = (id: string) => {
    const position = result.citations.find((c) => c.chunk_id === id)?.position;
    setSource({ id, quoted: position ? { answer: result.answer, position } : null, open: true });
  };
  const copy = () => {
    const sources = result.citations.map((c) => `[${c.position}] ${[c.title, location(c.page, c.section)].filter(Boolean).join(", ")}`);
    navigator.clipboard.writeText(`${result.answer}\n\n${sources.join("\n")}`).then(
      () => toast("Answer and sources copied"),
      () => toast("The browser blocked copying"),
    );
  };

  return (
    <div>
      {result.sensitive ? (
        <div className="mb-4 max-w-3xl">
          <Notice tone="info" title="You can talk to a person about this">
            <p>
              This kind of question is left out of every HR report. A policy can tell you the rules, but you may want someone to listen
              and help.
              {contact ? (
                <>
                  {" "}
                  You can write to{" "}
                  <a href={`mailto:${contact}`} className="font-medium text-accent underline">
                    {contact}
                  </a>
                  .
                </>
              ) : null}{" "}
              If anyone is in danger, call your local emergency number.
            </p>
          </Notice>
        </div>
      ) : null}
      {result.retrieval.degraded ? (
        <div className="mb-4 max-w-3xl">
          <Notice tone="warn" title="Searched by exact words only">
            Part of the search is unavailable right now, so a passage with different wording may have been missed.
          </Notice>
        </div>
      ) : null}

      <div className={result.abstained ? "max-w-3xl" : "grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]"}>
        <Card className="animate-rise min-w-0">
          <div className="p-5 sm:p-7">
            <h2 className="font-semibold break-words text-muted">{result.question}</h2>
            {result.abstained ? (
              <Declined result={result} onOpenSource={openSource} onSend={() => setAsking(true)} onRephrase={() => onRephrase(result.question)} />
            ) : (
              <>
                <AnswerText result={result} serif={!generated} highlight={highlight} onHighlight={setHighlight} onOpenSource={openSource} />
                <p className="mt-5 text-sm text-muted">
                  {generated
                    ? "Written by an AI model from the sources shown. Check them before you rely on it."
                    : "Quoted word for word from the sources shown."}
                </p>
              </>
            )}
          </div>
          {result.abstained ? null : (
            <div className="flex flex-wrap items-center gap-x-1 border-t border-line px-3 py-1.5 sm:px-5">
              <Feedback queryId={result.query_id} />
              <Button variant="ghost" onClick={copy}>
                <Icon name="copy" size={16} />
                Copy
              </Button>
              <Button variant="ghost" onClick={() => setAsking(true)}>
                <Icon name="send" size={16} />
                Ask HR instead
              </Button>
            </div>
          )}
        </Card>

        {result.abstained ? null : (
          <section aria-labelledby="sources-heading" className="min-w-0">
            <h2 id="sources-heading" className="mb-2 font-semibold">
              {result.citations.length === 1 ? "Source" : "Sources"}
            </h2>
            <ol className="space-y-3">
              {result.citations.map((c, i) => (
                <li key={c.chunk_id} className="animate-rise" style={{ "--i": i + 2 } as CSSProperties}>
                  <SourceCard
                    citation={c}
                    answer={result.answer}
                    active={highlight === c.position}
                    onHighlight={setHighlight}
                    onOpen={() => openSource(c.chunk_id)}
                  />
                </li>
              ))}
            </ol>
          </section>
        )}
      </div>

      <SendToHr question={result.question} me={me} open={asking} onClose={() => setAsking(false)} />
      <SourceInspector
        chunkId={source.id}
        quoted={source.quoted}
        open={source.open}
        onClose={() => setSource((s) => ({ ...s, open: false }))}
      />
    </div>
  );
}

/** Splits on [n] markers. Pointing at a marker lights up its source, and the reverse. */
function AnswerText({
  result,
  serif,
  highlight,
  onHighlight,
  onOpenSource,
}: {
  result: QueryResult;
  serif: boolean;
  highlight: number | null;
  onHighlight: (n: number | null) => void;
  onOpenSource: (chunkId: string) => void;
}) {
  return (
    <p className={`mt-3 text-pretty break-words whitespace-pre-line ${serif ? "font-serif text-2xl leading-9" : "text-lg leading-8"}`}>
      {result.answer.split(/\[(\d+)\]/g).map((part, i) => {
        if (i % 2 === 0) return <span key={i}>{part}</span>;
        const citation = result.citations.find((c) => c.position === Number(part));
        if (!citation) return null;
        return (
          <button
            key={i}
            type="button"
            aria-label={`Open source ${part}, ${citation.title}`}
            onClick={() => onOpenSource(citation.chunk_id)}
            onMouseEnter={() => onHighlight(citation.position)}
            onMouseLeave={() => onHighlight(null)}
            onFocus={() => onHighlight(citation.position)}
            onBlur={() => onHighlight(null)}
            className={`mx-0.5 inline-flex size-6 items-center justify-center rounded-sm align-middle font-sans text-sm font-semibold transition ${
              highlight === citation.position ? "bg-accent text-on-accent" : "bg-accent-soft text-accent"
            }`}
          >
            {part}
          </button>
        );
      })}
    </p>
  );
}

function SourceCard({
  citation,
  answer,
  active,
  onHighlight,
  onOpen,
}: {
  citation: Citation;
  answer: string;
  active: boolean;
  onHighlight: (n: number | null) => void;
  onOpen: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      onMouseEnter={() => onHighlight(citation.position)}
      onMouseLeave={() => onHighlight(null)}
      className={`w-full rounded-md border bg-surface p-4 text-left transition ${
        active ? "border-accent" : "border-line hover:border-line-strong"
      }`}
    >
      <span className="flex items-start gap-2.5">
        <span
          className={`inline-flex size-6 shrink-0 items-center justify-center rounded-sm text-sm font-semibold transition ${
            active ? "bg-accent text-on-accent" : "bg-accent-soft text-accent"
          }`}
        >
          {citation.position}
        </span>
        <span className="min-w-0">
          <span className="block font-medium break-words">{citation.title}</span>
          <span className="block text-sm text-muted">
            {citation.source === "answer" ? "Answer from HR" : location(citation.page, citation.section)}
          </span>
        </span>
      </span>
      <span className="mt-3 line-clamp-4 font-serif leading-6 text-ink-2">
        <QuotedText text={citation.excerpt} quoted={{ answer, position: citation.position }} lead={40} />
      </span>
      <span className="mt-3 flex items-center justify-between gap-3 text-sm">
        <span className="font-medium text-accent">Read in context</span>
        {citation.updated_at ? <span className="text-muted">{addedOn(citation.updated_at)}</span> : null}
      </span>
    </button>
  );
}

function Declined({
  result,
  onOpenSource,
  onSend,
  onRephrase,
}: {
  result: QueryResult;
  onOpenSource: (chunkId: string) => void;
  onSend: () => void;
  onRephrase: () => void;
}) {
  const providerProblem = result.reason?.startsWith("llm_");
  const matches = result.retrieval.top_matches ?? [];
  return (
    <div className="mt-3">
      <p className="font-serif text-2xl leading-9">
        {providerProblem ? "The answer service isn’t responding." : "The policies don’t cover this."}
      </p>
      <p className="mt-2 text-ink-2">
        {providerProblem
          ? "Your policies were searched, but the AI model that writes answers didn’t reply. Try again in a moment, or send the question to HR."
          : `Nothing in ${plural(result.retrieval.searched_documents ?? 0, "document")} answers it, so there’s no guess here. Your HR team can tell you.`}
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        <Button variant="primary" onClick={onSend}>
          <Icon name="send" size={16} />
          Send to HR
        </Button>
        <Button onClick={onRephrase}>Reword question</Button>
      </div>
      {matches.length > 0 ? (
        <details className="group mt-6 border-t border-line pt-2">
          <summary className="flex min-h-11 list-none items-center gap-2 text-sm font-medium text-muted hover:text-ink">
            <Icon name="chevron" size={14} className="transition-transform group-open:rotate-90" />
            Closest passages, which may be unrelated
          </summary>
          <ul className="divide-y divide-line">
            {matches.map((m) => (
              <li key={m.chunk_id}>
                <button
                  type="button"
                  onClick={() => onOpenSource(m.chunk_id)}
                  className="flex min-h-11 w-full flex-wrap items-center gap-x-2 py-2 text-left text-sm transition hover:text-accent"
                >
                  <span className="font-medium">{m.title || m.filename}</span>
                  <span className="text-muted">{location(m.page, m.section)}</span>
                </button>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}

function Feedback({ queryId }: { queryId: string }) {
  const [rating, setRating] = useState<Rating | null>(null);
  const [comment, setComment] = useState("");
  const [commented, setCommented] = useState(false);
  const toast = useToast();

  const send = async (next: Rating, text?: string) => {
    const previous = rating;
    setRating(next);
    try {
      await api.feedback(queryId, next, text);
      if (text) setCommented(true);
      toast(text ? "Comment sent, without your name" : "Thanks, noted");
    } catch (err) {
      setRating(previous);
      toast(errorMessage(err));
    }
  };

  return (
    <>
      <IconButton
        icon="up"
        label="This answered my question"
        aria-pressed={rating === "thumbs_up"}
        onClick={() => send("thumbs_up")}
        className={rating === "thumbs_up" ? "bg-ok-soft text-ok" : ""}
      />
      <IconButton
        icon="down"
        label="This didn’t answer my question"
        aria-pressed={rating === "thumbs_down"}
        onClick={() => send("thumbs_down")}
        className={rating === "thumbs_down" ? "bg-danger-soft text-danger" : ""}
      />
      {rating === "thumbs_down" && !commented ? (
        <form
          className="animate-rise order-last flex w-full gap-2 py-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (comment.trim()) send("thumbs_down", comment.trim());
          }}
        >
          <input
            aria-label="What was wrong?"
            placeholder="What was wrong? (optional)"
            maxLength={2000}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            className={`${inputClass} min-w-0 flex-1`}
          />
          <button type="submit" disabled={!comment.trim()} className={buttonClass()}>
            Send
          </button>
        </form>
      ) : null}
    </>
  );
}
