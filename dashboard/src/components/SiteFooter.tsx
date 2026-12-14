import Image from "next/image";
import Link from "next/link";
import NewsletterForm from "@/components/NewsletterForm";
import VisitorCounter from "@/components/VisitorCounter";
import { DISCLAIMER, LINKS, bcr } from "@/lib/site";

const col = "mb-4 text-sm font-semibold uppercase tracking-wider text-white";
const link = "text-slate-400 transition-colors hover:text-white";

export default function SiteFooter() {
  return (
    <footer className="bg-brand-dark text-sm text-slate-400">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Newsletter */}
        <div id="newsletter" className="scroll-mt-20 pt-14">
          <div className="flex flex-col gap-6 rounded-2xl border border-white/10 bg-white/5 p-6 lg:flex-row lg:items-center lg:justify-between lg:p-8">
            <div className="max-w-xl">
              <h2 className="text-lg font-semibold text-white">Get the weekly GPU price report</h2>
              <p className="mt-1.5 leading-relaxed text-slate-300">
                Which clouds raised or cut H100, H200 and B200 prices, and what it means for your AI infrastructure budget. From the BeCloudReady newsletter.
              </p>
              <a href={LINKS.calendly} target="_blank" rel="noopener noreferrer"
                 className="mt-3 inline-block text-sm font-medium text-azure underline-offset-2 hover:underline">
                Or book a 30-minute call about your GPU spend
              </a>
            </div>
            <NewsletterForm />
          </div>
        </div>

        {/* Main footer */}
        <div className="grid grid-cols-1 gap-10 py-14 md:grid-cols-2 lg:grid-cols-4">
          <div>
            <a href={bcr()} target="_blank" rel="noopener" className="mb-4 inline-flex items-center gap-2.5">
              <Image src="/bcr-logo.svg" alt="beCloudReady" width={140} height={40} className="h-9 w-auto" />
              <span className="text-lg font-semibold text-white">beCloudReady</span>
            </a>
            <p className="max-w-xs leading-relaxed">
              GPU Price is built by beCloudReady, a Toronto consultancy that helps teams plan, build and cost AI and cloud infrastructure.
            </p>
          </div>
          <nav aria-label="Explore">
            <h3 className={col}>Explore</h3>
            <ul className="space-y-2.5">
              <li><Link className={link} href="/gpu">All GPUs</Link></li>
              <li><Link className={link} href="/provider">Providers</Link></li>
              <li><Link className={link} href="/compare">Compare GPUs</Link></li>
              <li><Link className={link} href="/matrix">Comparison matrix</Link></li>
              <li><Link className={link} href="/trends">Price trends</Link></li>
              <li><Link className={link} href="/calculator">TCO calculator</Link></li>
              <li><Link className={link} href="/gpu-clusters">Request a GPU cluster</Link></li>
              <li><Link className={link} href="/list-your-gpus">List your GPUs</Link></li>
            </ul>
          </nav>
          <nav aria-label="beCloudReady">
            <h3 className={col}>beCloudReady</h3>
            <ul className="space-y-2.5">
              <li><a className={link} href={bcr()} target="_blank" rel="noopener">becloudready.com</a></li>
              <li><a className={link} href={bcr("/blog")} target="_blank" rel="noopener">Blog</a></li>
              <li><a className={link} href={bcr("/labs")} target="_blank" rel="noopener">DevRel Labs</a></li>
              <li><a className={link} href={bcr("/contact")} target="_blank" rel="noopener">Contact</a></li>
            </ul>
          </nav>
          <div>
            <h3 className={col}>Connect</h3>
            <ul className="space-y-2.5">
              <li><a className={link} href="#newsletter">Subscribe to the newsletter</a></li>
              <li><a className={link} href={LINKS.calendly} target="_blank" rel="noopener noreferrer">Book a strategy call</a></li>
              <li><a className={link} href={LINKS.linkedin} target="_blank" rel="noopener noreferrer me">Chandan Kumar on LinkedIn</a></li>
              <li>
                <a className={link} href={bcr("/privacy")} target="_blank" rel="noopener">Privacy</a>
                <span className="mx-2 text-slate-600">·</span>
                <a className={link} href={bcr("/terms")} target="_blank" rel="noopener">Terms</a>
              </li>
            </ul>
          </div>
        </div>

        {/* Disclaimer */}
        <div className="border-t border-white/10 py-6">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-300">Data disclaimer</p>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">{DISCLAIMER}</p>
          <p className="mt-4 text-xs text-slate-500">© {new Date().getFullYear()} beCloudReady. All rights reserved.</p>
          <VisitorCounter />
        </div>
      </div>
    </footer>
  );
}
