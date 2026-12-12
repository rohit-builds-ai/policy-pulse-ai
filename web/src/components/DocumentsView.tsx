"use client";

import { useId, useRef, useState } from "react";
import { api, type ManagedDocument as Doc } from "@/lib/api";
import { AnswerEditor } from "./AnswerEditor";
import { Reader } from "./PoliciesView";
import {
  Badge,
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorNotice,
  Field,
  Icon,
  Notice,
  PageIntro,
  Skeleton,
  StatusBadge,
  errorMessage,
  formatCalendarDate,
  formatDay,
  inputClass,
  plural,
  useAsync,
  useToast,
} from "./ui";

const ACCEPTED = /\.(pdf|docx|txt)$/i;
type Problem = { name: string; reason: string };

export function DocumentsView({ maxUploadMb, refresh }: { maxUploadMb: number; refresh: () => void }) {
  const [filter, setFilter] = useState("");
  const [status, setStatus] = useState("");
  const [uploading, setUploading] = useState<string | null>(null);
  const [rejected, setRejected] = useState<Problem[]>([]);
  const [dragging, setDragging] = useState(false);
  const [writing, setWriting] = useState(0); // a new key each time, so the form starts empty
  const [editorOpen, setEditorOpen] = useState(false);
  const [detail, setDetail] = useState<{ doc: Doc | null; open: boolean }>({ doc: null, open: false });
  const [deleting, setDeleting] = useState<{ doc: Doc | null; open: boolean }>({ doc: null, open: false });
  const fileRef = useRef<HTMLInputElement>(null);
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.listDocuments<Doc>(filter, status), `${status}|${filter}`);
  const items = data?.items;
  const samples = items?.filter((d) => d.source === "sample").length ?? 0;

  const check = (file: File): string | null =>
    !ACCEPTED.test(file.name)
      ? "Only PDF, Word (.docx) and text files can be added."
      : file.size > maxUploadMb * 1024 * 1024
        ? `The file is larger than ${maxUploadMb} MB.`
        : null;

  const upload = async (files: File[], replaces?: Doc) => {
    if (!files.length || uploading) return;
    const problems: Problem[] = [];
    let added = 0;
    for (const file of files) {
      const reason = check(file);
      if (reason) {
        problems.push({ name: file.name, reason });
        continue;
      }
      setUploading(file.name);
      try {
        const res = await api.uploadDocument(file, replaces?.id);
        if (res.duplicate) problems.push({ name: file.name, reason: `This exact file is already in use as “${res.document.title}”.` });
        else added += 1;
      } catch (err) {
        problems.push({ name: file.name, reason: errorMessage(err) });
      }
    }
    setUploading(null);
    setRejected(problems);
    if (fileRef.current) fileRef.current.value = "";
    if (added) toast(replaces ? `${replaces.title} replaced` : `${plural(added, "document")} added and ready to answer questions`);
    reload();
  };

  const removeSamples = async () => {
    try {
      await api.removeSamples();
      toast("Sample policies removed");
      reload();
      refresh();
    } catch (err) {
      toast(errorMessage(err));
    }
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        upload([...e.dataTransfer.files]);
      }}
    >
      <PageIntro
        actions={
          <Button
            onClick={() => {
              setWriting((n) => n + 1);
              setEditorOpen(true);
            }}
          >
            Write an answer
          </Button>
        }
      >
        Answers come only from what is listed here. Every employee can read it.
      </PageIntro>

      <div
        className={`mb-5 flex flex-wrap items-center gap-4 rounded-md border border-dashed p-5 transition ${
          dragging ? "border-accent bg-accent-soft" : "border-line-strong bg-surface"
        }`}
      >
        <div className="min-w-0 flex-1 basis-60" role="status">
          <p className="font-semibold break-words">{uploading ? `Reading ${uploading}…` : dragging ? "Drop to add" : "Add policies"}</p>
          <p className="text-sm text-muted">Drop files here or choose them. PDF, Word or text, up to {maxUploadMb} MB each.</p>
        </div>
        <input
          ref={fileRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt"
          aria-label="Choose documents"
          tabIndex={-1}
          className="sr-only"
          onChange={(e) => upload([...(e.target.files ?? [])])}
        />
        <Button variant="primary" busy={Boolean(uploading)} onClick={() => fileRef.current?.click()}>
          <Icon name="upload" size={16} />
          Choose files
        </Button>
      </div>

      {rejected.length > 0 ? (
        <div className="mb-5" role="alert">
          <Notice
            tone="warn"
            title={`${plural(rejected.length, "file")} not added`}
            action={
              <Button variant="ghost" onClick={() => setRejected([])}>
                Dismiss
              </Button>
            }
          >
            <ul className="space-y-1">
              {rejected.map((r, i) => (
                <li key={i} className="break-words">
                  <strong className="font-medium">{r.name}</strong>: {r.reason}
                </li>
              ))}
            </ul>
          </Notice>
        </div>
      ) : null}
      {samples > 0 ? (
        <div className="mb-5">
          <Notice tone="info" title="Sample policies are in use" action={<Button onClick={removeSamples}>Remove samples</Button>}>
            They describe a fictional company. Remove them before you invite your team.
          </Notice>
        </div>
      ) : null}

      <Card>
        <div className="flex flex-wrap gap-2 border-b border-line p-3">
          <input
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            aria-label="Find by title or file name"
            placeholder="Find by title or file name"
            className={`${inputClass} min-w-0 flex-1 basis-48`}
          />
          <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status" className={inputClass}>
            <option value="">All</option>
            <option value="indexed">In use</option>
            <option value="failed">Not read</option>
          </select>
        </div>

        {error ? (
          <div className="p-4">
            <ErrorNotice title="The document list didn’t load" message={error} onRetry={reload} />
          </div>
        ) : !items ? (
          <Skeleton label="Loading documents" rows={6} />
        ) : items.length === 0 ? (
          filter || status ? (
            <EmptyState
              title="No documents match"
              action={
                <Button
                  onClick={() => {
                    setFilter("");
                    setStatus("");
                  }}
                >
                  Show all
                </Button>
              }
            >
              Nothing here has that name and status.
            </EmptyState>
          ) : (
            <EmptyState title="No documents yet">Add a handbook or policy above, then ask a question about it.</EmptyState>
          )
        ) : (
          <table className={`w-full table-fixed text-sm transition-opacity ${loading ? "opacity-60" : ""}`}>
            <thead className="border-b border-line text-left text-muted">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">Document</th>
                <th scope="col" className="w-28 px-2 py-2.5 font-medium">Status</th>
                <th scope="col" className="hidden w-36 px-4 py-2.5 font-medium md:table-cell">Added</th>
                <th scope="col" className="hidden w-36 px-4 py-2.5 font-medium lg:table-cell">Review by</th>
                <th scope="col" className="w-20 px-2 py-2.5">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {items.map((doc) => (
                <tr key={doc.id} className="transition hover:bg-surface-2">
                  <td className="px-5 py-1.5">
                    <button
                      type="button"
                      onClick={() => setDetail({ doc, open: true })}
                      className="flex min-h-12 max-w-full flex-col justify-center text-left break-words hover:text-accent"
                    >
                      <span className="text-base font-medium">{doc.title}</span>
                      <span className="text-muted">
                        {doc.source === "answer" ? "Answer written by HR" : doc.source === "sample" ? "Sample" : doc.filename}
                      </span>
                    </button>
                    {doc.injection_flags > 0 ? (
                      <p className="pb-1.5 text-warn">Contains text aimed at AI tools. Those passages are never used in answers.</p>
                    ) : null}
                    {doc.superseded ? <p className="pb-1.5 text-warn">Its opening says it has been replaced, so it isn’t used in answers.</p> : null}
                    {doc.error_message ? <p className="pb-1.5 text-danger">{doc.error_message}</p> : null}
                  </td>
                  <td className="px-2">{doc.superseded ? <Badge tone="warn">Not used</Badge> : <StatusBadge status={doc.status} />}</td>
                  <td className="hidden px-4 text-muted md:table-cell">{formatDay(doc.created_at)}</td>
                  <td className="hidden px-4 text-muted lg:table-cell">{doc.review_on ? formatCalendarDate(doc.review_on) : "—"}</td>
                  <td className="px-2 text-right">
                    <button
                      type="button"
                      aria-label={`Delete ${doc.title}`}
                      onClick={() => setDeleting({ doc, open: true })}
                      className="min-h-11 px-2 font-medium text-danger hover:underline"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <Dialog kind="sheet" title={detail.doc?.title ?? "Document"} open={detail.open} onClose={() => setDetail((d) => ({ ...d, open: false }))}>
        {detail.doc ? (
          <Details
            key={detail.doc.id}
            doc={detail.doc}
            onSaved={(doc) => {
              setDetail({ doc, open: true });
              reload();
            }}
            onReplace={(file) => {
              setDetail((d) => ({ ...d, open: false }));
              if (detail.doc) upload([file], detail.doc);
            }}
          />
        ) : null}
      </Dialog>
      <DeleteDialog
        key={deleting.doc?.id}
        doc={deleting.doc}
        open={deleting.open}
        onClose={() => setDeleting((d) => ({ ...d, open: false }))}
        onDeleted={reload}
      />
      <AnswerEditor key={writing} question="" open={editorOpen} onClose={() => setEditorOpen(false)} onPublished={reload} />
    </div>
  );
}

function Details({ doc, onSaved, onReplace }: { doc: Doc; onSaved: (doc: Doc) => void; onReplace: (file: File) => void }) {
  const [title, setTitle] = useState(doc.title);
  const [reviewOn, setReviewOn] = useState(doc.review_on ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const replaceHint = useId();
  const toast = useToast();

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSaved(await api.editDocument(doc.id, title, reviewOn || null));
      toast("Saved");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <form onSubmit={save} className="space-y-4 border-b border-line bg-surface-2 p-5 sm:px-7">
        <Field label="Title">
          {(id) => <input id={id} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} className={`${inputClass} w-full`} />}
        </Field>
        <Field label="Review by" hint="It is listed on the Overview from 30 days before.">
          {(id, hint) => <input id={id} aria-describedby={hint} type="date" value={reviewOn} onChange={(e) => setReviewOn(e.target.value)} className={inputClass} />}
        </Field>
        {error ? <ErrorNotice title="Not saved" message={error} /> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="primary" busy={busy} disabled={!title.trim()}>
            Save
          </Button>
          {doc.source === "answer" ? null : (
            <>
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,.txt"
                aria-label="Choose the new version"
                tabIndex={-1}
                className="sr-only"
                onChange={(e) => e.target.files?.[0] && onReplace(e.target.files[0])}
              />
              <Button aria-describedby={replaceHint} onClick={() => fileRef.current?.click()}>
                Upload new version
              </Button>
            </>
          )}
        </div>
        {doc.source === "answer" ? null : (
          <p id={replaceHint} className="text-sm text-muted">
            The current version stays in use until the new one has been read, then it is deleted.
          </p>
        )}
      </form>
      <Reader policy={doc} />
    </>
  );
}

function DeleteDialog({ doc, open, onClose, onDeleted }: { doc: Doc | null; open: boolean; onClose: () => void; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const confirm = async () => {
    if (!doc) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteDocument(doc.id);
      toast(`${doc.title} deleted`);
      onClose();
      onDeleted();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      title="Delete document?"
      open={open}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Keep it</Button>
          <Button variant="danger" busy={busy} onClick={confirm}>
            {busy ? "Deleting…" : "Delete document"}
          </Button>
        </>
      }
    >
      <div className="space-y-3 p-5 text-ink-2">
        <p>
          <strong className="font-semibold break-words text-ink">{doc?.title}</strong> will be removed along with its original file, and
          will no longer be used in answers. This can’t be undone.
        </p>
        {error ? <ErrorNotice title="Not deleted" message={error} /> : null}
      </div>
    </Dialog>
  );
}
