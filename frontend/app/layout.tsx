import type { Metadata } from "next";
import Link from "next/link";
import { Activity, AudioWaveform, BookOpen, Network } from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./style.css";

export const metadata: Metadata = {
  title: "RateLimitLab · Traffic playground",
  description: "Experiment with real Redis-backed rate limiting.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header>
          <div className="bar">
            <Link className="brand" href="/">
              <span className="mark">
                <AudioWaveform size={22} />
              </span>
              RateLimit<span>Lab</span>
            </Link>
            <nav aria-label="Main navigation">
              <Link href="/">
                <Activity />
                Playground
              </Link>
              <Link href="/algorithms">
                <BookOpen />
                Algorithms
              </Link>
              <Link href="/engineering">
                <Network />
                Architecture
              </Link>
            </nav>
          </div>
        </header>
        <main id="main">{children}</main>
      </body>
    </html>
  );
}
