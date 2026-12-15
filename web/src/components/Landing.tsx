import type { ReactNode } from "react";
import { BrandMark } from "./Entry";
import { Icon, type IconName } from "./ui";
import type { WorkspaceStatus } from "@/lib/api";

const REPO = "https://github.com/rohit-builds-ai/policy-pulse-ai";

/** The public face of the demo: what it does, then straight into trying it. */
export function Landing({ status }: { status?: WorkspaceStatus | null }) {
  // The marketing copy is static and server-rendered. Whether the demo is live
  // only changes which CTA is offered; the default assumes a live public demo.
  const ready = status ? status.guest_access : true;
  const company = status?.name ?? "the demo company";

  const primary = ready ? (
    <a
      href="/#ask"
      className="inline-flex min-h-12 items-center gap-2 rounded-md bg-pen px-6 text-base font-semibold text-nav transition hover:brightness-95 focus-visible:outline-pen"
    >
      Ask a question now
      <Icon name="arrow" />
    </a>
  ) : (
    <a
      href="/admin/signup"
      className="inline-flex min-h-12 items-center gap-2 rounded-md bg-pen px-6 text-base font-semibold text-nav transition hover:brightness-95 focus-visible:outline-pen"
    >
      Create an HR workspace
      <Icon name="arrow" />
    </a>
  );

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      {/* ------------------------------------------------------------------ hero */}
      <header className="relative overflow-hidden bg-nav text-nav-ink">
        <div aria-hidden className="pointer-events-none absolute -top-40 -right-40 size-[36rem] rounded-full bg-pen/10 blur-3xl" />
        <div aria-hidden className="pointer-events-none absolute -bottom-48 -left-32 size-[28rem] rounded-full bg-accent/20 blur-3xl" />

        <nav aria-label="Site" className="relative mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-5 sm:px-8">
          <p className="flex items-center gap-3 text-lg font-semibold">
            <BrandMark />
            Policy Pulse
          </p>
          <div className="flex items-center gap-1 text-sm font-medium">
            <a href={REPO} className="hidden rounded-sm px-3 py-2 text-nav-muted transition hover:text-nav-ink focus-visible:outline-pen sm:block">
              GitHub
            </a>
            <a href="/login" className="rounded-sm px-3 py-2 text-nav-muted transition hover:text-nav-ink focus-visible:outline-pen">
              Employee sign in
            </a>
            <a href="/admin" className="rounded-sm border border-nav-hover px-3 py-2 transition hover:bg-nav-hover focus-visible:outline-pen">
              HR sign in
            </a>
          </div>
        </nav>

        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-5 pt-10 pb-20 sm:px-8 lg:grid-cols-[minmax(0,11fr)_minmax(0,10fr)] lg:pt-16 lg:pb-28">
          <div className="animate-rise">
            <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-nav-hover px-3 py-1 text-sm text-nav-muted">
              <span aria-hidden className="size-2 rounded-full bg-pen" />
              HR policy assistant
            </p>
            <h1 className="font-serif text-5xl leading-[1.05] font-medium text-balance sm:text-6xl">
              Answers your people can <mark className="bg-pen box-decoration-clone px-1.5 text-nav">check</mark>.
            </h1>
            <p className="mt-6 max-w-xl text-lg text-nav-muted">
              <strong className="font-semibold text-nav-ink">Policy Pulse answers an HR policy question in plain words and quotes the exact lines from your own policies.</strong>{" "}
              When nothing supports an answer, it says so and offers to send the question to HR. It is a self-hostable
              full-stack app: PDFs, Word files or text in, cited answers out, no AI key needed to run.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-3">
              {primary}
              <a
                href="#how"
                className="inline-flex min-h-12 items-center rounded-md px-5 text-base font-medium text-nav-ink transition hover:bg-nav-hover focus-visible:outline-pen"
              >
                See how it works
              </a>
            </div>
            {ready ? (
              <p className="mt-4 text-sm text-nav-muted">
                No sign-up needed: you try it as a guest employee of {company}. Or{" "}
                <a href="/signup" className="font-medium text-nav-ink underline underline-offset-4">
                  create an account
                </a>{" "}
                to keep your questions.
              </p>
            ) : (
              <p className="mt-4 text-sm text-nav-muted">HR adds the policies first. Then anyone can try it here, without signing up.</p>
            )}
            {/* No client error state: the page is server-rendered and the CTA
                navigates to the interactive app, where connection errors are handled. */}
          </div>

          <ExampleAnswer />
        </div>
      </header>

      <main>
        {/* --------------------------------------------------------- how it works */}
        <section id="how" aria-labelledby="how-title" className="mx-auto max-w-6xl scroll-mt-6 px-5 py-20 sm:px-8">
          <SectionTitle id="how-title" kicker="How it works" title="From a folder of PDFs to answers in minutes" />
          <ol className="mt-12 grid gap-5 md:grid-cols-3">
            <Step n={1} icon="upload" title="HR hands over the policies">
              Upload PDFs, Word files or text. A setup assistant reads them, finds the company name and HR contact, and tests itself on
              common questions.
            </Step>
            <Step n={2} icon="ask" title="Employees ask in plain words">
              “Can I take time off when my child is born?” finds the parental leave policy, even though the words differ.
            </Step>
            <Step n={3} icon="check" title="Every answer shows its source">
              The answer quotes the policy and links to the page it came from. If the policies don’t cover it, it says so and offers to
              ask HR.
            </Step>
          </ol>
        </section>

        {/* ------------------------------------------------------------- features */}
        <section aria-labelledby="features-title" className="border-y border-line bg-surface">
          <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
            <SectionTitle id="features-title" kicker="Built for trust" title="An assistant that would rather say “I don’t know”" />
            <ul className="mt-12 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
              <Feature icon="documents" title="Cited, checked answers">
                Every sentence must point to a real passage. Answers whose citations don’t check out are thrown away, not shown.
              </Feature>
              <Feature icon="alert" title="No guessing">
                When the policies don’t answer a question, it says so plainly instead of inventing a rule.
              </Feature>
              <Feature icon="send" title="One click to HR">
                Unanswered questions go to HR’s inbox. The reply reaches the employee and can become an answer for everyone.
              </Feature>
              <Feature icon="evaluation" title="An overview for HR">
                What people ask, what went unanswered, poorly rated answers and policies due for review.
              </Feature>
              <Feature icon="lock" title="Private by default">
                Each person’s questions are theirs. Sign-in with Google or a password, roles for HR and employees.
              </Feature>
              <Feature icon="search" title="Search that understands">
                Keyword search and Gemini embeddings combined, so it finds the right policy for everyday wording.
              </Feature>
            </ul>
          </div>
        </section>

        {/* ---------------------------------------------------------- for HR */}
        <section aria-labelledby="hr-title" className="mx-auto max-w-6xl px-5 pt-20 sm:px-8">
          <div className="grid gap-10 overflow-hidden rounded-lg border border-line bg-surface p-6 sm:p-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-center">
            <div>
              <p className="text-sm font-semibold tracking-wide text-accent uppercase">For HR teams</p>
              <h2 id="hr-title" className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
                Set up in five minutes. No IT ticket.
              </h2>
              <p className="mt-4 text-ink-2">
                Sign in with your work Google account and drop in the policy PDFs you already have. An assistant reads them, fills in
                your company details, tests itself and shows you what it found. Then share one link with your people.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                {ready ? (
                  <a href="/admin" className="inline-flex min-h-12 items-center gap-2 rounded-md bg-nav px-6 text-base font-semibold text-nav-ink transition hover:bg-nav-hover focus-visible:outline-pen">
                    HR sign in
                    <Icon name="arrow" />
                  </a>
                ) : (
                  <a href="/admin/signup" className="inline-flex min-h-12 items-center gap-2 rounded-md bg-nav px-6 text-base font-semibold text-nav-ink transition hover:bg-nav-hover focus-visible:outline-pen">
                    Create your HR workspace
                    <Icon name="arrow" />
                  </a>
                )}
              </div>
            </div>
            <ol className="space-y-3">
              {[
                ["Sign in with Google", "Or with your work email and a password."],
                ["Drop in your policies", "PDF, Word or text. Leave, benefits, conduct, anything."],
                ["Check what it found", "Company name, HR contact and answers to common questions, each with its source."],
                ["Share the link", "Employees ask in their own words. You see what they need."],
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

        {/* ------------------------------------------------------- under the hood */}
        <section aria-labelledby="stack-title" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <SectionTitle id="stack-title" kicker="Under the hood" title="A full-stack AI product, end to end" />
          <dl className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stack term="Answers" detail="Groq · gpt-oss-120b, with a quoting fallback when the model is unavailable" />
            <Stack term="Search" detail="Hybrid BM25 + Gemini embeddings, fused and re-ranked; vectors stored in PostgreSQL" />
            <Stack term="Backend" detail="Python · FastAPI · SQLAlchemy · PostgreSQL on Neon" />
            <Stack term="Frontend" detail="Next.js · React · TypeScript · Tailwind CSS" />
            <Stack term="Sign-in" detail="Google OpenID Connect with PKCE, password sign-in, invitations" />
            <Stack term="Quality" detail="Python and browser test suites, an evaluation set, CI on every push" />
            <Stack term="Delivery" detail="Docker images, API on Render, web app on Vercel" />
            <Stack term="Safety" detail="Prompt-injection screening, rate limits, size limits, no secrets in the browser" />
          </dl>
        </section>

        {/* ------------------------------------------------------------- FAQ */}
        <section aria-labelledby="faq-title" className="border-y border-line bg-surface mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold tracking-wide text-accent uppercase">Questions</p>
            <h2 id="faq-title" className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
              Questions HR teams ask about Policy Pulse
            </h2>
          </div>
          <div className="mt-12 grid gap-x-12 gap-y-10 lg:grid-cols-2">
            <div>
              <h3 className="text-lg font-semibold">Does it make up answers?</h3>
              <p className="mt-2 text-ink-2">
                No. Every sentence must point to a real passage in your policies. If the citations don’t check out, the
                answer is discarded rather than shown. When nothing supports an answer, Policy Pulse says it doesn’t know
                and offers to send the question to HR instead of guessing.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold">What files can I upload?</h3>
              <p className="mt-2 text-ink-2">
                PDFs, Word documents and plain text. A setup assistant reads them, finds your company name and HR contact,
                and tests itself on common questions before anyone else sees the result.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold">How much does it cost to run?</h3>
              <p className="mt-2 text-ink-2">
                You host it yourself. It runs with Docker on your own machine, and the free tiers of Render for the API,
                Vercel for the web app and Neon for the database are enough for a demo. No AI key is required to use it.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold">Can employees use it without an account?</h3>
              <p className="mt-2 text-ink-2">
                On a public demo, yes: a visitor can ask a question as a guest employee without signing up. Their
                questions are theirs alone, and anything they ask that the policies don’t cover can be answered by HR and
                published for everyone.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold">What does it do with a question the policies don’t cover?</h3>
              <p className="mt-2 text-ink-2">
                It says so plainly and sends the question to HR’s inbox. HR’s reply reaches the employee, and when HR
                publishes it, the next person gets a real answer instead of starting over.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold">Where is the source of an answer?</h3>
              <p className="mt-2 text-ink-2">
                The answer links to the exact page and section it came from, with the quoted passage highlighted, so a
                person can check the claim in the original document rather than take the summary on trust.
              </p>
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------ last call */}
        <section className="px-5 pb-20 sm:px-8">
          <div className="relative mx-auto max-w-6xl overflow-hidden rounded-lg bg-nav px-6 py-14 text-center text-nav-ink sm:px-12">
            <div aria-hidden className="pointer-events-none absolute -top-24 left-1/2 size-80 -translate-x-1/2 rounded-full bg-pen/10 blur-3xl" />
            <h2 className="relative font-serif text-4xl font-medium text-balance">Ask it something your handbook should know.</h2>
            <p className="relative mx-auto mt-4 max-w-xl text-nav-muted">
              {ready ? "Try it as an employee. Nothing to install, no account." : "Set it up as HR, then share this page."}
            </p>
            <div className="relative mt-8 flex justify-center">{primary}</div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-muted sm:px-8">
          <p className="flex items-center gap-2">
            <BrandMark size={22} />
            Policy Pulse · a portfolio project. The demo uses public sample policies.
          </p>
          <p className="flex gap-4">
            <a href={REPO} className="hover:text-ink">
              Source on GitHub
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
      <div className="animate-rise rounded-lg border border-nav-hover bg-surface p-5 text-ink shadow-2xl shadow-black/30 sm:p-6" style={{ "--i": 2 } as React.CSSProperties}>
        <div className="flex justify-end">
          <p className="max-w-[85%] rounded-lg rounded-br-sm bg-accent px-4 py-2.5 text-on-accent">Can I take time off when my child is born?</p>
        </div>
        <div className="mt-5 flex gap-3">
          <span aria-hidden className="mt-0.5 shrink-0">
            <BrandMark size={26} />
          </span>
          <div className="min-w-0">
            <p className="font-serif text-lg leading-relaxed">
              Yes. Eligible employees receive{" "}
              <mark className="rounded-sm bg-mark box-decoration-clone px-1 text-ink">16 weeks of paid parental leave</mark> after the
              birth or adoption of a child.<sup className="ml-0.5 font-sans text-xs font-semibold text-accent">[1]</sup>
            </p>
            <div className="mt-4 animate-rise rounded-md border border-line bg-surface-2 p-3 text-sm" style={{ "--i": 6 } as React.CSSProperties}>
              <p className="flex items-center gap-2 font-medium text-ink-2">
                <Icon name="documents" />
                Leave Policy · page 3 · Parental leave
              </p>
              <p className="mt-1.5 line-clamp-2 text-muted">
                “Eligible employees receive 16 weeks of paid parental leave after the birth or adoption of a child…”
              </p>
            </div>
            <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
              <Icon name="check" />
              Quoted from 1 policy
            </p>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-sm text-nav-muted">An example answer, with a synthetic policy.</figcaption>
    </figure>
  );
}

function SectionTitle({ id, kicker, title }: { id: string; kicker: string; title: string }) {
  return (
    <div className="max-w-2xl">
      <p className="text-sm font-semibold tracking-wide text-accent uppercase">{kicker}</p>
      <h2 id={id} className="mt-3 font-serif text-4xl leading-tight font-medium text-balance">
        {title}
      </h2>
    </div>
  );
}

function Step({ n, icon, title, children }: { n: number; icon: IconName; title: string; children: ReactNode }) {
  return (
    <li className="relative rounded-lg border border-line bg-surface p-6">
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
    <li className="flex gap-4">
      <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-md bg-nav text-pen">
        <Icon name={icon} />
      </span>
      <div>
        <h3 className="font-semibold">{title}</h3>
        <p className="mt-1 text-ink-2">{children}</p>
      </div>
    </li>
  );
}

function Stack({ term, detail }: { term: string; detail: string }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-5">
      <dt className="text-sm font-semibold tracking-wide text-accent uppercase">{term}</dt>
      <dd className="mt-2 text-ink-2">{detail}</dd>
    </div>
  );
}
