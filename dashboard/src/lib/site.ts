// Outbound links and shared copy. Everything here is public and safe to ship to the browser.

/** GA4 measurement ID, shared with becloudready.com. Empty means no analytics tag is loaded. */
export const GA_MEASUREMENT_ID: string = "G-CGFHHWTEDD";

export const LINKS = {
  bcr: "https://becloudready.com",
  calendly: "https://calendly.com/kchandank/30-mins-meeting",
  linkedin: "https://www.linkedin.com/in/kchandank/",
};

/** becloudready.com link. No UTM tags: both sites share one GA4 property, and tagging internal links would
 *  overwrite where the visitor really came from. */
export const bcr = (path = "") => `${LINKS.bcr}${path}`;

export const DISCLAIMER =
  "Prices are list prices collected automatically from provider APIs and public pricing pages, normalized to USD per GPU-hour. " +
  "They can be out of date, incomplete or wrong, and exclude taxes, storage, egress, networking, support and discounts. " +
  "Availability is not guaranteed at the price shown. Spot and community prices change quickly. Interconnect (SXM or PCIe) is inferred when a provider does not state it. " +
  "This site is for general information only: it is not procurement, financial or investment advice, and you should confirm price and terms on the provider's own site before committing spend. " +
  "Provider names and logos belong to their owners, and this site is not affiliated with or endorsed by them.";

/** BeCloudReady's newsletter (Beehiiv). The key lives on becloudready.com, so this site forwards signups there. */
export const NEWSLETTER_API = "https://becloudready.com/api/newsletter";
