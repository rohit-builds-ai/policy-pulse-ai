"use client";

import { api, fileUrl, type Passage } from "@/lib/api";
import { Dialog, ErrorNotice, Icon, Skeleton, addedOn, buttonClass, location, useAsync } from "./ui";

/** The words just before marker [position], if they appear verbatim in the passage. */
export function findQuote(answer: string, position: number, text: string): [number, number] | null {
  const parts = answer.split(/\[(\d+)\]/g);
  const at = parts.findIndex((part, i) => i % 2 === 1 && Number(part) === position);
  const words = at > 0 ? parts[at - 1].trim().split(/\s+/).filter(Boolean) : [];
  if (words.length < 3) return null;
  const pattern = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
  const match = new RegExp(pattern).exec(text);
  return match ? [match.index, match.index + match[0].length] : null;
}

export type Quoted = { answer: string; position: number };

export function QuotedText({ text, quoted, lead }: { text: string; quoted?: Quoted | null; lead?: number }) {
  const range = quoted ? findQuote(quoted.answer, quoted.position, text) : null;
  if (!range) return text;
  // With `lead`, start a few words before the quote so it is visible when clamped.
  const from = lead === undefined || range[0] <= lead ? 0 : text.indexOf(" ", range[0] - lead) + 1;
  const start = from > range[0] ? range[0] : from;
  return (
    <>
      {start > 0 ? "… " : ""}
      {text.slice(start, range[0])}
      <mark className="rounded-sm bg-mark text-ink box-decoration-clone px-0.5">{text.slice(...range)}</mark>
      {text.slice(range[1])}
    </>
  );
}

/** The cited passage in full, between its neighbours, with the original one click away. */
export function SourceInspector({
  chunkId,
  quoted,
  open,
  onClose,
}: {
  chunkId: string | null;
  quoted: Quoted | null;
  open: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog kind="sheet" title="Source" open={open} onClose={onClose}>
      {chunkId ? <PassageView key={chunkId} chunkId={chunkId} quoted={quoted} /> : null}
    </Dialog>
  );
}

function PassageView({ chunkId, quoted }: { chunkId: string; quoted: Quoted | null }) {
  const { data, error, reload } = useAsync(() => api.getPassage(chunkId), chunkId);
  if (error) {
    return (
      <div className="p-5">
        <ErrorNotice title="This passage didn’t load" message={`${error} Its document may have been deleted.`} onRetry={reload} />
      </div>
    );
  }
  if (!data) return <Skeleton label="Loading the source passage" rows={8} />;
  const { chunk, document: doc, previous, next } = data;

  return (
    <article className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold break-words">{doc.title}</h3>
          <p className="text-sm text-muted">
            {[doc.source === "answer" ? "Answer from HR" : location(chunk.page, chunk.section), addedOn(doc.created_at)]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        {doc.source === "answer" ? null : (
          <a href={fileUrl(doc.id)} download={doc.filename} className={buttonClass()}>
            <Icon name="download" size={16} />
            Original file
          </a>
        )}
      </div>
      <Neighbour label="Before this passage" passage={previous} />
      <blockquote className="my-4 rounded-md border border-line bg-canvas p-5 font-serif text-lg leading-7 break-words whitespace-pre-wrap">
        <QuotedText text={chunk.content} quoted={quoted} />
      </blockquote>
      <Neighbour label="After this passage" passage={next} />
    </article>
  );
}

function Neighbour({ label, passage }: { label: string; passage: Passage | null }) {
  if (!passage) return null;
  return (
    <details className="group mt-4 text-sm">
      <summary className="flex min-h-11 list-none items-center gap-2 font-medium text-muted hover:text-ink">
        <Icon name="chevron" size={14} className="transition-transform group-open:rotate-90" />
        {label}
      </summary>
      <p className="pl-5 font-serif text-base leading-6 break-words whitespace-pre-wrap text-ink-2">{passage.content}</p>
    </details>
  );
}
