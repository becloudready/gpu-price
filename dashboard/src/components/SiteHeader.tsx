"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useTheme } from "./ThemeProvider";
import { LINKS, bcr } from "@/lib/site";

// Top bar: what we sell. Left sidebar: the free research tools.
const SELL = [
  { label: "Providers", href: "/provider" },
  { label: "GPU Clusters", href: "/gpu-clusters" },
];
const TOOLS = [
  { label: "Prices", href: "/" },
  { label: "Compare", href: "/compare" },
  { label: "Trends", href: "/trends" },
  { label: "TCO calculator", href: "/calculator" },
  { label: "GPUs", href: "/gpu" },
];

const DEVREL = "external:devrel"; // never matches a path, so the link is never shown as current

const isActive = (path: string, href: string) => (href === "/" ? path === "/" : path === href || path.startsWith(href + "/"));

export default function SiteHeader({ showGpuServers = false }: { showGpuServers?: boolean }) {
  const sell = showGpuServers ? [{ label: "GPU Servers", href: "/gpu-servers" }, ...SELL] : SELL;
  const path = usePathname() ?? "/";
  const [open, setOpen] = useState(false);
  const { dark, toggle } = useTheme();

  const linkClass = (href: string) =>
    `rounded-lg text-sm font-medium transition-colors ${
      isActive(path, href) ? "bg-brand/10 text-brand-600 dark:text-brand-300" : "text-slate-600 hover:bg-azure/5 hover:text-azure-600 dark:text-zinc-400 dark:hover:text-azure"}`;
  const current = (href: string) => (isActive(path, href) ? "page" : undefined);

  return (
    <>
    <header className="fixed inset-x-0 top-0 z-50 border-b border-slate-100 bg-white shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
      <nav className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8" aria-label="Primary">
        <div className="flex h-16 items-center justify-between">
          {/* GPU Price, with "by beCloudReady" stacked underneath */}
          <div className="flex items-center gap-2.5">
            <Link href="/" className="shrink-0" aria-label="GPU Price home">
              <Image src="/logo.svg" alt="" width={32} height={32} className="h-8 w-8" priority />
            </Link>
            <div className="flex flex-col justify-center leading-none">
              <Link href="/" className="text-[17px] font-semibold tracking-tight text-slate-900 dark:text-white">
                GPU <span className="text-brand">Price</span>
              </Link>
              <a href={bcr()} target="_blank" rel="noopener"
                 className="mt-1 flex items-center gap-1 text-[10px] text-slate-500 transition-colors hover:text-azure-600 dark:text-zinc-400 dark:hover:text-azure">
                by
                <Image src="/bcr-logo.svg" alt="" width={14} height={14} className="h-3 w-auto" />
                <span className="font-semibold text-slate-700 dark:text-zinc-300">beCloudReady</span>
              </a>
            </div>
          </div>

          <div className="hidden items-center gap-1 lg:flex">
            {sell.map((n) => (
              <Link key={n.href} href={n.href} aria-current={current(n.href)} className={`px-3 py-2 ${linkClass(n.href)}`}>
                {n.label}
              </Link>
            ))}
            <a href={bcr("/labs")} target="_blank" rel="noopener" className={`whitespace-nowrap px-3 py-2 ${linkClass(DEVREL)}`}>
              DevRel &amp; Workshops ↗
            </a>
          </div>

          <div className="flex items-center gap-3">
            <a href={LINKS.calendly} target="_blank" rel="noopener noreferrer"
               className="hidden rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white shadow-sm transition-all hover:bg-brand-600 hover:shadow-md hover:shadow-brand/30 md:inline-block">
              Book a Strategy Call
            </a>
            <button type="button" onClick={toggle} aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100">
              {dark ? (
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364-6.364l-.707.707M6.343 17.657l-.707.707M17.657 17.657l-.707-.707M6.343 6.343l-.707-.707M12 8a4 4 0 100 8 4 4 0 000-8z" /></svg>
              ) : (
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" /></svg>
              )}
            </button>
            <button type="button" className="rounded-lg p-2 text-slate-600 transition-colors hover:bg-slate-100 lg:hidden dark:text-zinc-300 dark:hover:bg-zinc-800"
              onClick={() => setOpen((v) => !v)} aria-label="Toggle menu" aria-expanded={open}>
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                {open ? <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" /> : <path strokeLinecap="round" d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
        </div>
      </nav>

      {open && (
        <div className="border-t border-slate-100 bg-white shadow-lg lg:hidden dark:border-zinc-800 dark:bg-zinc-950">
          <div className="space-y-1 px-4 py-4">
            {[...sell, ...TOOLS].map((n, i) => (
              <Link key={n.href} href={n.href} onClick={() => setOpen(false)} aria-current={current(n.href)}
                className={`block px-3 py-2.5 ${linkClass(n.href)} ${i === sell.length ? "border-t border-slate-100 dark:border-zinc-800" : ""}`}>
                {n.label}
              </Link>
            ))}
            <a href={bcr("/labs")} target="_blank" rel="noopener" className={`block px-3 py-2.5 ${linkClass(DEVREL)}`}>
              DevRel &amp; Workshops ↗
            </a>
            <a href={LINKS.calendly} target="_blank" rel="noopener noreferrer"
               className="mt-2 block rounded-xl bg-brand px-3 py-2.5 text-center font-medium text-white">Book a Strategy Call</a>
          </div>
        </div>
      )}
    </header>

    {/* Desktop sidebar; below lg these links are in the menu above. layout.tsx leaves room with lg:pl-44. */}
    <nav aria-label="Tools" className="fixed bottom-0 left-0 top-16 z-40 hidden w-44 flex-col gap-1 overflow-y-auto border-r border-slate-100 bg-white p-3 lg:flex dark:border-zinc-800 dark:bg-zinc-950">
      {TOOLS.map((n) => (
        <Link key={n.href} href={n.href} aria-current={current(n.href)} className={`px-3 py-2 ${linkClass(n.href)}`}>
          {n.label}
        </Link>
      ))}
      <a href="#newsletter" className="mt-auto px-3 py-2 text-xs font-medium text-slate-500 hover:text-azure-600 dark:text-zinc-400 dark:hover:text-azure">
        Weekly report
      </a>
    </nav>
    </>
  );
}
