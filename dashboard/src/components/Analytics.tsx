import Script from "next/script";
import { GA_MEASUREMENT_ID } from "@/lib/site";

/** Google Analytics 4. Renders nothing in `next dev` or until a measurement ID is set. */
export default function Analytics() {
  if (!GA_MEASUREMENT_ID || process.env.NODE_ENV !== "production") return null;
  return (
    <>
      <Script src={`https://www.googletagmanager.com/gtag/js?id=${GA_MEASUREMENT_ID}`} strategy="afterInteractive" />
      <Script id="ga4" strategy="afterInteractive">
        {`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','${GA_MEASUREMENT_ID}');`}
      </Script>
    </>
  );
}
