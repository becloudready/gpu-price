import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";
import SiteFooter from "@/components/SiteFooter";
import SiteHeader from "@/components/SiteHeader";
import Analytics from "@/components/Analytics";
import { loadHardware } from "@/lib/hardware";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "https://gpuprice.becloudready.com";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),

  title: {
    default: "Cloud GPU Pricing Compared Daily: H100, H200, B200",
    template: "%s | GPU Cloud Pricing",
  },

  description:
    "Compare GPU rental prices in real-time across AWS, Azure, GCP, RunPod, Lambda Labs, Nebius, Crusoe and more. Find the cheapest H100, A100, and L40S instances for AI training, ML inference, and GPU-intensive workloads. Updated daily.",

  keywords: [
    // GPU models
    "H100 price per hour",
    "A100 rental cost",
    "L40S cloud pricing",
    "H200 GPU cloud",
    "B200 GPU price",
    "A10 GPU rental",
    "RTX 4090 cloud",
    // use-cases
    "GPU cloud pricing",
    "GPU rental comparison",
    "cheap GPU cloud",
    "GPU compute comparison",
    "GPU workload pricing",
    "cloud GPU per hour",
    "cheapest GPU rental",
    "AI training GPU cost",
    "ML inference pricing",
    "LLM training cost",
    "diffusion model GPU",
    "GPU for fine-tuning",
    // providers
    "AWS GPU pricing",
    "RunPod pricing",
    "Lambda Labs GPU",
    "Nebius cloud GPU",
    "Crusoe energy GPU",
    "Denvr cloud pricing",
    // broad
    "neo cloud providers",
    "NVIDIA GPU cloud",
    "developer GPU resources",
    "compare cloud GPU providers",
  ],

  authors: [{ name: "Chandan Kumar", url: "https://www.linkedin.com/in/kchandank/" }],
  creator: "BeCloudReady",
  publisher: "BeCloudReady",

  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-video-preview": -1,
      "max-image-preview": "large",
      "max-snippet": -1,
    },
  },

  openGraph: {
    type: "website",
    locale: "en_US",
    url: siteUrl,
    siteName: "GPU Cloud Pricing",
    images: [
      { url: "/og-image.png", width: 1200, height: 630, alt: "GPU Price: cloud GPU prices, compared daily" },
    ],
    title: "Cloud GPU Pricing Compared Daily: H100, H200, B200 & A100",
    description:
      "Real-time GPU rental pricing across AWS, Azure, GCP, RunPod, Lambda Labs, Nebius, Crusoe and more. Find the best GPU prices for AI training, ML inference, and GPU workloads. Updated daily.",
  },

  twitter: {
    card: "summary_large_image",
    site: "@kchandanAI",
    creator: "@kchandanAI",
    images: ["/og-image.png"],
    title: "Cloud GPU Pricing Compared Daily: H100, H200, B200",
    description:
      "Real-time GPU pricing across AWS, RunPod, Lambda Labs and more. Find the cheapest H100, A100 for your AI and ML workloads.",
  },

};

export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const showGpuServers = (await loadHardware()) !== null;
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
        {/* apply the saved theme before first paint so there is no light/dark flash */}
        <script dangerouslySetInnerHTML={{ __html: `try{if(localStorage.getItem("theme")==="dark")document.documentElement.classList.add("dark")}catch(e){}` }} />
        <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
      </head>
      <body className={`${geistSans.variable} ${geistMono.variable} font-sans antialiased`}>
        <ThemeProvider>
          <SiteHeader showGpuServers={showGpuServers} />
          <div className="lg:pl-44">
            <div className="pt-16">{children}</div>
            <SiteFooter />
          </div>
        </ThemeProvider>
        <Analytics />
      </body>
    </html>
  );
}
