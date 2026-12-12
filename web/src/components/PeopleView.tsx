"use client";

import { useId, useState } from "react";
import { api, inviteUrl, type Me, type Person, type PersonWithLink, type Role } from "@/lib/api";
import {
  Avatar,
  Badge,
  Button,
  Card,
  Dialog,
  ErrorNotice,
  Field,
  Icon,
  Skeleton,
  errorMessage,
  inputClass,
  plural,
  useAsync,
  useToast,
} from "./ui";

export function PeopleView({ me, refresh }: { me: Me; refresh: () => void }) {
  const { data, error, reload } = useAsync(api.people, "people");
  const [filter, setFilter] = useState("");
  const [inviting, setInviting] = useState(false);
  const [links, setLinks] = useState<{ people: PersonWithLink[]; open: boolean }>({ people: [], open: false });
  const toast = useToast();
  const shown = data?.items.filter((p) => `${p.name} ${p.email}`.toLowerCase().includes(filter.trim().toLowerCase()));

  const change = async (person: Person, update: { role?: Role; active?: boolean }, message: string) => {
    try {
      await api.updatePerson(person.id, update);
      toast(message);
      reload();
      if (person.id === me.user.id) refresh();
    } catch (err) {
      toast(errorMessage(err));
    }
  };
  const newLink = async (person: Person) => {
    try {
      setLinks({ people: [await api.newLink(person.id)], open: true });
    } catch (err) {
      toast(errorMessage(err));
    }
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-xl text-ink-2">Employees can ask questions and read policies. HR admins can also manage everything in this section.</p>
        <Button variant="primary" onClick={() => setInviting(true)}>
          <Icon name="people" size={16} />
          Invite people
        </Button>
      </div>
      {error ? (
        <div className="mb-5">
          <ErrorNotice title="The list didn’t load" message={error} onRetry={reload} />
        </div>
      ) : null}
      <Card>
        <div className="border-b border-line p-3">
          <input
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            aria-label="Find a person"
            placeholder="Find by name or email"
            className={`${inputClass} w-full sm:w-80`}
          />
        </div>
        {!shown ? (
          <Skeleton label="Loading people" rows={5} />
        ) : shown.length === 0 ? (
          <p className="px-5 py-6 text-muted">Nobody matches “{filter}”.</p>
        ) : (
          <ul className="divide-y divide-line">
            {shown.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3">
                <Avatar name={p.name} />
                <p className="min-w-0 flex-1 basis-40 leading-tight">
                  <span className="block font-medium break-words">
                    {p.name}
                    {p.id === me.user.id ? <span className="font-normal text-muted"> (you)</span> : null}
                  </span>
                  <span className="block text-sm break-all text-muted">
                    {p.email}
                    {p.google ? <span className="break-normal"> · uses Google</span> : null}
                  </span>
                </p>
                {!p.active ? <Badge tone="danger">No access</Badge> : p.joined ? null : <Badge tone="neutral">Invited</Badge>}
                {p.active ? (
                  <>
                    <select
                      aria-label={`Role of ${p.name}`}
                      value={p.role}
                      onChange={(e) => change(p, { role: e.target.value as Role }, `${p.name}’s role changed`)}
                      className={inputClass}
                    >
                      <option value="employee">Employee</option>
                      <option value="admin">HR admin</option>
                    </select>
                    <Button variant="ghost" aria-label={`${p.joined ? "Reset password of" : "New link for"} ${p.name}`} onClick={() => newLink(p)}>
                      {p.joined ? "Reset password" : "New link"}
                    </Button>
                    {p.id === me.user.id ? null : (
                      <Button variant="ghost" aria-label={`Remove access for ${p.name}`} className="text-danger" onClick={() => change(p, { active: false }, `${p.name} can no longer sign in`)}>
                        Remove access
                      </Button>
                    )}
                  </>
                ) : (
                  <Button aria-label={`Restore access for ${p.name}`} onClick={() => change(p, { active: true }, `${p.name} can sign in again`)}>
                    Restore access
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <InviteDialog
        open={inviting}
        onClose={() => setInviting(false)}
        onInvited={(people) => {
          setInviting(false);
          setLinks({ people, open: true });
          reload();
        }}
      />
      <LinksDialog people={links.people} company={me.workspace.name} google={me.google} open={links.open} onClose={() => setLinks((l) => ({ ...l, open: false }))} />
    </div>
  );
}

function InviteDialog({ open, onClose, onInvited }: { open: boolean; onClose: () => void; onInvited: (people: PersonWithLink[]) => void }) {
  const formId = useId();
  const [text, setText] = useState("");
  const [role, setRole] = useState<Role>("employee");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const emails = text.split(/[\s,;]+/).filter(Boolean);

  const invite = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.invite(emails, role);
      setText("");
      onInvited(res.items);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      title="Invite people"
      open={open}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" form={formId} variant="primary" busy={busy} disabled={!emails.length}>
            {busy ? "Creating…" : emails.length > 1 ? `Create ${emails.length} links` : "Create link"}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={invite} className="space-y-4 p-5">
        <Field label="Email addresses" hint="Paste as many as you like, separated by commas, spaces or new lines.">
          {(id, hint) => (
            <textarea id={id} aria-describedby={hint} rows={4} value={text} onChange={(e) => setText(e.target.value)} className={`${inputClass} w-full py-2.5`} />
          )}
        </Field>
        <Field label="Role">
          {(id) => (
            <select id={id} value={role} onChange={(e) => setRole(e.target.value as Role)} className={`${inputClass} w-full`}>
              <option value="employee">Employee</option>
              <option value="admin">HR admin</option>
            </select>
          )}
        </Field>
        {error ? <ErrorNotice title="Nobody was invited" message={error} /> : null}
      </form>
    </Dialog>
  );
}

/** Email isn't connected, so HR passes the links on. They can't be shown again. */
function LinksDialog({ people, company, google, open, onClose }: { people: PersonWithLink[]; company: string; google: boolean; open: boolean; onClose: () => void }) {
  const toast = useToast();
  const copy = (text: string, done: string) =>
    navigator.clipboard.writeText(text).then(
      () => toast(done),
      () => toast("The browser blocked copying. Select the link instead"),
    );
  return (
    <Dialog
      title={people.length === 1 ? "Personal link" : "Personal links"}
      open={open}
      onClose={onClose}
      footer={
        <>
          {people.length > 1 ? (
            <Button onClick={() => copy(people.map((p) => `${p.email}\t${inviteUrl(p.token)}`).join("\n"), `${plural(people.length, "link")} copied`)}>
              Copy all
            </Button>
          ) : null}
          <Button variant="primary" onClick={onClose}>
            Done
          </Button>
        </>
      }
    >
      <div className="p-5">
        <p className="text-sm text-ink-2">
          Send each person their own link. It works once, for 7 days, and lets whoever opens it join as that person. It won’t be shown
          again, but you can always make a new one.
          {google ? " People whose work email is with Google can also just choose “Continue with Google”, without a link." : ""}
        </p>
        <ul className="mt-4 space-y-4">
          {people.map((p) => {
            const url = inviteUrl(p.token);
            const subject = encodeURIComponent(`Your link to Policy Pulse at ${company}`);
            const body = encodeURIComponent(`Use this link to choose your password. It works once, for 7 days:\n\n${url}`);
            return (
              <li key={p.id}>
                <p className="mb-1.5 text-sm font-medium break-all">{p.email}</p>
                <div className="flex flex-wrap gap-2">
                  <input readOnly aria-label={`Link for ${p.email}`} value={url} onFocus={(e) => e.target.select()} className={`${inputClass} min-w-0 flex-1 basis-40`} />
                  <Button aria-label={`Copy link for ${p.email}`} onClick={() => copy(url, "Link copied")}>
                    <Icon name="copy" size={16} />
                    Copy
                  </Button>
                  <a
                    href={`mailto:${p.email}?subject=${subject}&body=${body}`}
                    aria-label={`Email the link to ${p.email}`}
                    className="inline-flex min-h-11 items-center rounded-sm px-2 text-sm font-medium text-accent hover:underline"
                  >
                    Email
                  </a>
                </div>
              </li>
            );
          })}
        </ul>
      </div>
    </Dialog>
  );
}
