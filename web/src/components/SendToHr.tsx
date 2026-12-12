"use client";

import { useId, useState } from "react";
import { api, type Me } from "@/lib/api";
import { Button, Dialog, ErrorNotice, Field, errorMessage, inputClass, useToast } from "./ui";

/** The one place where a question leaves with a name on it, so it says so first. */
export function SendToHr({ question, me, open, onClose }: { question: string; me: Me; open: boolean; onClose: () => void }) {
  const formId = useId();
  const [text, setText] = useState(question);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.sendToHr(text, note);
      setNote("");
      onClose();
      toast("Sent. The reply will appear in My questions");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      title="Send to HR"
      open={open}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" form={formId} variant="primary" busy={busy} disabled={text.trim().length < 3}>
            {busy ? "Sending…" : "Send to HR"}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={send} className="space-y-4 p-5">
        <p className="text-sm text-ink-2">
          HR will see this with your name, <strong className="font-semibold">{me.user.name}</strong>. Only HR admins can read it.
        </p>
        <Field label="Question">
          {(id) => (
            <textarea id={id} rows={2} maxLength={me.max_query_chars} value={text} onChange={(e) => setText(e.target.value)} className={`${inputClass} w-full py-2.5`} />
          )}
        </Field>
        <Field label="Anything that would help them answer (optional)">
          {(id) => <textarea id={id} rows={3} maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)} className={`${inputClass} w-full py-2.5`} />}
        </Field>
        {error ? <ErrorNotice title="Not sent" message={error} /> : null}
      </form>
    </Dialog>
  );
}
