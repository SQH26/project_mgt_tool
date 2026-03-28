import { expect, test, type Page } from "@playwright/test";

const mockAuthApi = async (page: Page) => {
  let authenticated = false;
  let board = {
    schema_version: 1,
    columns: [
      { id: "col-backlog", title: "Backlog", cardIds: ["card-1", "card-2"] },
      { id: "col-discovery", title: "Discovery", cardIds: ["card-3"] },
      { id: "col-progress", title: "In Progress", cardIds: ["card-4", "card-5"] },
      { id: "col-review", title: "Review", cardIds: ["card-6"] },
      { id: "col-done", title: "Done", cardIds: ["card-7", "card-8"] },
    ],
    cards: {
      "card-1": {
        id: "card-1",
        title: "Align roadmap themes",
        details: "Draft quarterly themes with impact statements and metrics.",
      },
      "card-2": {
        id: "card-2",
        title: "Gather customer signals",
        details: "Review support tags, sales notes, and churn feedback.",
      },
      "card-3": {
        id: "card-3",
        title: "Prototype analytics view",
        details: "Sketch initial dashboard layout and key drill-downs.",
      },
      "card-4": {
        id: "card-4",
        title: "Refine status language",
        details: "Standardize column labels and tone across the board.",
      },
      "card-5": {
        id: "card-5",
        title: "Design card layout",
        details: "Add hierarchy and spacing for scanning dense lists.",
      },
      "card-6": {
        id: "card-6",
        title: "QA micro-interactions",
        details: "Verify hover, focus, and loading states.",
      },
      "card-7": {
        id: "card-7",
        title: "Ship marketing page",
        details: "Final copy approved and asset pack delivered.",
      },
      "card-8": {
        id: "card-8",
        title: "Close onboarding sprint",
        details: "Document release notes and share internally.",
      },
    },
  };

  await page.route("**/api/session", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ authenticated }),
    });
  });

  await page.route("**/api/login", async (route) => {
    const payload = route.request().postDataJSON() as
      | { username?: string; password?: string }
      | undefined;
    const valid = payload?.username === "user" && payload?.password === "password";
    if (!valid) {
      await route.fulfill({
        status: 401,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Invalid credentials" }),
      });
      return;
    }
    authenticated = true;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ authenticated: true }),
    });
  });

  await page.route("**/api/logout", async (route) => {
    authenticated = false;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ authenticated: false }),
    });
  });

  await page.route("**/api/board", async (route) => {
    if (!authenticated) {
      await route.fulfill({
        status: 401,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Authentication required" }),
      });
      return;
    }
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(board),
      });
      return;
    }
    if (route.request().method() === "PUT") {
      board = route.request().postDataJSON() as typeof board;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(board),
      });
      return;
    }
    await route.fulfill({
      status: 405,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Method not allowed" }),
    });
  });

  await page.route("**/api/ai/chat", async (route) => {
    const payload = route.request().postDataJSON() as { message?: string } | undefined;
    if (payload?.message?.toLowerCase().includes("rename backlog to ai")) {
      board = {
        ...board,
        columns: board.columns.map((column, index) =>
          index === 0 ? { ...column, title: "AI Backlog" } : column
        ),
      };
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          assistant_message: "Renamed backlog to AI Backlog.",
          reasoning_summary: "Updated first column title.",
          board_updated: true,
          update_rejected: false,
          updated_board: board,
        }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        assistant_message: "No board updates needed.",
        reasoning_summary: "General response only.",
        board_updated: false,
        update_rejected: false,
        updated_board: null,
      }),
    });
  });
};

const login = async (page: Page) => {
  await page.getByPlaceholder("Username").fill("user");
  await page.getByPlaceholder("Password").fill("password");
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
};

test("loads the kanban board", async ({ page }) => {
  await mockAuthApi(page);
  await page.goto("/");
  await login(page);
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
});

test("adds a card to a column", async ({ page }) => {
  await mockAuthApi(page);
  await page.goto("/");
  await login(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Playwright card");
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Playwright card")).toBeVisible();
});

test("moves a card between columns", async ({ page }) => {
  await mockAuthApi(page);
  await page.goto("/");
  await login(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    columnBox.x + columnBox.width / 2,
    columnBox.y + 120,
    { steps: 12 }
  );
  await page.mouse.up();
  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("persists board changes across reload", async ({ page }) => {
  await mockAuthApi(page);
  await page.goto("/");
  await login(page);

  const firstColumn = page.locator('[data-testid^="column-"]').first();
  const titleInput = firstColumn.getByLabel("Column title");
  await titleInput.fill("Persisted Backlog");
  await page.reload();

  await expect(page.getByLabel("Column title").first()).toHaveValue("Persisted Backlog");
});

test("ai sidebar updates board and refreshes ui", async ({ page }) => {
  await mockAuthApi(page);
  await page.goto("/");
  await login(page);

  await page
    .getByPlaceholder("Ask AI to update your board...")
    .fill("Please rename backlog to ai");
  await page.getByRole("button", { name: /send/i }).click();

  await expect(page.getByText("Renamed backlog to AI Backlog.")).toBeVisible();
  await expect(page.getByLabel("Column title").first()).toHaveValue("AI Backlog");
});
