/**
 * utils.ts — Shared helper utilities for the web player.
 */

import type { StepType } from "./types";

/** Format a millisecond timestamp as "0.0s" */
export function formatMs(ms: number | null | undefined): string {
  if (ms == null) return "—";
  return (ms / 1000).toFixed(1) + "s";
}

/** Format a duration in milliseconds as "1m 23s" or "4.8s" */
export function formatDuration(ms: number | null | undefined): string {
  if (ms == null) return "—";
  if (ms < 60_000) return (ms / 1000).toFixed(1) + "s";
  const m = Math.floor(ms / 60_000);
  const s = Math.floor((ms % 60_000) / 1000);
  return `${m}m ${s}s`;
}

/** Map a step type to its display emoji */
export function iconForType(type: StepType): string {
  const icons: Record<StepType, string> = {
    navigation: "🌐",
    click:      "🖱",
    fill:       "⌨",
    press:      "⌨",
    scroll:     "↕",
    select:     "📋",
    hover:      "🔍",
    thought:    "💭",
    tool_call:  "🔧",
    error:      "❌",
    custom:     "◉",
  };
  return icons[type] ?? "◉";
}

/** Clamp a value between min and max (inclusive). */
export function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

/** Tailwind class string for a step type badge */
export function stepTypeColor(type: StepType): string {
  const colors: Record<StepType, string> = {
    navigation: "bg-blue-500/20 text-blue-300",
    click:      "bg-violet-500/20 text-violet-300",
    fill:       "bg-emerald-500/20 text-emerald-300",
    press:      "bg-gray-500/20 text-gray-300",
    scroll:     "bg-sky-500/20 text-sky-300",
    select:     "bg-purple-500/20 text-purple-300",
    hover:      "bg-indigo-500/20 text-indigo-300",
    thought:    "bg-amber-500/20 text-amber-300",
    tool_call:  "bg-teal-500/20 text-teal-300",
    error:      "bg-red-500/20 text-red-300",
    custom:     "bg-gray-700/30 text-gray-400",
  };
  return colors[type] ?? "bg-gray-700/30 text-gray-400";
}

/** Status badge color */
export function statusColor(status: string): string {
  if (status === "success")   return "text-al-success";
  if (status === "error")     return "text-al-error";
  if (status === "running")   return "text-al-warning";
  if (status === "cancelled") return "text-al-muted";
  return "text-al-muted";
}
