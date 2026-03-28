import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthGate } from "@/components/AuthGate";

vi.mock("@/components/KanbanBoard", () => ({
  KanbanBoard: () => <div>Board content</div>,
}));
vi.mock("@/components/AiSidebar", () => ({
  AiSidebar: () => <div>AI sidebar</div>,
}));

const jsonResponse = (body: unknown, init?: ResponseInit) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });

describe("AuthGate", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows login form for unauthenticated session", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ authenticated: false }));

    render(<AuthGate />);

    expect(await screen.findByRole("heading", { name: /project board access/i })).toBeInTheDocument();
    expect(screen.queryByText("Board content")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/session", { credentials: "include" });
  });

  it("logs in with valid credentials and reveals board", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ authenticated: false }))
      .mockResolvedValueOnce(jsonResponse({ authenticated: true }));

    render(<AuthGate />);

    await screen.findByRole("heading", { name: /project board access/i });
    await userEvent.type(screen.getByPlaceholderText(/username/i), "user");
    await userEvent.type(screen.getByPlaceholderText(/password/i), "password");
    await userEvent.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByText("Board content")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/login",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
      })
    );
  });

  it("shows error on invalid credentials", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ authenticated: false }))
      .mockResolvedValueOnce(
        jsonResponse({ detail: "Invalid credentials" }, { status: 401 })
      );

    render(<AuthGate />);

    await screen.findByRole("heading", { name: /project board access/i });
    await userEvent.type(screen.getByPlaceholderText(/username/i), "user");
    await userEvent.type(screen.getByPlaceholderText(/password/i), "wrong");
    await userEvent.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByText(/invalid username or password/i)).toBeInTheDocument();
    expect(screen.queryByText("Board content")).not.toBeInTheDocument();
  });

  it("logs out and returns to login screen", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ authenticated: true }))
      .mockResolvedValueOnce(jsonResponse({ authenticated: false }));

    render(<AuthGate />);

    expect(await screen.findByText("Board content")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /log out/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /project board access/i })).toBeInTheDocument();
    });
  });
});
