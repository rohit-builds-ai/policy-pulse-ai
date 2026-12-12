"use client";

import { useId, useState } from "react";
import { api } from "@/lib/api";
import { Button, Dialog, ErrorNotice, Field, errorMessage, inputClass, useToast } from "./ui";

/** Write an answer once; everyone who asks gets it, quoted as "Answer from HR". */
export function AnswerEditor({
  question,
  open,
  onClose,
  onPublished,
}: {
  question: string;
  open: boolean;
  onClose: () => void;
  onPublished: () => void;
}) {
  const formId = useId();
  const [title, setTitle] = useState(question.slice(0, 300));
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const publish = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      // The gap is listed under the wording employees used, so close that one too.
      await api.publishAnswer({ question: title, answer });
      if (question) await api.dismissGap(question);
      onClose();
      toast("Published. It will be used from the next question on");
      onPublished();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      title="Write an answer"
      open={open}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" form={formId} variant="primary" busy={busy} disabled={title.trim().length < 3 || answer.trim().length < 3}>
            {busy ? "Publishing…" : "Publish to everyone"}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={publish} className="space-y-4 p-5">
        <Field label="Question" hint="Remove anything personal. Plain, general wording is found most often.">
          {(id, hint) => (
            <textarea id={id} aria-describedby={hint} rows={2} maxLength={300} value={title} onChange={(e) => setTitle(e.target.value)} className={`${inputClass} w-full py-2.5`} />
          )}
        </Field>
        <Field label="Answer">
          {(id) => (
            <textarea id={id} rows={6} maxLength={4000} value={answer} onChange={(e) => setAnswer(e.target.value)} className={`${inputClass} w-full py-2.5`} />
          )}
        </Field>
        {error ? <ErrorNotice title="Not published" message={error} /> : null}
      </form>
    </Dialog>
  );
}
