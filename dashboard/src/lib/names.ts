// Client-safe display helpers (pricing.ts imports server-only code).
const PROVIDER_NAMES: Record<string, string> = {
  aws: "AWS",
  azure: "Microsoft Azure",
  gcp: "Google Cloud",
  oracle: "Oracle Cloud",
  runpod: "RunPod",
  lambdalabs: "Lambda",
  nebius: "Nebius",
  verda: "Verda",
  cloudrift: "CloudRift",
  crusoe: "Crusoe",
  denvr: "Denvr Dataworks",
  massedcompute: "Massed Compute",
  paperspace: "Paperspace",
  hyperstack: "Hyperstack",
  scaleway: "Scaleway",
  linode: "Linode (Akamai)",
  vultr: "Vultr",
  boostrun: "BoostRun",
  excesssupply: "Excess Supply",
  coreweave: "CoreWeave",
  together: "Together AI",
  jarvislabs: "Jarvis Labs",
  thundercompute: "Thunder Compute",
  digitalocean: "DigitalOcean",
  voltagepark: "Voltage Park",
  koyeb: "Koyeb",
  civo: "Civo",
};

export function providerName(id: string): string {
  return PROVIDER_NAMES[id] ?? id.charAt(0).toUpperCase() + id.slice(1);
}


export const usd = (n: number) => `$${n.toFixed(2)}`;
