"use client";

import { useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { GoogleSignIn } from "./GoogleSignIn";
import { Button, ErrorNotice, Field, Icon, Skeleton, errorMessage, inputClass, useAsync } from "./ui";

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

export type Audience = "employee" | "hr";

const HR_POINTS = [
  "Upload your policies once. The assistant reads them and tests itself.",
  "See what people ask, and what the policies don’t answer yet.",
  "Answer questions sent to HR, and turn replies into answers for everyone.",
];

/** The frame around sign-in, sign-up and invitations. Employees and HR each get their own. */
export function Entry({
  title,
  intro,
  children,
  audience = "employee",
  footer,
}: {
  title: string;
  intro: ReactNode;
  children: ReactNode;
  audience?: Audience;
  footer?: ReactNode;
}) {
  const hr = audience === "hr";
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="relative flex flex-col overflow-hidden bg-nav px-6 py-5 text-nav-ink lg:px-12 lg:py-10">
        <div aria-hidden className="pointer-events-none absolute -right-32 -bottom-32 size-96 rounded-full bg-pen/10 blur-3xl" />
        <a href={hr ? "/admin" : "/"} className="relative flex w-fit items-center gap-3 rounded-sm text-lg font-semibold focus-visible:outline-pen">
          <BrandMark />
          Policy Pulse
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${hr ? "bg-pen text-nav" : "border border-nav-hover text-nav-muted"}`}>
            {hr ? "For HR" : "For employees"}
          </span>
        </a>
        {hr ? (
          <div className="relative my-auto hidden max-w-md py-12 lg:block">
            <p className="font-serif text-3xl leading-snug">Know what your people need to know.</p>
            <ul className="mt-8 space-y-4">
              {HR_POINTS.map((point) => (
                <li key={point} className="flex gap-3 text-nav-muted">
                  <span className="mt-0.5 inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-pen text-nav">
                    <Icon name="check" />
                  </span>
                  {point}
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <figure className="relative my-auto hidden max-w-md py-12 lg:block">
            <p className="text-nav-muted">How much notice do I give for annual leave?</p>
            <blockquote className="mt-4 font-serif text-3xl leading-snug">
              “Requests must be submitted{" "}
              <mark className="bg-pen box-decoration-clone px-1 text-nav">at least 2 weeks before</mark> the first day of leave.”
            </blockquote>
            <figcaption className="mt-5 text-sm text-nav-muted">An example. Every answer is tied to the policy it came from.</figcaption>
          </figure>
        )}
      </div>
      <main className="flex items-start justify-center px-5 py-10 sm:px-10 lg:items-center">
        <div className="animate-rise w-full max-w-md">
          <h1 className="font-serif text-4xl leading-tight font-medium text-balance">{title}</h1>
          <div className="mt-3 mb-8 text-ink-2">{intro}</div>
          {children}
          {footer ? <div className="mt-8 space-y-2 border-t border-line pt-6 text-sm text-muted">{footer}</div> : null}
        </div>
      </main>
    </div>
  );
}

function Switch({ href, lead, label }: { href: string; lead: string; label: string }) {
  return (
    <p>
      {lead}{" "}
      <a href={href} className="font-medium text-accent underline-offset-4 hover:underline">
        {label}
      </a>
    </p>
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
    <Entry
      audience="hr"
      title="Set up Policy Pulse for your team"
      intro="About five minutes, no IT help needed."
      footer={
        <>
          <Switch href="/admin" lead="Already set up?" label="HR sign in" />
          <Switch href="/login" lead="Not HR?" label="Employee sign in" />
        </>
      }
    >
      <ol className="mb-8 grid grid-cols-3 gap-2 text-sm">
        {["Sign in", "Drop in your policies", "Share the link"].map((step, i) => (
          <li key={step} className="rounded-md border border-line bg-surface p-3">
            <span className="mb-1.5 inline-flex size-6 items-center justify-center rounded-full bg-nav text-xs font-semibold text-pen">{i + 1}</span>
            <span className="block font-medium text-ink-2">{step}</span>
          </li>
        ))}
      </ol>
      <form onSubmit={submit} className="space-y-5">
        {codeRequired ? (
          <Field label="Setup code" hint="Ask whoever installed Policy Pulse for this code. It keeps strangers from claiming your workspace.">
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

export function SignInScreen({
  company,
  google,
  onDone,
  audience = "employee",
  openSignup = false,
  notice,
}: {
  company: string | null;
  google: boolean;
  onDone: () => void;
  audience?: Audience;
  openSignup?: boolean;
  notice?: ReactNode;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useSubmit(() => api.signIn(email, password), onDone);
  const hr = audience === "hr";
  const footer = hr ? (
    <Switch href="/login" lead="Not HR?" label="Employee sign in" />
  ) : (
    <>
      {openSignup ? <Switch href="/signup" lead="New here?" label="Create an employee account" /> : null}
      <Switch href="/admin" lead="Work in HR?" label="Sign in to the HR dashboard" />
    </>
  );
  return (
    <Entry
      audience={audience}
      title={hr ? "HR sign in" : "Sign in"}
      intro={hr ? `Manage policies and questions for ${company ?? "your company"}.` : `Policy answers for everyone at ${company ?? "your company"}.`}
      footer={footer}
    >
      <form onSubmit={submit} className="space-y-5">
        {notice}
        <GoogleSignIn enabled={google} intent={hr ? "hr-sign-in" : "sign-in"} />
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
        <p className="text-sm text-muted">
          {hr ? "Forgot your password? Another HR admin can send you a new link." : "Forgot your password? Ask your HR team for a link."}
        </p>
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

/** Employees of a public demo make their own account; a company invites people instead. */
export function SignUpScreen({
  company,
  google,
  open,
  onDone,
}: {
  company: string | null;
  google: boolean;
  open: boolean;
  onDone: () => void;
}) {
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const { busy, error, submit } = useSubmit(() => api.signUp(form), onDone);
  const guest = useSubmit(() => api.guest(), onDone);
  const footer = (
    <>
      <Switch href="/login" lead="Already have an account?" label="Sign in" />
      <Switch href="/admin" lead="Work in HR?" label="Go to the HR dashboard" />
    </>
  );
  if (!open) {
    return (
      <Entry title="Ask HR for an invitation" intro={`Accounts at ${company ?? "your company"} are created by HR. They’ll send you a personal link.`} footer={footer}>
        <a href="/login" className="font-medium text-accent underline-offset-4 hover:underline">
          Go to sign in
        </a>
      </Entry>
    );
  }
  return (
    <Entry title="Create your account" intro={`Ask questions about the policies of ${company ?? "your company"}. Your questions stay private to you.`} footer={footer}>
      <form onSubmit={submit} className="space-y-5">
        <GoogleSignIn enabled={google} intent="signup" />
        <Field label="Your name">
          {(id) => <input id={id} required maxLength={120} autoComplete="name" value={form.name} onChange={set("name")} className={input} />}
        </Field>
        <Field label="Email">
          {(id) => <input id={id} type="email" required autoComplete="username" value={form.email} onChange={set("email")} className={input} />}
        </Field>
        <Field label="Password" hint={PASSWORD_HINT}>
          {(id, hint) => (
            <input id={id} aria-describedby={hint} type="password" required minLength={10} autoComplete="new-password" value={form.password} onChange={set("password")} className={input} />
          )}
        </Field>
        {error ? <ErrorNotice title="Account not created" message={error} /> : null}
        <Button type="submit" variant="primary" busy={busy} className="w-full text-base">
          {busy ? "Creating…" : "Create account"}
        </Button>
      </form>
      <div className="mt-5">
        {guest.error ? <ErrorNotice title="Couldn’t open the demo" message={guest.error} /> : null}
        <Button onClick={guest.submit} busy={guest.busy} variant="ghost" className="w-full">
          Just looking? Continue as a guest
        </Button>
      </div>
    </Entry>
  );
}
