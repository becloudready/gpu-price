/** Daily unique visitor counting without cookies. Pure helpers; the route does the storage. */

const BOT = /bot|crawl|spider|slurp|preview|monitor|uptime|curl|wget|python|go-http|headless|lighthouse|facebookexternalhit|embedly|whatsapp|telegram|discord|slack/i;

export const isBot = (ua: string | null): boolean => !ua || BOT.test(ua);

/** The calendar day in Toronto, so the counter resets at local midnight. */
export function dayKey(now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Toronto", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

/**
 * One-way id for a visitor on a given day. The secret salt and the day are mixed in, so the
 * id cannot be reversed to an IP address and cannot be linked from one day to the next.
 */
export async function visitorId(salt: string, day: string, ip: string, ua: string): Promise<string> {
  const data = new TextEncoder().encode(`${salt}|${day}|${ip}|${ua}`);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest).slice(0, 16), (b) => b.toString(16).padStart(2, "0")).join("");
}
