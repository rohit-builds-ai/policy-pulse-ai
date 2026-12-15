"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ApiError, SIGNED_OUT, api, type Me, type QueryResult } from "@/lib/api";
import { AssistantView } from "@/components/AssistantView";
import { CommandPalette, type Command } from "@/components/CommandPalette";
import { DocumentsView } from "@/components/DocumentsView";
import { BrandMark, JoinScreen, SetupScreen, SignInScreen, SignUpScreen } from "@/components/Entry";
import { HomeView } from "@/components/HomeView";
import { Landing } from "@/components/Landing";
import { InboxView } from "@/components/InboxView";
import { OverviewView } from "@/components/OverviewView";
import { PeopleView } from "@/components/PeopleView";
import { PoliciesView } from "@/components/PoliciesView";
import { QuestionsView } from "@/components/QuestionsView";
import { SettingsView } from "@/components/SettingsView";
import { Avatar, Dialog, ErrorNotice, Icon, IconButton, Skeleton, ToastProvider, useAsync, type IconName } from "@/components/ui";

const VIEWS = {
  ask: { label: "Ask", icon: "ask", admin: false },
  questions: { label: "My questions", icon: "clock", admin: false },
  policies: { label: "Policies", icon: "documents", admin: false },
  overview: { label: "Overview", icon: "evaluation", admin: true },
  inbox: { label: "Inbox", icon: "inbox", admin: true },
  documents: { label: "Documents", icon: "upload", admin: true },
  people: { label: "People", icon: "people", admin: true },
  settings: { label: "Settings", icon: "settings", admin: true },
} as const satisfies Record<string, { label: string; icon: IconName; admin: boolean }>;
type View = keyof typeof VIEWS;
const viewsFor = (admin: boolean) => (Object.keys(VIEWS) as View[]).filter((v) => VIEWS[v].admin === admin);

/* The place lives in the URL hash ("#ask/<id>"), so Back, reload and bookmarks work. */
function subscribeHash(notify: () => void) {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
}
const useHash = () => useSyncExternalStore(subscribeHash, () => window.location.hash.slice(1), () => "");

function subscribeTheme(notify: () => void) {
  const observer = new MutationObserver(notify);
  observer.observe(document.documentElement, { attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}
const readDark = () => document.documentElement.dataset.theme === "dark";

function toggleTheme() {
  const next = readDark() ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem("theme", next);
  } catch {
    // Storage can be blocked; the theme still applies for this visit.
  }
}

/** "/" is for employees; "/admin" is HR's. Each has its own sign-in, sign-up and dashboard. */
export type Area = "public" | "admin";
export type Screen = "home" | "login" | "signup";

const GUEST_DOMAIN = "@guest.invalid";
export const isGuest = (me: Me) => me.user.email.endsWith(GUEST_DOMAIN);

async function loadSession() {
  const status = await api.workspace();
  if (!status.set_up) return { status, me: null };
  try {
    return { status, me: await api.me() };
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return { status, me: null };
    throw err;
  }
}

export function PolicyPulse({
  area,
  screen = "home",
  signedIn = false,
}: {
  area: Area;
  screen?: Screen;
  /** The request carried a session cookie: show loading, not the landing page. */
  signedIn?: boolean;
}) {
  return (
    <ToastProvider>
      <Gate area={area} screen={screen} hasSession={signedIn} />
    </ToastProvider>
  );
}

/** Decides between setup, an invitation, sign-in and the app. */
function Gate({ area, screen, hasSession }: { area: Area; screen: Screen; hasSession: boolean }) {
  const hash = useHash();
  const session = useAsync(loadSession, "session");
  const { data, reload } = session;
  const signedIn = Boolean(data?.me);

  useEffect(() => {
    // A session that ends while someone is working leads back to sign-in.
    const onSignedOut = () => signedIn && reload();
    // Coming back to the tab refreshes the unread counts.
    const onReturn = () => signedIn && document.visibilityState === "visible" && reload();
    window.addEventListener(SIGNED_OUT, onSignedOut);
    document.addEventListener("visibilitychange", onReturn);
    return () => {
      window.removeEventListener(SIGNED_OUT, onSignedOut);
      document.removeEventListener("visibilitychange", onReturn);
    };
  }, [signedIn, reload]);

  // Signing in or up from a sign-in page leads to that area's dashboard.
  const enter = () => {
    if (screen !== "home") {
      window.location.assign(area === "admin" ? "/admin" : "/#ask");
      return;
    }
    window.location.hash = area === "admin" ? "overview" : "ask";
    reload();
  };
  const me = data?.me ?? null;

  useEffect(() => {
    // Someone already signed in has no use for a sign-in page.
    if (me && screen !== "home" && !(area === "admin" && (isGuest(me) || me.user.role !== "admin")))
      window.location.replace(area === "admin" ? "/admin" : "/");
  }, [me, screen, area]);

  if (!data) {
    // A public landing page must still render when the demo API is unreachable:
    // blocking on a network fetch is what made the page a blank shell for crawlers.
    if (area === "public" && screen === "home" && !hasSession) return <Landing />;
    return (
      <main className="mx-auto max-w-lg px-5 py-24">
        {session.error ? (
          <ErrorNotice title="Not connected" message={session.error} onRetry={reload} />
        ) : (
          <Skeleton label="Opening Policy Pulse" />
        )}
      </main>
    );
  }
  const s = data.status;
  const google = s.google;

  if (area === "admin") {
    // HR's side: create the workspace, sign in, then the HR dashboard.
    if (!s.set_up) return <SetupScreen codeRequired={s.setup_code_required} google={google} onDone={enter} />;
    if (!data.me || isGuest(data.me) || data.me.user.role !== "admin") {
      const notice =
        data.me && !isGuest(data.me) ? (
          <p className="rounded-md bg-warn-soft px-4 py-3 text-sm text-warn">
            You’re signed in as an employee. Sign in with an HR account to continue.
          </p>
        ) : screen === "signup" ? (
          <p className="rounded-md bg-accent-soft px-4 py-3 text-sm text-accent">
            This workspace is already set up. HR admins join by invitation from another admin.
          </p>
        ) : null;
      return <SignInScreen audience="hr" company={s.name} google={google} onDone={enter} notice={notice} />;
    }
    if (data.me.setup === "active") return <AssistantView me={data.me} onLeave={reload} />;
    return <Workspace key={data.me.user.id} area="admin" me={data.me} refresh={reload} offline={session.error} />;
  }

  // The employees' side.
  if (hash.startsWith("join/")) {
    if (!s.set_up) return <NotReady />;
    return <JoinScreen token={hash.slice(5)} company={s.name} google={google} onDone={enter} />;
  }
  if (data.me) return <Workspace key={data.me.user.id} area="public" me={data.me} refresh={reload} offline={session.error} />;
  // The landing page's "Ask a question now" is a plain link to /#ask, so it works
  // before any script runs. Arriving there without a session starts a guest one.
  if (screen === "home" && s.guest_access && (hash === "ask" || hash.startsWith("ask/")))
    return <GuestStart onReady={reload} />;
  if (screen === "home" && s.public_demo) return <Landing />;
  if (!s.set_up) return <NotReady />;
  if (screen === "signup") return <SignUpScreen company={s.name} google={google} open={s.guest_access} onDone={enter} />;
  return <SignInScreen company={s.name} google={google} onDone={enter} openSignup={s.guest_access} />;
}

/** Starts a throwaway guest session, then opens the Ask page. */
function GuestStart({ onReady }: { onReady: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  const start = useCallback(() => {
    setError(null);
    api.guest().then(onReady, (err: unknown) =>
      setError(err instanceof ApiError ? err.message : "The demo could not start. Check your connection and try again."),
    );
  }, [onReady]);

  useEffect(() => {
    // Once per visit, even when React runs effects twice in development.
    if (started.current) return;
    started.current = true;
    start();
  }, [start]);

  return (
    <main className="mx-auto max-w-lg px-5 py-24">
      {error ? (
        <div className="grid gap-4">
          <ErrorNotice title="The demo did not start" message={error} onRetry={start} />
          <p className="text-sm text-muted">
            <a className="underline underline-offset-4" href="/login">
              Sign in instead
            </a>
          </p>
        </div>
      ) : (
        <Skeleton label="Opening the demo" />
      )}
    </main>
  );
}

function NotReady() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center gap-4 px-5 py-24">
      <BrandMark />
      <h1 className="font-display text-3xl">Policy Pulse isn’t set up yet</h1>
      <p className="text-muted">HR sets it up once, with the company’s policies. Employees then ask here.</p>
      <a href="/admin" className="font-medium text-pen underline underline-offset-4">
        HR: set it up at /admin
      </a>
    </main>
  );
}

function Workspace({ area, me, refresh, offline }: { area: Area; me: Me; refresh: () => void; offline: string | null }) {
  const isAdmin = me.user.role === "admin";
  // Each area is its own dashboard: HR's views at /admin, the employees' at /.
  const allowed = viewsFor(area === "admin");
  const [name, param = ""] = useHash().split("/");
  const view: View = allowed.find((v) => v === name) ?? allowed[0];
  const dark = useSyncExternalStore(subscribeTheme, readDark, () => false);
  // Answers already fetched on this visit, so going back to one is instant.
  const [answers, setAnswers] = useState<Record<string, QueryResult>>({});
  const [menuOpen, setMenuOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);

  const go = useCallback((to: string) => {
    window.location.hash = to;
    setMenuOpen(false);
    window.scrollTo({ top: 0 });
  }, [setMenuOpen]);
  const remember = useCallback((a: QueryResult) => setAnswers((all) => ({ ...all, [a.query_id]: a })), []);
  const signOut = useCallback(async () => {
    await api.signOut().catch(() => {});
    // A fresh load of the landing page: a clean address, nothing of the session
    // left in memory, and Back does not return to the signed-in page.
    window.location.replace("/");
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  useEffect(() => {
    document.title = `${VIEWS[view].label} · Policy Pulse`;
  }, [view]);

  const commands: Command[] = [
    ...allowed.map((v) => ({ label: `Go to ${VIEWS[v].label}`, icon: VIEWS[v].icon, run: () => go(v) })),
    { label: dark ? "Use light theme" : "Use dark theme", icon: dark ? "sun" : "moon", run: toggleTheme },
    { label: "Sign out", icon: "signout", run: signOut },
  ];
  const counts: Partial<Record<View, number>> = { questions: me.unread, inbox: me.waiting };
  const navigation = (
    <Navigation area={area} me={me} view={view} counts={counts} isAdmin={isAdmin} onSelect={go} onSignOut={signOut} />
  );

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        onClick={(e) => {
          e.preventDefault(); // the hash selects the view
          mainRef.current?.focus();
        }}
        className="fixed top-2 left-2 z-50 -translate-y-20 rounded-sm bg-accent px-4 py-2.5 text-sm font-medium text-on-accent focus:translate-y-0"
      >
        Skip to content
      </a>

      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 bg-nav lg:block">{navigation}</aside>
      <Dialog kind="menu" title="Menu" open={menuOpen} onClose={() => setMenuOpen(false)}>
        {navigation}
      </Dialog>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-16 items-center gap-1 border-b border-line bg-surface px-2 sm:px-6 lg:px-10">
          <IconButton icon="menu" label="Open menu" onClick={() => setMenuOpen(true)} className="lg:hidden" />
          <h1 className="mr-auto px-1 text-lg font-semibold">{VIEWS[view].label}</h1>
          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-sm px-3 text-sm text-muted transition hover:bg-surface-muted hover:text-ink"
          >
            <Icon name="search" />
            <span className="sr-only sm:not-sr-only">Go to</span>
            <kbd className="hidden rounded border border-line-strong px-1.5 font-sans text-xs sm:inline">Ctrl K</kbd>
          </button>
          <IconButton icon={dark ? "sun" : "moon"} label={dark ? "Use light theme" : "Use dark theme"} onClick={toggleTheme} />
        </header>

        <main ref={mainRef} id="main" tabIndex={-1} className="mx-auto w-full max-w-[1200px] flex-1 px-4 py-6 outline-none sm:px-6 lg:px-10 lg:py-10">
          {offline ? (
            <div className="mb-6">
              <ErrorNotice title="Not connected" message={offline} onRetry={refresh} />
            </div>
          ) : null}
          <div key={view} className="animate-rise">
            {view === "ask" ? (
              <HomeView me={me} answerId={param} answers={answers} onAnswer={remember} go={go} />
            ) : view === "questions" ? (
              <QuestionsView me={me} go={go} refresh={refresh} />
            ) : view === "policies" ? (
              <PoliciesView me={me} openId={param} go={go} />
            ) : view === "overview" ? (
              <OverviewView go={go} refresh={refresh} setupPaused={me.setup === "paused"} />
            ) : view === "inbox" ? (
              <InboxView refresh={refresh} />
            ) : view === "documents" ? (
              <DocumentsView maxUploadMb={me.max_upload_mb} refresh={refresh} />
            ) : view === "people" ? (
              <PeopleView me={me} refresh={refresh} />
            ) : (
              <SettingsView me={me} refresh={refresh} />
            )}
          </div>
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} commands={commands} />
    </div>
  );
}

function Navigation({
  area,
  me,
  view,
  counts,
  isAdmin,
  onSelect,
  onSignOut,
}: {
  area: Area;
  me: Me;
  view: View;
  counts: Partial<Record<View, number>>;
  isAdmin: boolean;
  onSelect: (v: View) => void;
  onSignOut: () => void;
}) {
  const item = (v: View) => (
    <li key={v}>
      <button
        type="button"
        onClick={() => onSelect(v)}
        aria-current={view === v ? "page" : undefined}
        className={`relative flex min-h-11 w-full items-center gap-3 rounded-sm px-3 text-left text-sm font-medium outline-offset-[-2px] transition focus-visible:outline-pen ${
          view === v ? "bg-nav-hover text-nav-ink" : "text-nav-muted hover:bg-nav-hover hover:text-nav-ink"
        }`}
      >
        {view === v ? <span aria-hidden className="absolute inset-y-2.5 left-0 w-1 rounded-full bg-pen" /> : null}
        <Icon name={VIEWS[v].icon} />
        {VIEWS[v].label}
        {counts[v] ? (
          <span className="ml-auto rounded-full bg-pen px-2 text-xs leading-5 font-bold text-nav tabular-nums">
            {counts[v]}
            <span className="sr-only"> new</span>
          </span>
        ) : null}
      </button>
    </li>
  );
  return (
    <div className="flex h-full flex-col text-nav-ink">
      <div className="flex h-20 shrink-0 items-center gap-3 px-5">
        <BrandMark />
        <p className="min-w-0 leading-tight">
          <span className="block font-semibold">Policy Pulse</span>
          <span className="block truncate text-sm text-nav-muted">{me.workspace.name}</span>
        </p>
      </div>
      <nav aria-label="Main" className="scroll-thin min-h-0 flex-1 overflow-y-auto px-3">
        {area === "admin" ? (
          <p className="mb-2 px-3">
            <span className="rounded-full bg-pen px-2.5 py-0.5 text-xs font-semibold text-nav">HR dashboard</span>
          </p>
        ) : null}
        <ul className="space-y-1">{viewsFor(area === "admin").map(item)}</ul>
        {isAdmin ? (
          <a
            href={area === "admin" ? "/" : "/admin"}
            className="mt-6 flex min-h-11 items-center gap-3 rounded-sm border border-nav-hover px-3 text-sm font-medium text-nav-muted transition hover:bg-nav-hover hover:text-nav-ink focus-visible:outline-pen"
          >
            <Icon name={area === "admin" ? "ask" : "evaluation"} />
            {area === "admin" ? "Open the employee view" : "Open the HR dashboard"}
          </a>
        ) : null}
      </nav>
      <div className="flex shrink-0 items-center gap-3 border-t border-nav-hover p-3">
        <Avatar name={me.user.name} />
        <p className="min-w-0 flex-1 text-sm leading-tight">
          <span className="block truncate font-medium">{me.user.name}</span>
          <span className="block truncate text-nav-muted">{isAdmin ? "HR admin" : isGuest(me) ? "Trying it as an employee" : "Employee"}</span>
        </p>
        {isGuest(me) ? (
          <a
            href="/admin"
            className="inline-flex min-h-11 items-center rounded-sm px-3 text-sm font-medium text-nav-muted transition hover:bg-nav-hover hover:text-nav-ink focus-visible:outline-pen"
          >
            HR sign in
          </a>
        ) : (
          <button
            type="button"
            aria-label="Sign out"
            title="Sign out"
            onClick={onSignOut}
            className="inline-flex size-11 items-center justify-center rounded-sm text-nav-muted transition hover:bg-nav-hover hover:text-nav-ink focus-visible:outline-pen"
          >
            <Icon name="signout" />
          </button>
        )}
      </div>
    </div>
  );
}
