import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KanbanBoard } from "@/components/KanbanBoard";
import { initialData } from "@/lib/kanban";

const getFirstColumn = () => screen.getAllByTestId(/column-/i)[0];
const jsonResponse = (body: unknown, init?: ResponseInit) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });

describe("KanbanBoard", () => {
  let fetchMock: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.restoreAllMocks();
    fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url === "/api/board" && (!init || init.method === undefined || init.method === "GET")) {
        return jsonResponse(initialData);
      }
      if (url === "/api/board" && init?.method === "PUT") {
        const body = init.body ? JSON.parse(String(init.body)) : initialData;
        return jsonResponse(body);
      }
      throw new Error(`Unhandled fetch call: ${url}`);
    });
  });

  it("renders five columns", async () => {
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Kanban Studio" });
    expect(screen.getAllByTestId(/column-/i)).toHaveLength(5);
  });

  it("renames a column", async () => {
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Kanban Studio" });
    const column = getFirstColumn();
    const input = within(column).getByLabelText("Column title");
    await userEvent.clear(input);
    await userEvent.type(input, "New Name");
    expect(input).toHaveValue("New Name");
  });

  it("adds and removes a card", async () => {
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Kanban Studio" });
    const column = getFirstColumn();
    const addButton = within(column).getByRole("button", {
      name: /add a card/i,
    });
    await userEvent.click(addButton);

    const titleInput = within(column).getByPlaceholderText(/card title/i);
    await userEvent.type(titleInput, "New card");
    const detailsInput = within(column).getByPlaceholderText(/details/i);
    await userEvent.type(detailsInput, "Notes");

    await userEvent.click(within(column).getByRole("button", { name: /add card/i }));

    expect(within(column).getByText("New card")).toBeInTheDocument();

    const deleteButton = within(column).getByRole("button", {
      name: /delete new card/i,
    });
    await userEvent.click(deleteButton);

    expect(within(column).queryByText("New card")).not.toBeInTheDocument();
  });

  it("refreshes board when ai update event fires", async () => {
    const updated = {
      ...initialData,
      columns: initialData.columns.map((column, index) =>
        index === 0 ? { ...column, title: "AI Updated Backlog" } : column
      ),
    };
    fetchMock.mockReset();
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url === "/api/board" && (!init || init.method === undefined || init.method === "GET")) {
        const calls = fetchMock.mock.calls.filter((call) => {
          const callUrl = typeof call[0] === "string" ? call[0] : call[0].toString();
          const callInit = call[1] as RequestInit | undefined;
          return callUrl === "/api/board" && (!callInit || callInit.method === undefined || callInit.method === "GET");
        });
        return jsonResponse(calls.length > 1 ? updated : initialData);
      }
      if (url === "/api/board" && init?.method === "PUT") {
        return jsonResponse(initialData);
      }
      throw new Error(`Unhandled fetch call: ${url}`);
    });

    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Kanban Studio" });
    expect(screen.getByDisplayValue("Backlog")).toBeInTheDocument();

    await act(async () => {
      window.dispatchEvent(new CustomEvent("pm:board-refresh"));
    });

    expect(await screen.findByDisplayValue("AI Updated Backlog")).toBeInTheDocument();
  });
});
