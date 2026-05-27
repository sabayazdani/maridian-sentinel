import type {
  DefectClass,
  DefectEvent,
  DefectSeverity,
} from "@shared/contracts";

/**
 * E5-T2 — Defect simulator client.
 *
 * Tries the live `/sim/next-defect` endpoint first. If it fails (404 while
 * Bahar's E2-T3 is in flight, network error, etc.), falls back to a local
 * mock generator that rotates through all 5 defect classes.
 *
 * When E2-T3 lands and the endpoint returns 200, this transparently switches
 * to live data — no UI change needed. The mock generator can be deleted
 * once we're confident the live endpoint is stable.
 */

interface DefectTemplate {
  defect_class: DefectClass;
  severity_hint: DefectSeverity;
  line: string;
  image_url: string;
}

const DEFECT_ROTATION: DefectTemplate[] = [
  {
    defect_class: "crack",
    severity_hint: "functional",
    line: "LINE-1",
    image_url: "https://placehold.co/640x400/8b3a1a/ffffff?text=crack",
  },
  {
    defect_class: "burn_mark",
    severity_hint: "functional",
    line: "LINE-3",
    image_url: "https://placehold.co/640x400/633806/ffffff?text=burn+mark",
  },
  {
    defect_class: "shape_variance",
    severity_hint: "cosmetic",
    line: "LINE-2",
    image_url: "https://placehold.co/640x400/27500a/ffffff?text=shape+variance",
  },
  {
    defect_class: "size_out_of_spec",
    severity_hint: "cosmetic",
    line: "LINE-1",
    image_url: "https://placehold.co/640x400/0c447c/ffffff?text=size+out+of+spec",
  },
  {
    defect_class: "contamination",
    severity_hint: "food_safety",
    line: "LINE-2",
    image_url: "https://placehold.co/640x400/a32d2d/ffffff?text=contamination",
  },
  {
    defect_class: "missing_topping",
    severity_hint: "cosmetic",
    line: "LINE-3",
    image_url: "https://placehold.co/640x400/5f5e5a/ffffff?text=missing+topping",
  },
  {
    defect_class: "underbaked",
    severity_hint: "functional",
    line: "LINE-1",
    image_url: "https://placehold.co/640x400/633806/ffffff?text=underbaked",
  },
];

let mockCounter = 0;
const SIM_RUN_ID = `mock-run-${Date.now().toString(36)}`;

function generateMockDefect(): DefectEvent {
  const template = DEFECT_ROTATION[mockCounter % DEFECT_ROTATION.length];
  mockCounter += 1;
  return {
    event_id: `evt_mock_${mockCounter.toString().padStart(4, "0")}`,
    image_url: template.image_url,
    defect_class: template.defect_class,
    severity_hint: template.severity_hint,
    line: template.line,
    run_id: SIM_RUN_ID,
    timestamp: new Date().toISOString(),
  };
}

function apiUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
}

export type DefectSource = "live" | "mock";

export interface NextDefectResult {
  defect: DefectEvent;
  source: DefectSource;
}

export async function getNextDefect(
  signal?: AbortSignal,
): Promise<NextDefectResult> {
  try {
    const res = await fetch(`${apiUrl()}/sim/next-defect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as DefectEvent;
    return { defect: data, source: "live" };
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    return { defect: generateMockDefect(), source: "mock" };
  }
}
