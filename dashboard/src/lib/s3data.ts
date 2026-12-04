import "server-only";
import { AwsClient } from "aws4fetch";
import { getCloudflareContext } from "@opennextjs/cloudflare";

// Read-only access to the private lake from a Cloudflare Worker (or `next dev`).
//
// Credentials: GPU_PRICE_AWS_ACCESS_KEY_ID / GPU_PRICE_AWS_SECRET_ACCESS_KEY (and optional
// GPU_PRICE_AWS_SESSION_TOKEN) are Worker secrets. They must belong to an IAM principal that can only GetObject on latest/* and published/*
// (see infra/iam-read-policy.json). Nothing here can write.

function env(name: string): string | undefined {
  try {
    const v = (getCloudflareContext().env as unknown as Record<string, unknown>)[name];
    if (typeof v === "string" && v.trim()) return v.trim();
  } catch {
    // not running inside the Workers runtime or its dev proxy
  }
  return process.env[name]?.trim() || undefined;
}

/** Map a public dashboard path to a lake key. Only whitelisted shapes are reachable. */
export function lakeKey(path: string): string | null {
  if (/^latest\/(all|alt_pricing|meta)\.json$/.test(path)) return path;
  if (path === "trends/daily.json") return "published/trends/daily.json";
  if (path === "hardware/listings.json") return "published/hardware/listings.json";
  const m = path.match(/^history\/(\d{4}-\d{2}-\d{2})\/all\.json$/);
  return m ? `published/history/${m[1]}/all.json` : null;
}

const FRESH_MS = 5 * 60_000; // serve from cache without asking S3
const MISSING_MS = 10 * 60_000; // remember "no such object" so a 60-day history probe is not 60 S3 calls per visitor
const STALE_MAX_MS = 24 * 3600_000; // if S3 is down, keep serving the last good copy this long

interface Entry { at: number; body: string | null }
const memory = new Map<string, Entry>();

const cacheReq = (key: string) => new Request(`https://lake.invalid/${key}`);
const edgeCache = (): Cache | null => {
  try {
    return typeof caches !== "undefined" ? ((caches as unknown as { default: Cache }).default ?? null) : null;
  } catch {
    return null;
  }
};

async function readEdge(key: string): Promise<Entry | null> {
  try {
    const r = await edgeCache()?.match(cacheReq(key));
    if (!r) return null;
    const at = Number(r.headers.get("x-fetched-at"));
    return { at, body: r.status === 404 ? null : await r.text() };
  } catch {
    return null;
  }
}

async function writeEdge(key: string, e: Entry) {
  try {
    await edgeCache()?.put(cacheReq(key), new Response(e.body ?? "", {
      status: e.body === null ? 404 : 200,
      headers: { "x-fetched-at": String(e.at), "cache-control": `max-age=${STALE_MAX_MS / 1000}` },
    }));
  } catch {
    // cache is best effort
  }
}

async function fetchS3(key: string): Promise<string | null> {
  const bucket = env("S3_BUCKET");
  const accessKeyId = env("GPU_PRICE_AWS_ACCESS_KEY_ID");
  const secretAccessKey = env("GPU_PRICE_AWS_SECRET_ACCESS_KEY");
  if (!bucket || !accessKeyId || !secretAccessKey) {
    throw new Error("S3_BUCKET, GPU_PRICE_AWS_ACCESS_KEY_ID and GPU_PRICE_AWS_SECRET_ACCESS_KEY must be configured");
  }
  const region = env("AWS_REGION") ?? "us-east-1";
  const aws = new AwsClient({ accessKeyId, secretAccessKey, sessionToken: env("GPU_PRICE_AWS_SESSION_TOKEN"), service: "s3", region });
  const url = `https://${bucket}.s3.${region}.amazonaws.com/${key.split("/").map(encodeURIComponent).join("/")}`;
  const res = await aws.fetch(url, { signal: AbortSignal.timeout(8000) });
  if (res.status === 404) return null;
  // Without s3:ListBucket S3 answers 403 for a missing key. Only history days (the chart probes 60) and hardware
  // listings (none published yet) can legitimately be missing; for everything else 403 is a real misconfiguration.
  if (res.status === 403 && (key.startsWith("published/history/") || key.startsWith("published/hardware/"))) return null;
  if (!res.ok) {
    // S3 error XML carries a code like AccessDenied, SignatureDoesNotMatch or InvalidAccessKeyId. It holds no secrets.
    const code = (await res.text().catch(() => "")).match(/<Code>([^<]+)<\/Code>/)?.[1] ?? "unknown";
    throw new Error(`S3 GET ${key} -> HTTP ${res.status} ${code}`);
  }
  return res.text();
}

async function load(key: string): Promise<string | null> {
  const now = Date.now();
  let cached = memory.get(key) ?? null;
  if (!cached) {
    cached = await readEdge(key);
    if (cached) memory.set(key, cached);
  }
  const ttl = cached?.body === null ? MISSING_MS : FRESH_MS;
  if (cached && now - cached.at < ttl) return cached.body;
  try {
    const body = await fetchS3(key);
    const e = { at: Date.now(), body };
    memory.set(key, e);
    await writeEdge(key, e);
    return body;
  } catch (err) {
    if (cached && now - cached.at < STALE_MAX_MS) {
      console.error(`lake read failed for ${key}, serving stale copy: ${(err as Error).message}`);
      return cached.body;
    }
    throw err;
  }
}

export async function readLake(path: string): Promise<string | null> {
  const key = lakeKey(path);
  if (!key) return null;
  // No cross-request promise sharing: Workers forbid awaiting I/O started by another request.
  return load(key);
}
