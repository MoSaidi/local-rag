import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
test("admin workspace", async ({ page }) => {
  test.setTimeout(180000);
  if (!process.env.COMPOSE_PROJECT_NAME?.startsWith("rag-verify-"))
    throw Error("Use task integration");
  const url = "http://127.0.0.1:" + process.env.PORT;
  const password = readFileSync(
    "../../../.local/" + process.env.SECRETS_DIR + "/admin",
    "utf-8",
  ).trim();
  await page.goto(url);
  await page.getByLabel("Password").fill("wrong");
  await page.getByText("Sign in", { exact: true }).click();
  const error = page.locator('[data-sonner-toast][data-type="error"]');
  await expect(error).toContainText("Invalid credentials");
  await error.locator("[data-close-button]").click();
  await expect(error).toHaveCount(0);
  await page.getByLabel("Password").fill(password);
  await page.getByText("Sign in", { exact: true }).click();
  await expect(page.getByLabel("Message", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Ask a question" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Language model" }).click();
  await expect(page.getByText("Manage models")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByLabel("Help", { exact: true }).click();
  await expect(page.getByText("Using Local RAG")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByText("Help me brainstorm a project").click();
  await expect(page.getByLabel("Message", { exact: true })).toHaveValue(
    "Help me brainstorm a project",
  );
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Upload documents" }).click();
  await (
    await chooser
  ).setFiles({
    name: "paperclip.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Upload from the chat composer."),
  });
  await expect(
    page.getByText("paperclip.txt uploaded for indexing"),
  ).toBeVisible();
  await page.getByRole("link", { name: "Documents" }).click();
  await page.locator("input[type=file]").setInputFiles({
    name: "browser-fixture.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Blue spruce trees grow in the mountains."),
  });
  const doc = page.locator(".doc").filter({ hasText: "browser-fixture.txt" });
  await expect(doc.locator(".pill")).toContainText("indexed", {
    timeout: 30000,
  });
  await doc.locator("summary").click();
  await expect(doc.getByText(/Uploaded /)).toBeVisible();
  await page.getByRole("link", { name: "Chat", exact: true }).click();
  await page
    .getByLabel("Message", { exact: true })
    .fill("Blue spruce trees grow in the mountains.");
  await page.getByLabel("Send", { exact: true }).click();
  await expect(page.getByLabel("Stop generation")).toBeVisible({
    timeout: 15000,
  });
  await expect(page.getByLabel("Copy response")).toBeVisible({
    timeout: 90000,
  });
  await expect(page.getByLabel("Send", { exact: true })).toBeVisible({
    timeout: 90000,
  });
  await page.getByText("browser-fixture.txt", { exact: false }).first().click();
  await expect(page.getByText("Download original")).toBeVisible();
  await page.getByLabel("Close").click();
  const modal = page.getByRole("dialog");
  await page.getByLabel("Conversation options").click();
  await page.getByRole("button", { name: "Rename" }).click();
  await modal.getByLabel("Conversation title").fill("Spruce trees");
  await modal.getByRole("button", { name: "Save" }).click();
  await expect(
    page.getByRole("button", { name: "Spruce trees" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Documents" }).click();
  let deletes = 0;
  page.on("request", (request) => {
    if (request.method() === "DELETE") deletes++;
  });
  await doc.getByTitle("Delete document").click();
  await expect(modal).toContainText("browser-fixture.txt");
  const cancel = modal.getByRole("button", { name: "Cancel" });
  await expect(cancel).toBeFocused();
  await cancel.click();
  await expect(modal).toBeHidden();
  await expect(doc).toBeVisible();
  await doc.getByTitle("Delete document").click();
  await page.keyboard.press("Escape");
  await expect(modal).toBeHidden();
  expect(deletes).toBe(0);
  await doc.getByTitle("Delete document").click();
  await modal.getByRole("button", { name: "Delete document" }).click();
  await expect(doc).toHaveCount(0, { timeout: 15000 });
  expect(deletes).toBe(1);
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByLabel("Temperature").fill("0.5");
  await page.getByText("Save changes").click();
  await expect(
    page.locator('[data-sonner-toast][data-type="success"]'),
  ).toContainText("Settings saved");
  await page.getByLabel("Toggle theme").click();
  await expect(page.locator("[data-sonner-toaster]")).toHaveAttribute(
    "data-sonner-theme",
    "dark",
  );
  await page.reload();
  await expect(page.getByLabel("Temperature")).toHaveValue("0.5");
  await page.getByText("System", { exact: true }).click();
  await expect(page.getByText("Ingestion worker")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Models", exact: true }).click();
  await page.getByRole("button", { name: "Restore defaults" }).click();
  await expect(modal).toBeVisible();
  await cancel.click();
  await page.getByLabel("Open menu").click();
  await expect(page.getByRole("link", { name: "Documents" })).toBeVisible();
});
