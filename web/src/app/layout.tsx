import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

// Served from this app: no request to a font service.
const sans = localFont({
  src: "../../node_modules/@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2",
  variable: "--font-instrument",
  weight: "400 700",
  display: "swap",
});
const serif = localFont({
  src: "../../node_modules/@fontsource-variable/newsreader/files/newsreader-latin-opsz-normal.woff2",
  variable: "--font-newsreader",
  weight: "200 800",
  display: "swap",
  adjustFontFallback: "Times New Roman",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://policy-pulse-ai-theta.vercel.app"),
  title: {
    default: "Policy Pulse — Cited HR policy answers, free to self-host",
    template: "%s · Policy Pulse",
  },
  description:
    "Policy Pulse answers HR policy questions in plain words and quotes the exact lines from your own policies — or says it doesn’t know. Free to self-host.",
  applicationName: "Policy Pulse",
  keywords: [
    "HR policy questions",
    "HR policy chatbot",
    "employee handbook search",
    "policy QA with citations",
    "RAG for HR",
    "HR document search",
    "AI assistant that abstains",
  ],
  authors: [{ name: "Policy Pulse" }],
  openGraph: {
    type: "website",
    siteName: "Policy Pulse",
    title: "Policy Pulse — Cited HR policy answers, free to self-host",
    description:
      "Employees ask in plain words. Policy Pulse answers only from your company’s own policies, quotes the exact lines, and says so when the answer isn’t there.",
    url: "https://policy-pulse-ai-theta.vercel.app/",
    images: [
      {
        url: "/og.png",
        width: 1200,
        height: 630,
        alt: "Policy Pulse: an HR policy question answered with a quoted citation from the Leave Policy",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Policy Pulse — Cited HR policy answers, free to self-host",
    description:
      "HR policy answers with exact quotes from your own policies — and a clear “we don’t know” when there isn’t one.",
    images: ["/og.png"],
  },
  alternates: { canonical: "/" },
  robots: {
    index: true,
    follow: true,
    nocache: false,
  },
  icons: {
    icon: "/icon.svg",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

// Runs while the HTML is parsed, so a saved or system dark theme never flashes light.
const THEME_SCRIPT = `try{var t=localStorage.getItem("theme")}catch(e){}
document.documentElement.dataset.theme=t==="dark"||t==="light"?t:matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${sans.variable} ${serif.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-dvh">{children}</body>
    </html>
  );
}
