/**
 * api/runs/[runId]/[...path]/route.ts — Serves local trace.json and screenshots for a run.
 *
 * Looks up runs from local `.agentrecordz/runs/<runId>` directories inside the
 * user's own system so everything stays 100% internal and offline.
 */

import { NextRequest, NextResponse } from "next/server";
import { promises as fs } from "fs";
import os from "os";
import path from "path";

const CONTENT_TYPES: Record<string, string> = {
  ".json": "application/json; charset=utf-8",
  ".webp": "image/webp",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
};

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ runId: string; path: string[] }> }
) {
  const { runId, path: segments } = await context.params;

  if (!/^run_[a-zA-Z0-9_-]{4,32}$/.test(runId)) {
    return NextResponse.json({ error: "Invalid runId" }, { status: 400 });
  }

  if (!segments || segments.length === 0) {
    return NextResponse.json({ error: "Missing file path" }, { status: 400 });
  }

  // Prevent directory traversal
  const relPath = path.normalize(segments.join("/")).replace(/^(\.\.(\/|\\|$))+/, "");
  if (relPath.includes("..")) {
    return NextResponse.json({ error: "Invalid path" }, { status: 400 });
  }

  const ext = path.extname(relPath).toLowerCase();
  const contentType = CONTENT_TYPES[ext] ?? "application/octet-stream";

  const candidateRoots = [
    ...(process.env.AGENTRECORDZ_RUNS_DIR
      ? [path.resolve(process.env.AGENTRECORDZ_RUNS_DIR, runId)]
      : []),
    path.resolve(os.homedir(), ".agentrecordz", "runs", runId),
    path.resolve(process.cwd(), ".agentrecordz", "runs", runId),
    path.resolve(process.cwd(), "..", "..", ".agentrecordz", "runs", runId),
    path.resolve(process.cwd(), "..", "..", "packages", "sdk-python", ".agentrecordz", "runs", runId),
  ];

  for (const root of candidateRoots) {
    const target = path.resolve(root, relPath);
    if (!target.startsWith(root)) continue;
    try {
      const data = await fs.readFile(target);
      return new NextResponse(data, {
        status: 200,
        headers: {
          "Content-Type": contentType,
          "Cache-Control": "public, max-age=60",
        },
      });
    } catch {
      // Try next candidate
    }
  }

  return NextResponse.json({ error: "File not found" }, { status: 404 });
}
