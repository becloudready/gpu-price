// Lead forms shared by the browser and /api/leads. Rows go into the `leads` table that becloudready.com
// already writes to.

export const ANY_SYSTEM = "Not sure yet";
export const GPU_MODELS = ["H100", "H200", "B200", "B300", "GB200", "GB300", "A100", "RTX PRO 6000", "Other"];
export const OFFERING = ["For rent", "For sale", "Rent or sale"];
export const OWNERSHIP = ["We own the hardware", "We resell or broker it"];
export const PUBLISH = ["Ask me first", "Yes, with our name", "Yes, without our name", "No"];

export type LeadKind = "quote" | "cluster" | "supplier" | "supplier_details";

export type Field = {
  name: string; label: string; required?: boolean; type?: "email" | "number" | "date" | "textarea";
  options?: string[]; max?: number; wide?: boolean; autoComplete?: string;
};

const email: Field = { name: "email", label: "Work email", type: "email", required: true, max: 320, autoComplete: "email" };
const company: Field = { name: "company", label: "Company", max: 160, autoComplete: "organization" };
const model: Field = { name: "gpu_model", label: "GPU model", required: true, options: GPU_MODELS };
const gpus: Field = { name: "gpu_count", label: "Number of GPUs", type: "number", required: true, max: 6 };

/** Order here is the order on screen and in the stored message. */
export const FIELDS: Record<LeadKind, Field[]> = {
  // Buying a system listed on /gpu-servers. `product` options come from the published listing.
  quote: [
    { name: "name", label: "Name", required: true, max: 120, autoComplete: "name" },
    email,
    company,
    { name: "quantity", label: "Quantity", max: 40 },
    { name: "product", label: "System", required: true, max: 160, wide: true },
    { name: "notes", label: "Requirements (optional)", type: "textarea", max: 2000, wide: true },
  ],
  // Renting bare metal capacity.
  cluster: [
    email,
    company,
    model,
    gpus,
    { name: "start_date", label: "Start date", type: "date", required: true, max: 10 },
    { name: "term", label: "Term", required: true, options: ["Under 1 month", "1 to 6 months", "6 to 12 months", "Over 12 months"] },
    { name: "region", label: "Region (optional)", max: 80 },
    { name: "budget", label: "Budget per GPU-hour (optional)", max: 40 },
    { name: "notes", label: "Anything else (optional)", type: "textarea", max: 2000, wide: true },
  ],
  // Supplier, step 1: enough to follow up, saved on its own.
  supplier: [{ ...company, required: true }, email, model, gpus],
  // Supplier, step 2: all optional.
  supplier_details: [
    { name: "offering", label: "Offered", options: OFFERING },
    { name: "ownership", label: "Ownership", options: OWNERSHIP },
    { name: "location", label: "Data center location", max: 120 },
    { name: "tier", label: "Data center name and tier", max: 120 },
    { name: "interconnect", label: "Interconnect and speed", max: 120 },
    { name: "node", label: "Node CPU, RAM and storage", max: 200 },
    { name: "available", label: "Available from", type: "date", max: 10 },
    { name: "min_term", label: "Minimum term", max: 60 },
    { name: "price", label: "Price (per GPU-hour or per system), or on request", max: 80 },
    { name: "website", label: "Website", max: 200, autoComplete: "url" },
    { name: "publish", label: "May we publish this listing?", options: PUBLISH, wide: true },
  ],
};

export const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,255}\.[^\s@]{2,}$/;

/** Checks a submission against its field list. Returns clean values, or the first problem. */
export function validate(kind: LeadKind, body: Record<string, unknown>): { values: Record<string, string> } | { error: string } {
  const values: Record<string, string> = {};
  for (const f of FIELDS[kind]) {
    const raw = body[f.name];
    let v = typeof raw === "string" ? raw.trim().slice(0, f.max ?? 160) : "";
    if (f.type !== "textarea") v = v.replace(/[\r\n]+/g, " ");
    if (f.type === "email") v = v.toLowerCase();
    if (!v) {
      if (f.required) return { error: `Fill in: ${f.label}.` };
      continue;
    }
    if (f.type === "email" && !EMAIL.test(v)) return { error: "Enter a valid email address." };
    if (f.type === "number" && !/^[1-9]\d{0,5}$/.test(v)) return { error: `${f.label} must be a whole number.` };
    if (f.type === "date" && !/^\d{4}-\d{2}-\d{2}$/.test(v)) return { error: `Enter a date for: ${f.label}.` };
    if (f.options && !f.options.includes(v)) return { error: `Choose from the list: ${f.label}.` };
    values[f.name] = v;
  }
  return { values };
}

/** Stored and notified text: one "Label: value" line per field, except the ones with their own column. */
export function describe(kind: LeadKind, values: Record<string, string>) {
  return FIELDS[kind]
    .filter((f) => !["name", "email", "company"].includes(f.name) && values[f.name])
    .map((f) => `${f.label.replace(" (optional)", "")}: ${values[f.name]}`)
    .join("\n");
}
