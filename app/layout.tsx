import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import SearchDialog from "@/components/SearchDialog";
import ThemeToggle from "@/components/ThemeToggle";
import { buildSearchIndex } from "@/lib/manuals";

export const metadata: Metadata = {
  title: { default: "Cloud Requisition Management Docs", template: "%s – Cloud Requisition Management Docs" },
  description: "User manuals for every role in Cloud Requisition Management.",
};

const themeInit = `try{var t=localStorage.getItem('theme')||(matchMedia('(prefers-color-scheme: light)').matches?'light':'dark');document.documentElement.dataset.theme=t}catch(e){document.documentElement.dataset.theme='dark'}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const index = buildSearchIndex();
  return (
    <html lang="en" data-theme="dark" data-scroll-behavior="smooth" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInit }} />
      </head>
      <body>
        <header className="topbar">
          <div className="topbar-inner">
            <Link href="/" className="brand">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/logo.png" alt="Cloudsteps" className="brand-logo" />
              <span className="sep">/</span>
              <span className="brand-name">Cloud Requisition Management</span>
            </Link>
            <nav className="topnav">
              <Link href="/docs/requestor-user-manual">Docs</Link>
              <Link href="/#roles">Roles</Link>
            </nav>
            <div className="topbar-right">
              <SearchDialog index={index} />
              <ThemeToggle />
            </div>
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
