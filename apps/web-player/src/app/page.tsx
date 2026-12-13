/**
 * Landing page — AgentRecordz home with quickstart snippet and CTA.
 */

const REPO_URL = process.env.NEXT_PUBLIC_REPO_URL;

const QUICKSTART = `import agentrecordz
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()

    with agentrecordz.record(task_name="Search Wikipedia", page=page) as session:
        session.log_thought("Opening Wikipedia homepage")
        page.goto("https://www.wikipedia.org")

        session.log_thought("Typing search query")
        page.fill("input#searchInput", "Artificial Intelligence")
        page.get_by_role("button", name="Search").click()

# ✅ Recording saved → .agentrecordz/runs/run_3f9a1c2b7d
# 🔗 View locally:  agentrecordz view run_3f9a1c2b7d`;

export default function HomePage() {
  return (
    <main className="min-h-screen bg-al-bg text-al-text flex flex-col">

      {/* ── Navbar ── */}
      <nav className="flex items-center justify-between px-6 py-4 border-b border-al-border bg-al-surface flex-shrink-0">
        <div className="flex items-center gap-2">
          <img src="/logo-dark.svg" alt="AgentRecordz" className="h-8 w-auto" />
          <span className="ml-2 text-xs px-2 py-0.5 rounded bg-al-accent/20 text-al-accent font-semibold">
            Alpha
          </span>
        </div>
        {REPO_URL && (
          <a
            href={REPO_URL}
            className="text-sm text-al-muted hover:text-al-text transition-colors"
            target="_blank"
            rel="noopener noreferrer"
          >
            GitHub ↗
          </a>
        )}
      </nav>

      {/* ── Hero ── */}
      <section className="flex-1 flex flex-col items-center justify-center text-center px-6 py-20 max-w-4xl mx-auto w-full">
        <img src="/logo-dark.svg" alt="AgentRecordz" className="h-20 w-auto max-w-full mb-8" />
        <h1 className="text-5xl font-extrabold mb-4 bg-gradient-to-br from-al-text to-al-accent bg-clip-text text-transparent leading-tight">
          Loom for AI Agents
        </h1>
        <p className="text-xl text-al-muted max-w-2xl mb-10 leading-relaxed">
          Record end-to-end AI agent runs — browser actions, screenshots, LLM
          reasoning — and replay them as{" "}
          <strong className="text-al-text">visual, human-readable sessions</strong>{" "}
          you can inspect on your own computer.
        </p>

        {/* Architecture diagram (ASCII art) */}
        <div className="mb-14 w-full max-w-2xl text-left">
          <div className="bg-al-surface border border-al-border rounded-xl p-5 font-mono text-xs text-al-muted leading-relaxed">
            <div className="text-al-accent font-bold mb-2 text-sm">System Overview</div>
            <pre className="overflow-x-auto">{`Your AI agent (Playwright, or any Python code)
        |
        v
AgentRecordz SDK
  - screenshots, clicks, typing, navigation
  - agent thoughts and tool calls
        |
        +--> .agentrecordz/runs/<run_id>/   (on your machine)
                view locally: agentrecordz view <run_id>
                web player:   http://localhost:3420/v/<run_id>`}</pre>
          </div>
        </div>

        {/* Quickstart code */}
        <div className="w-full max-w-2xl text-left">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-bold">Quickstart</h2>
            <div className="flex gap-2">
              <span className="text-xs px-2 py-1 rounded bg-al-surface border border-al-border text-al-muted">
                Python 3.9+
              </span>
              <span className="text-xs px-2 py-1 rounded bg-al-surface border border-al-border text-al-muted">
                Apache 2.0
              </span>
            </div>
          </div>
          <div className="bg-al-surface border border-al-border rounded-xl overflow-hidden">
            <div className="flex items-center gap-2 px-4 py-2.5 border-b border-al-border bg-black/20">
              <div className="w-3 h-3 rounded-full bg-red-500/70" />
              <div className="w-3 h-3 rounded-full bg-yellow-500/70" />
              <div className="w-3 h-3 rounded-full bg-green-500/70" />
              <span className="ml-2 text-xs text-al-muted font-mono">demo_agent.py</span>
            </div>
            <pre className="p-4 text-xs text-al-text overflow-x-auto leading-relaxed font-mono">
              {QUICKSTART}
            </pre>
          </div>
        </div>

        {/* Feature grid */}
        <div className="mt-20 grid grid-cols-1 sm:grid-cols-3 gap-6 w-full max-w-3xl text-left">
          {[
            {
              icon: "🎥",
              title: "Visual Replay",
              desc: "Screenshot-by-screenshot playback with animated cursor overlays at exact click coordinates.",
            },
            {
              icon: "🧠",
              title: "Agent Thoughts",
              desc: "Synchronized LLM reasoning chain on the right pane. Click any thought to jump the player.",
            },
            {
              icon: "📦",
              title: "100% Local & Internal",
              desc: "All recordings, screenshots, and traces stay on your own machine or internal system forever.",
            },
          ].map((f) => (
            <div
              key={f.title}
              className="bg-al-surface border border-al-border rounded-xl p-5 hover:border-al-accent/50 transition-colors"
            >
              <div className="text-3xl mb-3">{f.icon}</div>
              <h3 className="font-semibold mb-1">{f.title}</h3>
              <p className="text-sm text-al-muted leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="border-t border-al-border py-6 text-center text-xs text-al-muted flex-shrink-0">
        <p>
          AgentRecordz is open-source under the Apache 2.0 License.
        </p>
      </footer>
    </main>
  );
}
