import type { MetadataRoute } from "next";
import {
  comparePairs, indexableFamilies, indexableProviders, loadDataset, pairSlug, siteUrl, slugify,
} from "@/lib/pricing";
import { loadHardware } from "@/lib/hardware";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  let now = new Date();
  let data: Awaited<ReturnType<typeof loadDataset>> | null = null;
  try {
    data = await loadDataset();
    if (data.generatedAt) now = new Date(data.generatedAt);
  } catch {
    // fall back to build time
  }
  const entries: MetadataRoute.Sitemap = [
    { url: siteUrl, lastModified: now, changeFrequency: "daily", priority: 1 },
    { url: `${siteUrl}/gpu`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${siteUrl}/provider`, lastModified: now, changeFrequency: "daily", priority: 0.7 },
    { url: `${siteUrl}/compare`, lastModified: now, changeFrequency: "daily", priority: 0.7 },
    { url: `${siteUrl}/matrix`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${siteUrl}/calculator`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${siteUrl}/trends`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${siteUrl}/gpu-clusters`, lastModified: now, changeFrequency: "monthly", priority: 0.6 },
    { url: `${siteUrl}/list-your-gpus`, lastModified: now, changeFrequency: "monthly", priority: 0.5 },
  ];
  // Listed only when the page exists and may be indexed; otherwise it is a 404 or noindex.
  if ((await loadHardware().catch(() => null))?.publishable)
    entries.push({ url: `${siteUrl}/gpu-servers`, lastModified: now, changeFrequency: "weekly", priority: 0.7 });
  try {
    if (!data) throw new Error("no data");
    const { offers } = data;
    for (const f of indexableFamilies(offers))
      entries.push({ url: `${siteUrl}/gpu/${slugify(f)}`, lastModified: now, changeFrequency: "daily", priority: 0.8 });
    for (const p of indexableProviders(offers))
      entries.push({ url: `${siteUrl}/provider/${slugify(p)}`, lastModified: now, changeFrequency: "daily", priority: 0.6 });
    for (const p of comparePairs(offers))
      entries.push({ url: `${siteUrl}/compare/${pairSlug(p)}`, lastModified: now, changeFrequency: "daily", priority: 0.6 });
  } catch {
    // data host unreachable: still serve the static entries
  }
  return entries;
}
