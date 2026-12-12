"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type ReactNode,
} from "react";

/** Load data on mount and whenever `key` changes. Previous data stays visible while refreshing. */
export function useAsync<T>(load: () => Promise<T>, key: string) {
  const [nonce, setNonce] = useState(0);
  const token = `${key}#${nonce}`;
  const [state, setState] = useState<{ token: string; data: T | null; error: string | null }>({
    token: "",
    data: null,
    error: null,
  });
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    let current = true;
    loadRef.current().then(
      (data) => current && setState({ token, data, error: null }),
      (err: unknown) => current && setState((s) => ({ token, data: s.data, error: errorMessage(err) })),
    );
    return () => {
      current = false;
    };
  }, [token]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data: state.data, error: state.error, loading: state.token !== token, reload };
}

export function errorMessage(err: unknown): string {
  // fetch() rejects with a TypeError when nothing answers at all.
  if (err instanceof TypeError) return "Can’t reach the Policy Pulse server. Check that it is running, then try again.";
  return err instanceof Error ? err.message : "Something went wrong. Try again.";
}

/* ------------------------------------------------------------------ icons */

const ICONS = {
  home: "M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-6h4v6",
  inbox: "M4 13l2.5-8h11L20 13v6H4v-6ZM4 13h5a3 3 0 0 0 6 0h5",
  people: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 6.3M18 14.2a6.5 6.5 0 0 1 3.5 5.8",
  signout: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  send: "M20 4 3.5 10.5l6.5 3 3 6.5L20 4ZM10 13.5 20 4",
  lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
  trash: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  ask: "M21 12a8 8 0 0 1-8 8H4l2.2-3A8 8 0 1 1 21 12Z",
  documents: "M14 3v5h5M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5ZM9 13h6M9 17h4",
  evaluation: "M4 20h16M7 20v-7M12 20V5M17 20v-10",
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5v5M9 14.5v5",
  menu: "M4 7h16M4 12h16M4 17h16",
  close: "M6 6l12 12M18 6 6 18",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM20 20l-4-4",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 3v1.5M12 19.5V21M3 12h1.5M19.5 12H21M5.6 5.6l1.1 1.1M17.3 17.3l1.1 1.1M5.6 18.4l1.1-1.1M17.3 6.7l1.1-1.1",
  moon: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z",
  arrow: "M5 12h14M13 6l6 6-6 6",
  upload: "M12 16V4M7 9l5-5 5 5M5 20h14",
  download: "M12 4v12M7 11l5 5 5-5M5 20h14",
  check: "M5 12.5l4.5 4.5L19 7.5",
  alert: "M12 8v5M12 16.5v.1M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
  clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
  chevron: "m9 6 6 6-6 6",
  copy: "M9 9h10v11H9zM15 9V4H5v11h4",
  up: "M7 11v9H4v-9h3Zm0 0 4-7a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1 6a2 2 0 0 1-2 1.7H7",
  down: "M17 13V4h3v9h-3Zm0 0-4 7a2 2 0 0 1-2-2v-4H5.5a2 2 0 0 1-2-2.3l1-6a2 2 0 0 1 2-1.7H17",
} as const;
export type IconName = keyof typeof ICONS;

export function Icon({ name, size = 18, className = "" }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      aria-hidden
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      <path d={ICONS[name]} />
    </svg>
  );
}

/* --------------------------------------------------------------- controls */

const VARIANTS = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong",
  secondary: "border border-line-strong bg-surface text-ink-2 hover:bg-surface-muted hover:text-ink",
  ghost: "text-ink-2 hover:bg-surface-muted hover:text-ink",
  danger: "border border-danger/50 text-danger hover:bg-danger-soft",
};

export function buttonClass(variant: keyof typeof VARIANTS = "secondary", extra = "") {
  return `inline-flex min-h-11 items-center justify-center gap-2 rounded-sm px-3.5 text-sm font-medium whitespace-nowrap transition active:translate-y-px disabled:pointer-events-none disabled:opacity-50 ${VARIANTS[variant]} ${extra}`;
}

export function Button({
  variant = "secondary",
  busy = false,
  className = "",
  children,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof VARIANTS; busy?: boolean }) {
  return (
    <button type="button" {...rest} disabled={disabled || busy} aria-busy={busy || undefined} className={buttonClass(variant, className)}>
      {children}
    </button>
  );
}

export function IconButton({
  icon,
  label,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { icon: IconName; label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...rest}
      className={`inline-flex size-11 items-center justify-center rounded-sm text-muted transition hover:bg-surface-muted hover:text-ink ${className}`}
    >
      <Icon name={icon} />
    </button>
  );
}

export const inputClass =
  "min-h-11 rounded-sm border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-faint";

/** A label, its control and an optional hint, tied together for screen readers. */
export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: (id: string, hintId?: string) => ReactNode }) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      {children(id, hintId)}
      {hint ? (
        <p id={hintId} className="mt-1.5 text-sm text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

export function Avatar({ name }: { name: string }) {
  const words = name.trim().split(/\s+/);
  const initials = (words[0]?.[0] ?? "") + (words.length > 1 ? words[words.length - 1][0] : "");
  return (
    <span aria-hidden className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-accent-soft text-sm font-semibold text-accent uppercase">
      {initials}
    </span>
  );
}

/* ---------------------------------------------------------------- layout */

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-md border border-line bg-surface ${className}`}>{children}</section>;
}

export function PageIntro({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
      <p className="max-w-2xl text-ink-2">{children}</p>
      {actions}
    </div>
  );
}

export function Facts({ items }: { items: [label: string, value: ReactNode][] }) {
  return (
    <dl className="divide-y divide-line">
      {items.map(([label, value]) => (
        <div key={label} className="flex items-baseline justify-between gap-6 py-2.5 text-sm">
          <dt className="text-muted">{label}</dt>
          <dd className="min-w-0 text-right break-words text-ink tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/* ---------------------------------------------------------------- states */

const TONES = {
  ok: "bg-ok-soft text-ok",
  warn: "bg-warn-soft text-warn",
  danger: "bg-danger-soft text-danger",
  info: "bg-accent-soft text-accent",
  neutral: "bg-surface-muted text-ink-2",
};
export type Tone = keyof typeof TONES;
const TONE_ICON: Record<Tone, IconName> = { ok: "check", warn: "alert", danger: "close", info: "clock", neutral: "clock" };

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full py-0.5 pr-2.5 pl-1.5 text-xs font-medium whitespace-nowrap ${TONES[tone]}`}>
      <Icon name={TONE_ICON[tone]} size={13} />
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  if (status === "indexed") return <Badge tone="ok">In use</Badge>;
  if (status.startsWith("failed")) return <Badge tone="danger">Not read</Badge>;
  return <Badge tone="info">Reading</Badge>;
}

export function Notice({ tone, title, children, action }: { tone: Tone; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div role={tone === "danger" ? "alert" : undefined} className={`animate-rise flex items-start gap-3 rounded-md px-4 py-3 text-sm ${TONES[tone]}`}>
      <Icon name="alert" className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{title}</p>
        {children ? <div className="mt-0.5 text-ink-2">{children}</div> : null}
      </div>
      {action}
    </div>
  );
}

export function ErrorNotice({ title, message, onRetry }: { title: string; message: string; onRetry?: () => void }) {
  return (
    <Notice tone="danger" title={title} action={onRetry ? <Button onClick={onRetry}>Try again</Button> : null}>
      {message}
    </Notice>
  );
}

export function EmptyState({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="px-6 py-14 text-center">
      <p className="font-semibold text-ink">{title}</p>
      <p className="mx-auto mt-1 max-w-md text-sm text-muted">{children}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

export function Skeleton({ rows = 4, label }: { rows?: number; label: string }) {
  return (
    <div role="status" className="space-y-3 p-5">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="animate-pulse-soft h-5 rounded-sm bg-surface-muted" style={{ width: `${[92, 100, 78, 60][i % 4]}%` }} />
      ))}
    </div>
  );
}

/* --------------------------------------------------------------- dialogs */

/** Native modal dialog: focus trap, Escape and focus return come from the browser. */
export function Dialog({
  open,
  onClose,
  title,
  kind = "modal",
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  kind?: "modal" | "sheet" | "menu";
  children: ReactNode;
  footer?: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog?.open) dialog?.showModal();
    if (!open && dialog?.open) dialog.close();
  }, [open]);

  const shape = {
    modal: "modal m-auto w-[min(30rem,calc(100vw-2rem))] max-h-[85dvh] rounded-lg",
    sheet: "sheet my-0 mr-0 ml-auto h-dvh max-h-none w-[min(38rem,100vw)] max-w-none",
    menu: "sheet from-left my-0 ml-0 mr-auto h-dvh max-h-none w-[min(18rem,85vw)] max-w-none",
  }[kind];

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      className={`${shape} p-0 shadow-xl ${kind === "menu" ? "bg-nav" : "border border-line bg-surface text-ink"}`}
    >
      {kind === "menu" ? (
        <div className="flex h-full flex-col">
          <h2 id={titleId} className="sr-only">
            {title}
          </h2>
          <div className="min-h-0 flex-1">{children}</div>
          <button
            type="button"
            aria-label="Close"
            onClick={onClose}
            className="absolute top-4 right-2 inline-flex size-11 items-center justify-center rounded-sm text-nav-muted hover:bg-nav-hover hover:text-nav-ink focus-visible:outline-pen"
          >
            <Icon name="close" />
          </button>
        </div>
      ) : (
      <div className={`flex flex-col ${kind === "modal" ? "max-h-[85dvh]" : "h-full"}`}>
        <header className="flex items-center justify-between gap-3 border-b border-line py-2 pr-2 pl-5">
          <h2 id={titleId} className="min-w-0 truncate font-semibold">{title}</h2>
          <IconButton icon="close" label="Close" onClick={onClose} />
        </header>
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">{children}</div>
        {footer ? <footer className="flex flex-wrap justify-end gap-2 border-t border-line px-5 py-3">{footer}</footer> : null}
      </div>
      )}
    </dialog>
  );
}

/* ---------------------------------------------------------------- toasts */

const ToastContext = createContext<(message: string) => void>(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ id: number; message: string } | null>(null);
  const show = useCallback((message: string) => setToast({ id: Date.now(), message }), []);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);
  return (
    <ToastContext value={show}>
      {children}
      <div role="status" className="pointer-events-none fixed inset-x-4 bottom-5 z-50 flex justify-center">
        {toast ? (
          <p key={toast.id} className="animate-rise flex items-center gap-2 rounded-sm bg-ink px-4 py-2.5 text-sm text-canvas shadow-lg">
            <Icon name="check" size={16} />
            {toast.message}
          </p>
        ) : null}
      </div>
    </ToastContext>
  );
}

/* ------------------------------------------------------------ formatting */

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

// SQLite returns UTC timestamps without an offset.
const parse = (iso: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`);

export function formatDateTime(iso: string | null): string {
  return iso ? parse(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
}

/** "Today", "Yesterday", then the date. */
export function formatDay(iso: string): string {
  const date = parse(iso);
  const days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(date).setHours(0, 0, 0, 0)) / 86_400_000);
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  return date.toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** "Added today", "Added 4 Mar 2026". */
export const addedOn = (iso: string) => `Added ${formatDay(iso).replace(/^(Today|Yesterday)$/, (w) => w.toLowerCase())}`;

/** A calendar date with no time zone, such as a review date. */
export function formatCalendarDate(date: string): string {
  return new Date(`${date}T12:00:00`).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`;
}

export function location(page: number | null, section: string | null): string {
  return [page ? `Page ${page}` : null, section].filter(Boolean).join(" · ");
}
