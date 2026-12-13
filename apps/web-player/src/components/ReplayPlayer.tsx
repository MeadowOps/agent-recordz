"use client";

/**
 * ReplayPlayer.tsx — Left pane of the dual-pane replay viewer.
 *
 * Features:
 *  - Screenshot display with letterboxing to preserve aspect ratio
 *  - Animated cursor pulse ring at exact click coordinates
 *  - Play/Pause with real-time speed-based step advancement
 *  - Timeline scrubber (input[type=range]) synced to current step
 *  - Speed toggles: 1× / 1.5× / 2×
 *  - Keyboard shortcuts: ← → to step, Space to play/pause
 */

import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { TraceRun, TraceStep } from "@/lib/types";
import { formatMs, clamp } from "@/lib/utils";

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface ReplayPlayerProps {
  trace: TraceRun;
  /** Base URL for resolving screenshot paths (e.g. a presigned CDN prefix) */
  baseUrl?: string;
  /** Externally controlled current step index */
  currentIndex: number;
  /** Called when the player advances or scrubs to a new step */
  onStepChange: (index: number) => void;
}

// ---------------------------------------------------------------------------
// Speed options
// ---------------------------------------------------------------------------

const SPEEDS = [1, 1.5, 2] as const;
type Speed = (typeof SPEEDS)[number];

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ReplayPlayer({
  trace,
  baseUrl = "",
  currentIndex,
  onStepChange,
}: ReplayPlayerProps) {
  const steps = useMemo(() => trace.steps ?? [], [trace.steps]);
  const totalSteps = steps.length;
  const totalMs = trace.duration_ms ?? (steps.at(-1)?.timestamp_ms ?? 0);

  // ── Playback state ──
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<Speed>(1);

  // ── Screenshot image ref (to measure rendered dimensions for cursor) ──
  const imgRef = useRef<HTMLImageElement | null>(null);
  const areaRef = useRef<HTMLDivElement | null>(null);

  // ── Cursor ring position state ──
  const [cursorPos, setCursorPos] = useState<{ left: number; top: number } | null>(null);

  // ---------------------------------------------------------------------------
  // Current step shorthand
  // ---------------------------------------------------------------------------

  const step: TraceStep | undefined = steps[currentIndex];

  // Steps without a screenshot (thoughts, tool calls) keep showing the last frame.
  const shotStep = steps
    .slice(0, currentIndex + 1)
    .reverse()
    .find((s) => s.visual?.screenshot_file);

  // ---------------------------------------------------------------------------
  // Navigate to a step
  // ---------------------------------------------------------------------------

  const goTo = useCallback(
    (index: number) => {
      onStepChange(clamp(index, 0, totalSteps - 1));
    },
    [onStepChange, totalSteps]
  );

  // ---------------------------------------------------------------------------
  // Playback engine
  // ---------------------------------------------------------------------------

  const stopPlay = useCallback(() => setIsPlaying(false), []);

  const startPlay = useCallback(() => {
    if (currentIndex >= totalSteps - 1) onStepChange(0);
    setIsPlaying(true);
  }, [currentIndex, onStepChange, totalSteps]);

  // Each change of step (or speed) schedules the next advance.
  useEffect(() => {
    if (!isPlaying) return;
    if (currentIndex >= totalSteps - 1) {
      setIsPlaying(false);
      return;
    }
    const gap = steps[currentIndex + 1].timestamp_ms - steps[currentIndex].timestamp_ms;
    const timer = setTimeout(() => onStepChange(currentIndex + 1), Math.max(gap / speed, 80));
    return () => clearTimeout(timer);
  }, [isPlaying, speed, currentIndex, totalSteps, steps, onStepChange]);

  // ---------------------------------------------------------------------------
  // Keyboard shortcuts
  // ---------------------------------------------------------------------------

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT") return;
      if (e.key === "ArrowRight") { stopPlay(); goTo(currentIndex + 1); }
      else if (e.key === "ArrowLeft") { stopPlay(); goTo(currentIndex - 1); }
      else if (e.key === " ") { e.preventDefault(); isPlaying ? stopPlay() : startPlay(); }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [currentIndex, goTo, isPlaying, startPlay, stopPlay]);

  // ---------------------------------------------------------------------------
  // Cursor ring positioning
  // ---------------------------------------------------------------------------

  const updateCursorPos = useCallback(() => {
    const cursor = shotStep?.visual?.cursor;
    const viewport = shotStep?.visual?.viewport ?? { width: 1280, height: 720 };
    if (!cursor || !imgRef.current || !areaRef.current) {
      setCursorPos(null);
      return;
    }
    const imgRect = imgRef.current.getBoundingClientRect();
    const areaRect = areaRef.current.getBoundingClientRect();
    const scaleX = imgRect.width / viewport.width;
    const scaleY = imgRect.height / viewport.height;
    setCursorPos({
      left: imgRect.left - areaRect.left + cursor.x * scaleX,
      top:  imgRect.top  - areaRect.top  + cursor.y * scaleY,
    });
  }, [shotStep]);

  useEffect(() => {
    updateCursorPos();
    window.addEventListener("resize", updateCursorPos);
    return () => window.removeEventListener("resize", updateCursorPos);
  }, [updateCursorPos]);

  // ---------------------------------------------------------------------------
  // Screenshot URL
  // ---------------------------------------------------------------------------

  const screenshotSrc = shotStep?.visual?.screenshot_file
    ? `${baseUrl}/${shotStep.visual.screenshot_file}`
    : null;

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="flex flex-col h-full bg-al-bg">

      {/* ── Screenshot area ── */}
      <div
        ref={areaRef}
        className="relative flex-1 flex items-center justify-center overflow-hidden"
        style={{ background: "#080810" }}
      >
        {screenshotSrc ? (
          <>
            {/* eslint-disable-next-line @next/next/no-img-element -- recorded frames, no optimisation */}
            <img
              ref={imgRef}
              src={screenshotSrc}
              alt={`Step ${currentIndex} screenshot`}
              className="max-w-full max-h-full object-contain select-none"
              onLoad={updateCursorPos}
              draggable={false}
            />
            {/* Cursor pulse ring */}
            {cursorPos && (
              <div
                className="cursor-ring absolute pointer-events-none"
                style={{
                  left: cursorPos.left,
                  top: cursorPos.top,
                  width: 32,
                  height: 32,
                  borderRadius: "50%",
                  border: "3px solid #7c6df0",
                  background: "rgba(124,109,240,0.25)",
                  transform: "translate(-50%, -50%)",
                }}
              />
            )}
          </>
        ) : (
          <div className="text-al-muted text-sm text-center px-6">
            <div className="text-3xl mb-3 opacity-30">🖥</div>
            {totalSteps === 0
              ? "No steps recorded in this run."
              : "No screenshot for this step."}
          </div>
        )}

        {/* Step type badge overlaid in top-left of screenshot area */}
        {step && (
          <div className="absolute top-3 left-3 px-2 py-1 rounded text-xs font-bold uppercase tracking-wider bg-black/50 text-al-muted">
            {step.type}
          </div>
        )}
      </div>

      {/* ── Controls ── */}
      <div className="flex-shrink-0 px-4 py-3 bg-al-surface border-t border-al-border space-y-2.5">

        {/* Scrubber row */}
        <div className="flex items-center gap-3">
          <span className="text-xs text-al-muted w-12 tabular-nums">
            {step ? formatMs(step.timestamp_ms) : "0.0s"}
          </span>
          <input
            type="range"
            min={0}
            max={Math.max(totalSteps - 1, 0)}
            value={currentIndex}
            step={1}
            className="flex-1"
            onChange={(e) => {
              stopPlay();
              goTo(parseInt(e.target.value));
            }}
          />
          <span className="text-xs text-al-muted w-12 text-right tabular-nums">
            {formatMs(totalMs)}
          </span>
        </div>

        {/* Button row */}
        <div className="flex items-center gap-2">
          {/* Play / Pause */}
          <button
            onClick={() => (isPlaying ? stopPlay() : startPlay())}
            disabled={totalSteps === 0}
            title="Play / Pause (Space)"
            className="w-9 h-9 rounded-full bg-al-accent hover:bg-al-accent-dim text-white flex items-center justify-center text-sm flex-shrink-0 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {isPlaying ? "⏸" : "▶"}
          </button>

          {/* Step back */}
          <button
            onClick={() => { stopPlay(); goTo(currentIndex - 1); }}
            disabled={currentIndex === 0}
            title="Previous step (←)"
            className="w-8 h-8 rounded flex items-center justify-center text-al-muted hover:text-al-text hover:bg-al-border transition-colors disabled:opacity-30 disabled:cursor-not-allowed text-sm"
          >
            ‹
          </button>

          {/* Step forward */}
          <button
            onClick={() => { stopPlay(); goTo(currentIndex + 1); }}
            disabled={currentIndex >= totalSteps - 1}
            title="Next step (→)"
            className="w-8 h-8 rounded flex items-center justify-center text-al-muted hover:text-al-text hover:bg-al-border transition-colors disabled:opacity-30 disabled:cursor-not-allowed text-sm"
          >
            ›
          </button>

          {/* Speed toggles */}
          <div className="flex gap-1 ml-1">
            {SPEEDS.map((s) => (
              <button
                key={s}
                onClick={() => setSpeed(s)}
                className={`px-2.5 py-1 rounded text-xs font-semibold border transition-colors ${
                  speed === s
                    ? "bg-al-accent border-al-accent text-white"
                    : "bg-transparent border-al-border text-al-muted hover:border-al-accent hover:text-al-text"
                }`}
              >
                {s}×
              </button>
            ))}
          </div>

          {/* Step counter */}
          <span className="ml-auto text-xs text-al-muted tabular-nums">
            Step {totalSteps === 0 ? 0 : currentIndex + 1} / {totalSteps}
          </span>
        </div>
      </div>
    </div>
  );
}
