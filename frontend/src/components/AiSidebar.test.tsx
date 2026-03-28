import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AiSidebar } from "@/components/AiSidebar";

const jsonResponse = (body: unknown, init?: ResponseInit) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });

describe("AiSidebar", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("sends message and renders assistant reply", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({
        assistant_message: "I can help with that.",
        reasoning_summary: "No board changes needed.",
        board_updated: false,
        update_rejected: false,
      })
    );

    render(<AiSidebar />);
    await userEvent.type(
      screen.getByPlaceholderText(/ask ai to update your board/i),
      "Summarize my board"
    );
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText("I can help with that.")).toBeInTheDocument();
    expect(screen.getByTestId("ai-meta")).toHaveTextContent("No board changes needed.");
  });

  it("dispatches board refresh when ai updates board", async () => {
    const dispatchSpy = vi.spyOn(window, "dispatchEvent");
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({
        assistant_message: "I updated the board.",
        reasoning_summary: "Moved one card.",
        board_updated: true,
        update_rejected: false,
      })
    );

    render(<AiSidebar />);
    await userEvent.type(
      screen.getByPlaceholderText(/ask ai to update your board/i),
      "Move a card to review"
    );
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    await screen.findByText("I updated the board.");
    expect(dispatchSpy).toHaveBeenCalled();
    expect(screen.getByTestId("ai-meta")).toHaveTextContent("Board updated");
  });

  it("shows graceful error when request fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("network down"));

    render(<AiSidebar />);
    await userEvent.type(
      screen.getByPlaceholderText(/ask ai to update your board/i),
      "Try again"
    );
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(
      await screen.findByText(/unable to reach ai right now/i)
    ).toBeInTheDocument();
  });
});
