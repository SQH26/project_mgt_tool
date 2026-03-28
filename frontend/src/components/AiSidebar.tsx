"use client";

import { FormEvent, useState } from "react";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  meta?: string;
};

type AIChatResponse = {
  assistant_message: string;
  reasoning_summary: string | null;
  board_updated: boolean;
  update_rejected: boolean;
};

export const AiSidebar = () => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content: "Ask me to summarize, create, move, or rewrite cards.",
    },
  ]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextMessage = draft.trim();
    if (!nextMessage || loading) {
      return;
    }
    setDraft("");
    setError("");
    setLoading(true);
    setMessages((current) => [...current, { role: "user", content: nextMessage }]);

    try {
      const response = await fetch("/api/ai/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ message: nextMessage }),
      });
      if (!response.ok) {
        throw new Error("AI request failed");
      }
      const payload = (await response.json()) as AIChatResponse;
      const metaParts: string[] = [];
      if (payload.board_updated) {
        metaParts.push("Board updated");
      }
      if (payload.update_rejected) {
        metaParts.push("Suggested update was rejected");
      }
      if (payload.reasoning_summary) {
        metaParts.push(payload.reasoning_summary);
      }
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: payload.assistant_message,
          meta: metaParts.length > 0 ? metaParts.join(" - ") : undefined,
        },
      ]);
      if (payload.board_updated) {
        window.dispatchEvent(new CustomEvent("pm:board-refresh"));
      }
    } catch {
      setError("Unable to reach AI right now. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <aside className="fixed bottom-4 right-4 top-20 z-40 hidden w-[360px] flex-col rounded-3xl border border-[var(--stroke)] bg-white/95 shadow-[var(--shadow)] backdrop-blur lg:flex">
      <div className="border-b border-[var(--stroke)] px-5 py-4">
        <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
          AI Assistant
        </p>
        <h2 className="mt-2 font-display text-lg font-semibold text-[var(--navy-dark)]">
          Board Copilot
        </h2>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
        {messages.map((message, index) => (
          <div
            key={`${message.role}-${index}`}
            className={`rounded-2xl px-3 py-3 text-sm ${
              message.role === "user"
                ? "ml-8 bg-[var(--primary-blue)] text-white"
                : "mr-8 border border-[var(--stroke)] bg-[var(--surface)] text-[var(--navy-dark)]"
            }`}
          >
            <p>{message.content}</p>
            {message.meta ? (
              <p className="mt-2 text-xs opacity-80" data-testid="ai-meta">
                {message.meta}
              </p>
            ) : null}
          </div>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="border-t border-[var(--stroke)] p-4">
        <textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Ask AI to update your board..."
          rows={3}
          className="w-full resize-none rounded-xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
        />
        {error ? (
          <p className="mt-2 text-sm font-medium text-[var(--secondary-purple)]">{error}</p>
        ) : null}
        <button
          type="submit"
          disabled={loading}
          className="mt-3 w-full rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-70"
        >
          {loading ? "Sending..." : "Send"}
        </button>
      </form>
    </aside>
  );
};
