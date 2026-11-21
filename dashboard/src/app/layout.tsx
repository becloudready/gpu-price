import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";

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
    default: "GPU Cloud Pricing — Compare H100, A100 & L40S Across Neo Cloud Providers",
    template: "%s | GPU Cloud Pricing",
  },

  description:
    "Compare GPU rental prices in real-time across AWS, Azure, GCP, RunPod, Lambda Labs, Nebius, Crusoe and more. Find the cheapest H100, A100, and L40S instances for AI training, ML inference, and GPU-intensive workloads. Updated nightly.",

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

  authors: [{ name: "GPU Cloud Pricing", url: siteUrl }],
  creator: "GPU Cloud Pricing",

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
      { url: "/og-image.png", width: 1200, height: 630, alt: "GPU Price: cloud GPU prices, compared nightly" },
    ],
    title: "GPU Cloud Pricing — Compare H100, A100 & L40S Across Neo Clouds",
    description:
      "Real-time GPU rental pricing across AWS, Azure, GCP, RunPod, Lambda Labs, Nebius, Crusoe and more. Find the best GPU prices for AI training, ML inference, and GPU workloads. Updated nightly.",
  },

  twitter: {
    card: "summary_large_image",
    images: ["/og-image.png"],
    title: "GPU Cloud Pricing — Compare GPU Rentals Across Neo Clouds",
    description:
      "Real-time GPU pricing across AWS, RunPod, Lambda Labs and more. Find the cheapest H100, A100 for your AI and ML workloads.",
  },

  alternates: {
    canonical: siteUrl,
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <head>
        <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
        <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
      </head>
      <body className={`${geistSans.variable} ${geistMono.variable} font-sans antialiased`}>
        <ThemeProvider>
          {children}
          <footer className="border-t border-white/10 mt-8">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-col sm:flex-row items-center justify-between gap-3">
              <div className="flex items-center gap-4 text-xs text-white/30">
                <a href="/privacy" className="hover:text-white/60 transition-colors">Privacy Policy</a>
                <span>·</span>
                <a href="/terms" className="hover:text-white/60 transition-colors">Terms of Service</a>
              </div>
              <a
                href="https://becloudready.com"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white/25 hover:text-white/60 text-xs transition-colors whitespace-nowrap"
              >
                Built with ❤️ by beCloudReady · Toronto
              </a>
            </div>
          </footer>
        </ThemeProvider>
      </body>
    </html>
  );
}
