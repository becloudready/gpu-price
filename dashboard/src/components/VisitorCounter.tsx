"use client";

import { useEffect, useState } from "react";

/** "N visitors today". Records this visit once per page load, then shows the day's total. Hidden until known. */
export default function VisitorCounter() {
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    let live = true;
    fetch("/api/visit", { method: "POST" })
      .then((r) => (r.ok ? (r.json() as Promise<{ count: number | null }>) : null))
      .then((d) => { if (live && typeof d?.count === "number") setCount(d.count); })
      .catch(() => {});
    return () => { live = false; };
  }, []);
  if (count === null) return null;
  return (
    <p className="mt-1 text-xs text-slate-500">
      {count.toLocaleString("en-US")} {count === 1 ? "visitor" : "visitors"} today (resets at midnight Toronto time)
    </p>
  );
}
