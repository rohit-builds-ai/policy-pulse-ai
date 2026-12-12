"use client";

import { useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { GoogleSignIn } from "./GoogleSignIn";
import { Button, ErrorNotice, Field, Skeleton, errorMessage, inputClass, useAsync } from "./ui";

const input = `${inputClass} w-full text-base`;
const PASSWORD_HINT = "At least 10 characters. A few random words work well.";

export function BrandMark({ size = 30 }: { size?: number }) {
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 30 30">
      <path d="M5 4.5A2.5 2.5 0 0 1 7.500 2H19l6 6v17.500A2.500 2.500 0 0 1 22.500 28h-15A2.500 2.500 0 0 1 5 25.500Z" fill="#fff" />
      <path d="M19 2l6 6h-4.500A1.500 1.500 0 0 1 19 6.500Z" fill="#b4c1d8" />
      <rect x="2" y="13" width="20" height="6" rx="1.500" fill="var(--color-pen)" />
      <path d="M9 16h10M9 22.500h7" stroke="#13223d" strokeWidth="1.800" strokeLinecap="round" />
    </svg>
  );
}

/** The frame around setup, sign-in and invitations. */
export function Entry({ title, intro, children }: { title: string; intro: ReactNode; children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="flex flex-col bg-nav px-6 py-5 text-nav-ink lg:px-12 lg:py-10">
        <p className="flex items-center gap-3 text-lg font-semibold">
          <BrandMark />
          Policy Pulse
        </p>
        <figure className="my-auto hidden max-w-md py-12 lg:block">
          <p className="text-nav-muted">How much notice do I give for annual leave?</p>
          <blockquote className="mt-4 font-serif text-3xl leading-snug">
            “Requests must be submitted{" "}
            <mark className="bg-pen box-decoration-clone px-1 text-nav">at least 2 weeks before</mark> the first day of leave.”
          </blockquote>
          <figcaption className="mt-5 text-sm text-nav-muted">An example. Every answer is tied to the policy it came from.</figcaption>
        </figure>
      </div>
      <main className="flex items-start justify-center px-5 py-10 sm:px-10 lg:items-center">
        <div className="animate-rise w-full max-w-md">
          <h1 className="font-serif text-4xl leading-tight font-medium text-balance">{title}</h1>
          <div className="mt-3 mb-8 text-ink-2">{intro}</div>
          {children}
        </div>
      </main>
    </div>
  );
}

function useSubmit(action: () => Promise<unknown>, onDone: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await action();
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };
  return { busy, error, submit };
}

/** Only what proves who owns the workspace. The assistant takes care of the rest. */
export function SetupScreen({ codeRequired, google, onDone }: { codeRequired: boolean; google: boolean; onDone: () => void }) {
  const [form, setForm] = useState({ email: "", password: "", setup_code: "" });
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const { busy, error, submit } = useSubmit(() => api.setUp(form), onDone);

  return (
    <Entry title="Your policies can set this up" intro="Choose how you’ll sign in. Then hand over your HR policies, and the assistant does the rest.">
      <form onSubmit={submit} className="space-y-5">
        {codeRequired ? (
          <Field label="Setup code" hint="The SETUP_CODE value chosen by whoever installed the server.">
            {(id, hint) => (
              <input id={id} aria-describedby={hint} required autoComplete="off" value={form.setup_code} onChange={set("setup_code")} className={input} />
            )}
          </Field>
        ) : null}
        <GoogleSignIn enabled={google} intent="setup" setup_code={form.setup_code} />
        <Field label="Work email">
          {(id) => <input id={id} type="email" required autoComplete="username" value={form.email} onChange={set("email")} className={input} />}
        </Field>
        <Field label="Password" hint={PASSWORD_HINT}>
          {(id, hint) => (
            <input id={id} aria-describedby={hint} type="password" required minLength={10} autoComplete="new-password" value={form.password} onChange={set("password")} className={input} />
          )}
        </Field>
        {error ? <ErrorNotice title="Not set up yet" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} className="w-full text-base">
          {busy ? "Starting…" : "Start setup"}
        </Button>
      </form>
    </Entry>
  );
}

export function SignInScreen({ company, google, onDone }: { company: string | null; google: boolean; onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useSubmit(() => api.signIn(email, password), onDone);
  return (
    <Entry title="Sign in" intro={`Policy answers for everyone at ${company ?? "your company"}.`}>
      <form onSubmit={submit} className="space-y-5">
        <GoogleSignIn enabled={google} intent="sign-in" />
        <Field label="Work email">
          {(id) => <input id={id} type="email" required autoFocus={!google} autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className={input} />}
        </Field>
        <Field label="Password">
          {(id) => (
            <input id={id} type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className={input} />
          )}
        </Field>
        {error ? <ErrorNotice title="Not signed in" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} className="w-full text-base">
          {busy ? "Signing in…" : "Sign in"}
        </Button>
        <p className="text-sm text-muted">No account, or forgot your password? Ask your HR team for a link.</p>
      </form>
    </Entry>
  );
}

export function JoinScreen({ token, company, google, onDone }: { token: string; company: string | null; google: boolean; onDone: () => void }) {
  const link = useAsync(() => api.checkLink(token), token);
  if (link.error) {
    return (
      <Entry title="This link doesn’t work" intro={link.error}>
        <Button onClick={onDone}>Go to sign in</Button>
      </Entry>
    );
  }
  if (!link.data) return <Skeleton label="Checking your link" />;
  return <JoinForm token={token} company={company} google={google} person={link.data} onDone={onDone} />;
}

function JoinForm({
  token,
  company,
  google,
  person,
  onDone,
}: {
  token: string;
  company: string | null;
  google: boolean;
  person: { name: string; email: string; joined: boolean };
  onDone: () => void;
}) {
  const [name, setName] = useState(person.name);
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useSubmit(() => api.acceptLink(token, name, password), onDone);
  return (
    <Entry
      title={person.joined ? "Choose a new password" : `Join ${company ?? "your company"}`}
      intro={
        <>
          For <strong className="font-semibold break-all">{person.email}</strong>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-5">
        <GoogleSignIn enabled={google} intent="join" token={token} />
        <input type="hidden" autoComplete="username" value={person.email} readOnly />
        <Field label="Your name">
          {(id) => <input id={id} required maxLength={120} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} className={input} />}
        </Field>
        <Field label="Password" hint={PASSWORD_HINT}>
          {(id, hint) => (
            <input id={id} aria-describedby={hint} type="password" required minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} className={input} />
          )}
        </Field>
        {error ? <ErrorNotice title="Not saved" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} className="w-full text-base">
          {busy ? "Saving…" : person.joined ? "Save and sign in" : "Create account"}
        </Button>
      </form>
    </Entry>
  );
}
