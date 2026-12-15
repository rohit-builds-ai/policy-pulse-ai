import type { CSSProperties, ReactNode } from "react";
import { BrandMark } from "./Entry";
import { Icon, type IconName } from "./ui";
import type { WorkspaceStatus } from "@/lib/api";
import { CAPTERRA, COMPARISON, FAQ, SITE, STACK } from "@/content/site";
import Aurora from "./reactbits/Aurora";
import Magnet from "./reactbits/Magnet";
import ShinyText from "./reactbits/ShinyText";
import SpotlightCard from "./reactbits/SpotlightCard";

/** Stagger index for `animate-rise`. */
const rise = (i: number) => ({ "--i": i }) as CSSProperties;

/** SpotlightCard draws its own surface; point it at the theme tokens so it follows light and dark mode. */
const CARD_THEME = {
  "--spotlight-card-surface": "var(--color-surface)",
  "--spotlight-card-border": "var(--color-line)",
  "--spotlight-card-shadow": "none",
} as CSSProperties;

const PEN_BUTTON =
  "inline-flex min-h-12 items-center gap-2 rounded-md bg-pen px-6 text-base font-semibold text-nav transition hover:brightness-95 focus-visible:outline-pen";

/** The public face of the demo. Every claim here is true of the shipped code; sources are linked. */
export function Landing({ status }: { status?: WorkspaceStatus | null }) {
  // The copy is static and server-rendered. Whether the demo is live only
  // changes which call to action is offered; the default assumes it is live.
  const ready = status ? status.guest_access : true;
  const company = status?.name ?? "a sample company";

  const primary = (label: string) =>
    ready ? (
      // A plain link on purpose: it works before scripts load, and the hash change
      // is what starts the guest session (next/link would not fire hashchange).
      // eslint-disable-next-line @next/next/no-html-link-for-pages
      <a href="/#ask" className={PEN_BUTTON}>
        {label}
        <Icon name="arrow" />
      </a>
    ) : (
      <a href="/admin/signup" className={PEN_BUTTON}>
        Create an HR workspace
        <Icon name="arrow" />
      </a>
    );

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <main>
        {/* ------------------------------------------------------------ hero */}
        <header className="relative isolate overflow-hidden bg-nav text-nav-ink">
          <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
            <Aurora
              colorStops={["#2353b5", "#ffd74a", "#1f3154"]}
              amplitude={0.9}
              blend={0.55}
              speed={0.5}
              opacity={0.45}
              mouseInteraction={false}
            />
          </div>

          <nav aria-label="Site" className="relative mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-5 sm:px-8">
            <p className="flex items-center gap-3 text-lg font-semibold whitespace-nowrap">
              <BrandMark />
              {SITE.name}
            </p>
            <div className="flex items-center gap-1 text-sm font-medium whitespace-nowrap">
              <a href={SITE.repo} className="hidden rounded-sm px-3 py-2 text-nav-muted transition hover:text-nav-ink focus-visible:outline-pen sm:block">
                GitHub
              </a>
              <a href="/login" className="rounded-sm px-2 py-2 text-nav-muted transition hover:text-nav-ink focus-visible:outline-pen sm:px-3">
                <span className="sm:hidden">Sign in</span>
                <span className="hidden sm:inline">Employee sign in</span>
              </a>
              <a href="/admin" className="rounded-sm border border-nav-hover px-2 py-2 transition hover:bg-nav-hover focus-visible:outline-pen sm:px-3">
                HR sign in
              </a>
            </div>
          </nav>

          <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-5 pt-10 pb-20 sm:px-8 lg:grid-cols-[minmax(0,11fr)_minmax(0,10fr)] lg:pt-16 lg:pb-28">
            <div className="animate-rise">
              <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-nav-hover bg-nav/60 px-3 py-1 text-sm">
                <span aria-hidden className="size-2 rounded-full bg-pen" />
                <ShinyText text="Open-source HR policy assistant" color="#b4c1d8" shineColor="#ffffff" speed={3} />
              </p>
              <h1 className="font-serif text-5xl leading-[1.05] font-medium text-balance sm:text-6xl">
                HR policy answers, with <mark className="bg-pen box-decoration-clone px-1.5 text-nav">the line</mark> they came from
              </h1>
              <p className="mt-6 max-w-xl text-lg text-nav-muted">
                <strong className="font-semibold text-nav-ink">Your people ask in their own words, at any hour.</strong> Policy Pulse finds the
                clause in your handbook, answers in a sentence and quotes the line. If your policies don’t cover the question, it says so and
                sends it to HR.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-3">
                <Magnet padding={60} magnetStrength={6}>
                  {primary("Ask the demo a question")}
                </Magnet>
                <a
                  href="#how"
                  className="inline-flex min-h-12 items-center rounded-md px-5 text-base font-medium text-nav-ink transition hover:bg-nav-hover focus-visible:outline-pen"
                >
                  See how an answer is checked
                </a>
              </div>
              {ready ? (
                <p className="mt-4 text-sm text-nav-muted">
                  No sign-up. You join {company} as a guest employee. Or{" "}
                  <a href="/signup" className="font-medium text-nav-ink underline underline-offset-4">
                    create an account
                  </a>{" "}
                  to keep your questions.
                </p>
              ) : (
                <p className="mt-4 text-sm text-nav-muted">HR adds the policies first. After that, anyone can try it here without signing up.</p>
              )}
              <ul className="mt-10 flex flex-wrap gap-x-6 gap-y-2 text-sm text-nav-muted">
                {["Quotes the page and section", "Says when the policy is silent", "Free and open source (MIT)"].map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <span className="text-pen">
                      <Icon name="check" />
                    </span>
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            <ExampleAnswer />
          </div>
        </header>

        {/* ------------------------------------------------------------ risk */}
        <section aria-labelledby="risk-title" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <div className="grid gap-12 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:items-center">
            <div>
              <Kicker>The risk</Kicker>
              <h2 id="risk-title" className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
                A confident wrong answer costs more than a slow right one
              </h2>
              <p className="mt-5 text-lg text-ink-2">
                An employee who reads the wrong notice period the week they resign won’t raise a ticket. They’ll act on it, and HR finds out
                at the exit interview.
              </p>
              <p className="mt-4 text-ink-2">
                Policy Pulse puts the source line under each answer, so anyone can check it in the time it takes to read one sentence. When
                your handbook has nothing on a question, the assistant says that instead of filling the gap with a rule from somewhere else.
              </p>
            </div>
            <figure className="rounded-lg border border-line bg-surface p-6 sm:p-8">
              <div className="grid grid-cols-2 gap-6">
                <p>
                  <span className="block font-serif text-5xl font-medium text-accent">67%</span>
                  <span className="mt-2 block text-sm text-ink-2">are completely confident their HR chatbot is accurate</span>
                </p>
                <p>
                  <span className="block font-serif text-5xl font-medium text-accent">49%</span>
                  <span className="mt-2 block text-sm text-ink-2">have received complaints about it</span>
                </p>
              </div>
              <figcaption className="mt-6 border-t border-line pt-4 text-sm text-muted">
                Source:{" "}
                <a href={CAPTERRA.url} className="font-medium text-ink underline underline-offset-4 hover:text-accent">
                  {CAPTERRA.label}
                </a>
                .
              </figcaption>
            </figure>
          </div>
        </section>

        {/* ------------------------------------------------------------- how */}
        <section id="how" aria-labelledby="how-title" className="scroll-mt-6 border-y border-line bg-surface">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
            <SectionTitle id="how-title" kicker="How an answer is checked" title="Four checks stand between a question and an answer">
              The model writes the sentence. Policy Pulse decides what it may read and whether the result goes out.
            </SectionTitle>
            <ol className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              <Step n={1} icon="search" title="It reads the question the way people write it">
                “Can I WFH on Fridays?” lands on the remote work policy. Search runs on keywords and on meaning, so short forms and everyday
                words still find the clause.
              </Step>
              <Step n={2} icon="documents" title="It answers from your passages only">
                The model sees the five passages from your policies that match best, and nothing else. It has no route to the open web or to
                another company’s rules.
              </Step>
              <Step n={3} icon="check" title="It checks every citation">
                Each sentence has to point to a passage that exists. If a citation fails, Policy Pulse drops the answer and quotes the matching
                policy text instead.
              </Step>
              <Step n={4} icon="alert" title="It admits a gap">
                No supporting passage means no answer. The employee reads that the policies don’t cover it and can send the question to HR in
                one click.
              </Step>
            </ol>
          </div>
        </section>

        {/* ------------------------------------------------------------- gap loop */}
        <section aria-labelledby="loop-title" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <SectionTitle id="loop-title" kicker="When the handbook is silent" title="HR answers a new question once">
            A question your policies miss lands in HR’s inbox in the employee’s own words. Your reply goes back to them, and you can publish it
            for the next person who asks.
          </SectionTitle>
          <ol className="mt-12 grid gap-4 md:grid-cols-3">
            {[
              ["inbox", "An employee asks", "“Can I carry unused leave into next year?” Your policies don’t say. The employee taps Ask HR."],
              ["send", "HR replies from the inbox", "The question arrives with its wording intact. You answer it there, and the employee sees the reply."],
              ["people", "The next person gets an answer", "Publish the reply and Policy Pulse can quote it the next time someone asks, with its source."],
            ].map(([icon, title, body], i) => (
              <li key={title} className="relative rounded-lg border border-line bg-surface p-6">
                <span className="inline-flex size-10 items-center justify-center rounded-md bg-nav text-pen">
                  <Icon name={icon as IconName} />
                </span>
                <p className="mt-4 text-sm font-semibold text-accent">Step {i + 1}</p>
                <h3 className="mt-1 text-lg font-semibold">{title}</h3>
                <p className="mt-2 text-ink-2">{body}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* ------------------------------------------------------------- features */}
        <section aria-labelledby="features-title" className="border-y border-line bg-surface-2">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
            <SectionTitle id="features-title" kicker="What your people get" title="Built to be checked, by anyone who reads it" />
            <ul className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              <Feature icon="documents" title="The page and the section">
                Each answer links to the passage it quotes. One click opens the original line, highlighted in the document.
              </Feature>
              <Feature icon="alert" title="Silence over guesswork">
                With no passage to support it, the assistant says it can’t find the answer and offers a route to HR.
              </Feature>
              <Feature icon="inbox" title="One inbox for the gaps">
                Unanswered questions reach HR with the employee’s wording. Your reply answers them, and can answer the next person too.
              </Feature>
              <Feature icon="evaluation" title="A view of what people ask">
                HR sees the topics people ask about, the questions that went unanswered, low-rated answers and policies due for review.
              </Feature>
              <Feature icon="lock" title="Private by default">
                Each employee sees their own questions and nobody else’s. HR and employees sign in with separate roles.
              </Feature>
              <Feature icon="clock" title="Answers when the AI is busy">
                If every AI model is at its limit, Policy Pulse quotes the matching policy text. Your people still get the clause.
              </Feature>
            </ul>
          </div>
        </section>

        {/* ------------------------------------------------------------- for HR */}
        <section aria-labelledby="hr-title" className="mx-auto max-w-6xl px-5 pt-20 sm:px-8">
          <div className="grid gap-10 overflow-hidden rounded-lg border border-line bg-surface p-6 sm:p-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-center">
            <div>
              <Kicker>For HR teams</Kicker>
              <h2 id="hr-title" className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
                Set it up with the files you already have
              </h2>
              <p className="mt-4 text-ink-2">
                Sign in with Google and drop in the policy PDFs and Word files from your shared drive. The setup assistant reads them, fills in
                your company name and HR contact, and tests itself on common questions. You see each test answer with its source before anyone
                else does.
              </p>
              <p className="mt-3 text-ink-2">You don’t need an IT ticket, an AI key or a new document format.</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <a
                  href={ready ? "/admin" : "/admin/signup"}
                  className="inline-flex min-h-12 items-center gap-2 rounded-md bg-nav px-6 text-base font-semibold text-nav-ink transition hover:bg-nav-hover focus-visible:outline-pen"
                >
                  {ready ? "HR sign in" : "Create your HR workspace"}
                  <Icon name="arrow" />
                </a>
              </div>
            </div>
            <ol className="space-y-3">
              {[
                ["Sign in", "With your work Google account, or an email and password."],
                ["Drop in your policies", "PDF, Word or text. Leave, benefits, travel, conduct."],
                ["Check what it found", "Company details and answers to common questions, each with its source."],
                ["Share one link", "Employees ask in their own words. You see what they need."],
              ].map(([title, detail], i) => (
                <li key={title} className="flex gap-4 rounded-md bg-surface-2 p-4">
                  <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-pen text-sm font-bold text-nav">{i + 1}</span>
                  <div>
                    <p className="font-semibold">{title}</p>
                    <p className="text-sm text-ink-2">{detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ------------------------------------------------------------- comparison */}
        <section aria-labelledby="compare-title" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <SectionTitle id="compare-title" kicker="Compared" title="Policy Pulse next to the tools your team uses today" />
          <div className="mt-10 overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full min-w-[40rem] border-collapse text-left text-sm">
              <caption className="sr-only">Policy Pulse compared with a general AI chatbot and with search in a shared drive</caption>
              <thead>
                <tr className="border-b border-line">
                  <th scope="col" className="p-4 font-semibold text-muted">
                    <span className="sr-only">Feature</span>
                  </th>
                  {COMPARISON.columns.map((c, i) => (
                    <th key={c} scope="col" className={`p-4 font-semibold ${i === 0 ? "bg-accent-soft text-accent" : ""}`}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {COMPARISON.rows.map((row) => (
                  <tr key={row.label} className="border-b border-line last:border-b-0">
                    <th scope="row" className="p-4 font-medium">
                      {row.label}
                    </th>
                    {row.values.map((v, i) => (
                      <td key={i} className={`p-4 ${i === 0 ? "bg-accent-soft/60 font-medium" : "text-ink-2"}`}>
                        {v}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* ------------------------------------------------------------- open source */}
        <section aria-labelledby="stack-title" className="border-y border-line bg-surface">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
            <SectionTitle id="stack-title" kicker="Open source" title="Read the code behind every answer">
              Policy Pulse is MIT licensed. Run it on your own server, read the prompt and the citation check, and change what you need. The
              public demo runs on the free plans of Render, Vercel and Neon.
            </SectionTitle>
            <dl className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STACK.map((s) => (
                <div key={s.term} className="rounded-lg border border-line bg-surface-2 p-5">
                  <dt className="text-sm font-semibold tracking-wide text-accent uppercase">{s.term}</dt>
                  <dd className="mt-2 text-ink-2">{s.detail}</dd>
                </div>
              ))}
            </dl>
            <a
              href={SITE.repo}
              className="mt-8 inline-flex min-h-11 items-center gap-2 rounded-md border border-line-strong px-5 font-medium transition hover:bg-surface-2 focus-visible:outline-accent"
            >
              Read the source on GitHub
              <Icon name="arrow" />
            </a>
          </div>
        </section>

        {/* ------------------------------------------------------------- FAQ */}
        <section aria-labelledby="faq-title" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <SectionTitle id="faq-title" kicker="Questions" title="Questions HR teams ask before they try it" />
          <div className="mt-12 grid gap-x-12 gap-y-10 lg:grid-cols-2">
            {FAQ.map((f) => (
              <div key={f.q}>
                <h3 className="text-lg font-semibold">{f.q}</h3>
                <p className="mt-2 text-ink-2">{f.a}</p>
              </div>
            ))}
          </div>
        </section>

        {/* ------------------------------------------------------------- last call */}
        <section aria-labelledby="cta-title" className="px-5 pb-20 sm:px-8">
          <div className="relative isolate mx-auto max-w-6xl overflow-hidden rounded-lg bg-nav px-6 py-14 text-center text-nav-ink sm:px-12">
            <div aria-hidden className="pointer-events-none absolute -top-24 left-1/2 -z-10 size-80 -translate-x-1/2 rounded-full bg-pen/10 blur-3xl" />
            <h2 id="cta-title" className="font-serif text-4xl font-medium text-balance">
              Ask it the question your team asks every week
            </h2>
            <p className="mx-auto mt-4 max-w-xl text-nav-muted">
              {ready
                ? `Ask it as a guest employee of ${company}. You don’t need an account or an install.`
                : "Set it up as HR, then share this page with your people."}
            </p>
            <div className="mt-8 flex justify-center">{primary("Ask the demo a question")}</div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-muted sm:px-8">
          <p className="flex items-center gap-2">
            <BrandMark size={22} />
            {SITE.name} is open source under the MIT license. The demo answers from a synthetic sample company’s policies.
          </p>
          <p className="flex gap-4">
            <a href={SITE.repo} className="hover:text-ink">
              GitHub
            </a>
            <a href="/login" className="hover:text-ink">
              Employee sign in
            </a>
            <a href="/admin" className="hover:text-ink">
              HR sign in
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
}

/** A worked example, so the page shows the product before anyone clicks. */
function ExampleAnswer() {
  return (
    <figure aria-label="Example answer" className="relative">
      <div className="animate-rise rounded-lg border border-nav-hover bg-surface p-5 text-ink shadow-2xl shadow-black/30 sm:p-6" style={rise(2)}>
        <div className="flex justify-end">
          <p className="max-w-[85%] rounded-lg rounded-br-sm bg-accent px-4 py-2.5 text-on-accent">Can I take time off when my baby is born?</p>
        </div>
        <div className="mt-5 flex gap-3">
          <span aria-hidden className="mt-0.5 shrink-0">
            <BrandMark size={26} />
          </span>
          <div className="min-w-0">
            <p className="font-serif text-lg leading-relaxed">
              Yes. Eligible employees receive{" "}
              <mark className="rounded-sm bg-mark box-decoration-clone px-1 text-ink">16 weeks of paid parental leave</mark> after the birth or
              adoption of a child.<sup className="ml-0.5 font-sans text-xs font-semibold text-accent">[1]</sup>
            </p>
            <div className="mt-4 animate-rise rounded-md border border-line bg-surface-2 p-3 text-sm" style={rise(6)}>
              <p className="flex items-center gap-2 font-medium text-ink-2">
                <Icon name="documents" />
                Leave Policy · page 3 · Parental leave
              </p>
              <p className="mt-1.5 line-clamp-2 text-muted">“Eligible employees receive 16 weeks of paid parental leave after the birth or adoption of a child…”</p>
            </div>
            <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
              <Icon name="check" />
              Citation checked against 1 policy
            </p>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-sm text-nav-muted">An example answer from a synthetic policy.</figcaption>
    </figure>
  );
}

function Kicker({ children }: { children: ReactNode }) {
  return <p className="text-sm font-semibold tracking-wide text-accent uppercase">{children}</p>;
}

function SectionTitle({ id, kicker, title, children }: { id: string; kicker: string; title: string; children?: ReactNode }) {
  return (
    <div className="max-w-2xl">
      <Kicker>{kicker}</Kicker>
      <h2 id={id} className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
        {title}
      </h2>
      {children ? <p className="mt-4 text-lg text-ink-2">{children}</p> : null}
    </div>
  );
}

function Step({ n, icon, title, children }: { n: number; icon: IconName; title: string; children: ReactNode }) {
  return (
    <li className="relative rounded-lg border border-line bg-surface-2 p-6">
      <div className="flex items-center justify-between">
        <span className="inline-flex size-11 items-center justify-center rounded-md bg-accent-soft text-accent">
          <Icon name={icon} />
        </span>
        <span aria-hidden className="font-serif text-5xl leading-none text-line-strong">
          {n}
        </span>
      </div>
      <h3 className="mt-5 text-lg font-semibold">{title}</h3>
      <p className="mt-2 text-ink-2">{children}</p>
    </li>
  );
}

function Feature({ icon, title, children }: { icon: IconName; title: string; children: ReactNode }) {
  return (
    <li className="h-full">
      <SpotlightCard theme="light" spotlightColor="var(--color-accent)" intensity={0.12} className="h-full !rounded-lg !p-6" style={CARD_THEME}>
        <span className="inline-flex size-10 items-center justify-center rounded-md bg-nav text-pen">
          <Icon name={icon} />
        </span>
        <h3 className="mt-4 font-semibold">{title}</h3>
        <p className="mt-1 text-ink-2">{children}</p>
      </SpotlightCard>
    </li>
  );
}
