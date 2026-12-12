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
  title: "Policy Pulse",
  description: "Answers to HR policy questions, quoted from your company’s own documents.",
  robots: { index: false, follow: false }, // an internal tool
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
