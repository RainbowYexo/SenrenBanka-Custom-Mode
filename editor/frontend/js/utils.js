// Shared zero-DOM utility helpers for SenrenBanka Studio frontend & unit tests.

export function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const CHAR_COLORS = ["#e8799a", "#38bdf8", "#a78bfa", "#10b981", "#f59e0b", "#fb7185", "#2dd4bf"];

export function charColor(charId) {
  if (!charId) return "#64748b";
  const str = String(charId);
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
  return CHAR_COLORS[h % CHAR_COLORS.length];
}

export const MIN_CHAR_SCALE = 0.1;
export const MAX_CHAR_SCALE = 3.0;

export function clampScale(val, fallback = 1) {
  const n = Number(val);
  if (!Number.isFinite(n) || n <= 0) return fallback;
  const clamped = Math.max(MIN_CHAR_SCALE, Math.min(MAX_CHAR_SCALE, n));
  return Math.round(clamped * 1000) / 1000;
}

/**
 * Parse a user-typed optional scale string.
 * - Empty / whitespace -> `undefined` (inherit character default)
 * - Valid positive finite number -> clamped number
 * - Intermediate / invalid text (e.g. "0", "0.", "-") -> `null` (ignore until valid)
 */
export function parseOptionalScale(raw) {
  const s = String(raw ?? "").trim();
  if (s === "") return undefined;
  const n = Number(s);
  if (!Number.isFinite(n) || n <= 0) return null;
  return clampScale(n, 1);
}

export function sanitizeCharId(raw) {
  return String(raw || "").trim().replace(/[^a-zA-Z0-9_-]/g, "_").replace(/^[_-]+|[_-]+$/g, "");
}

export function parseSmartValue(raw) {
  const trimmed = String(raw ?? "").trim();
  if (trimmed === "") return "";
  try {
    return JSON.parse(trimmed);
  } catch {
    return raw;
  }
}

export function formatSmartValue(val) {
  if (typeof val === "string") return val;
  if (val === undefined || val === null) return "";
  return JSON.stringify(val);
}

export function formatScalePercent(scale) {
  return `${Math.round(clampScale(scale, 1) * 100)}%`;
}
