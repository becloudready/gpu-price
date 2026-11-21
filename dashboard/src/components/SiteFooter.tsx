import Image from "next/image";
import NewsletterForm from "@/components/NewsletterForm";
import { DISCLAIMER, LINKS, bcr } from "@/lib/site";

function A({ href, children, rel }: { href: string; children: React.ReactNode; rel?: string }) {
  return (
    <a href={href} target="_blank" rel={rel ?? "noopener noreferrer"}
       className="text-zinc-600 transition-colors hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100">
      {children}
    </a>
  );
}

export default function SiteFooter() {
  return (
    <footer className="mt-10 border-t border-zinc-200 bg-zinc-50 text-sm dark:border-zinc-800 dark:bg-zinc-950">
      {/* Newsletter and call */}
      <div id="newsletter" className="mx-auto max-w-7xl scroll-mt-20 px-4 pt-10 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-6 rounded-xl border border-indigo-500/30 bg-indigo-500/5 p-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-xl">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">Get the weekly GPU price report</h2>
            <p className="mt-1 text-zinc-600 dark:text-zinc-400">
              Which clouds raised or cut H100, H200 and B200 prices, and what it means for your AI infrastructure budget.
              From the BeCloudReady newsletter.
            </p>
            <a href={LINKS.calendly} target="_blank" rel="noopener noreferrer"
               className="mt-3 inline-block text-sm font-medium text-indigo-600 underline-offset-2 hover:underline dark:text-indigo-400">
              Or book a 30-minute call about your GPU spend
            </a>
          </div>
          <NewsletterForm />
        </div>
      </div>

      {/* About and links */}
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-3 lg:px-8">
        <div>
          <a href={bcr("", "footer_brand")} target="_blank" rel="noopener" className="inline-flex items-center gap-2 font-semibold text-zinc-900 dark:text-zinc-100">
            <Image src="/logo.svg" alt="" width={24} height={24} /> BeCloudReady
          </a>
          <p className="mt-3 text-zinc-600 dark:text-zinc-400">
            GPU Price is built by{" "}
            <a href={bcr("", "footer_about")} target="_blank" rel="noopener" className="underline underline-offset-2 hover:text-zinc-900 dark:hover:text-zinc-100">BeCloudReady</a>,
            a Toronto consultancy that helps teams plan, build and cost AI and cloud infrastructure.
          </p>
        </div>
        <nav aria-label="Explore" className="grid grid-cols-2 gap-x-6 gap-y-2">
          <a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="/gpu">All GPUs</a>
          <a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="/provider">Providers</a>
          <a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="/compare">Compare GPUs</a>
          <a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="/matrix">Comparison matrix</a>
          <a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="/trends">Price trends</a>
          <A href={bcr("/blog", "footer_blog")} rel="noopener">BeCloudReady blog</A>
          <A href={bcr("/labs", "footer_labs")} rel="noopener">Labs</A>
          <A href={bcr("/contact", "footer_contact")} rel="noopener">Contact</A>
        </nav>
        <div className="space-y-2">
          <div><a className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100" href="#newsletter">Subscribe to the newsletter</a></div>
          <div><A href={LINKS.linkedin} rel="noopener noreferrer me">Chandan Kumar on LinkedIn</A></div>
          <div><A href={LINKS.calendly}>Book a call</A></div>
          <div><A href={bcr("/privacy", "footer_legal")} rel="noopener">Privacy</A> <span className="text-zinc-400">·</span> <A href={bcr("/terms", "footer_legal")} rel="noopener">Terms</A></div>
        </div>
      </div>

      {/* Disclaimer */}
      <div className="border-t border-zinc-200 dark:border-zinc-800">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">Data disclaimer</p>
          <p className="mt-2 text-xs leading-relaxed text-zinc-500">{DISCLAIMER}</p>
          <p className="mt-3 text-xs text-zinc-500">© {new Date().getFullYear()} BeCloudReady</p>
        </div>
      </div>
    </footer>
  );
}
