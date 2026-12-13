"use client";

/**
 * ThoughtTimeline.tsx — Right pane of the dual-pane replay viewer.
 *
 * Shows a scrollable, clickable list of all agent steps.
 * Clicking any step calls onStepChange() to jump the left-pane player.
 * The active step is highlighted and auto-scrolled into view.
 */

import React, { useEffect, useRef } from "react";
import type { TraceRun, TraceStep } from "@/lib/types";
import {
  formatMs,
  iconForType,
  stepTypeColor,
} from "@/lib/utils";

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface ThoughtTimelineProps {
  trace: TraceRun;
  currentIndex: number;
  onStepChange: (index: number) => void;
}

// ---------------------------------------------------------------------------
// Step item
// ---------------------------------------------------------------------------

function StepItem({
  step,
  isActive,
  onClick,
}: {
  step: TraceStep;
  isActive: boolean;
  onClick: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);

  // Auto-scroll active item into view
  useEffect(() => {
    if (isActive && ref.current) {
      ref.current.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }, [isActive]);

  const badgeClass = stepTypeColor(step.type);

  // Derive the most useful single-line description for this step
  const actionSummary = (() => {
    const a = step.action;
    if (!a) return null;
    return a.url ?? a.selector ?? a.text ?? a.key ?? a.name;
  })();

  return (
    <div
      ref={ref}
      onClick={onClick}
      className={`step-item flex gap-3 px-4 py-3 cursor-pointer border-l-[3px] transition-all ${
        isActive
          ? "bg-al-accent/10 border-al-accent"
          : "border-transparent hover:bg-al-accent/5 hover:border-al-accent/30"
      }`}
    >
      {/* Icon bubble */}
      <div
        className={`flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-xs mt-0.5 ${badgeClass}`}
        title={step.type}
      >
        {iconForType(step.type)}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        {/* Header row: type badge + timestamp */}
        <div className="flex items-center gap-2 mb-1">
          <span
            className={`text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded ${badgeClass}`}
          >
            {step.type}
          </span>
          <span className="ml-auto text-[10px] text-al-muted tabular-nums flex-shrink-0">
            {formatMs(step.timestamp_ms)}
          </span>
        </div>

        {/* Thought text */}
        {step.thought && step.type !== "error" && (
          <p className="text-xs text-al-text leading-relaxed line-clamp-3 break-words">
            {step.thought}
          </p>
        )}

        {/* Action summary */}
        {actionSummary && (
          <p className="text-[11px] text-al-muted font-mono mt-1 truncate">
            {actionSummary}
          </p>
        )}

        {/* Tool call summary */}
        {step.tool_call && (
          <p
            className="text-[11px] text-al-muted font-mono mt-1 truncate"
            title={JSON.stringify(step.tool_call.error ?? step.tool_call.result, null, 2)}
          >
            🔧 {step.tool_call.tool_name}(
            {Object.keys(step.tool_call.arguments ?? {}).join(", ")})
          </p>
        )}

        {/* Error detail: a crash, or a single action that failed */}
        {(step.type === "error" || step.metadata?.error != null) && (
          <pre className="mt-1 text-[10px] text-al-error bg-red-900/20 rounded p-2 max-h-20 overflow-y-auto whitespace-pre-wrap break-all">
            {String(step.metadata?.error ?? step.thought)}
          </pre>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ThoughtTimeline({
  trace,
  currentIndex,
  onStepChange,
}: ThoughtTimelineProps) {
  const steps = trace.steps ?? [];

  return (
    <div className="flex flex-col h-full bg-al-bg">
      {/* Pane header */}
      <div className="flex-shrink-0 px-4 py-3 bg-al-surface border-b border-al-border">
        <span className="text-[11px] font-bold uppercase tracking-widest text-al-muted">
          Agent Thoughts &amp; Actions
        </span>
        <span className="ml-2 text-[10px] text-al-muted">
          ({steps.length} step{steps.length !== 1 ? "s" : ""})
        </span>
      </div>

      {/* Steps list */}
      {steps.length === 0 ? (
        <div className="flex-1 flex items-center justify-center text-al-muted text-sm">
          No steps recorded.
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto al-scroll divide-y divide-al-border/30">
          {steps.map((step, i) => (
            <StepItem
              key={step.step_index}
              step={step}
              isActive={i === currentIndex}
              onClick={() => onStepChange(i)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
