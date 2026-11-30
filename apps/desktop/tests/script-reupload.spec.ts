import { expect, test } from "./fixtures";
import { clickUntil } from "./navigation";
import { openLeads } from "./simulation";

/** Re-uploading a list with new scripts: a preview to confirm, then a summary and one-step undo. */

const script = (version: number) =>
  `"# Opening\nHi there, this is Alex from Example Seller. Version ${version}.\n\n# Close\nWould Tuesday work?"`;

const csv = (versions: number[]) =>
  [
    "name,phone,company,timezone,script",
    ...versions.map(
      (version, index) =>
        `Reupload ${index},+1212555${3100 + index},Reupload Co ${index},America/New_York,${script(version)}`,
    ),
  ].join("\n");

test("a re-uploaded list says what it will replace, then can be undone", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("Opening your workspace…")).toBeHidden();
  const sample = page.getByRole("button", {
    name: "Try a simulated workspace",
  });
  if (await sample.isVisible()) await sample.click();
  await openLeads(page);
  await page.getByLabel("List name").fill("Re-upload list");
  await page.getByLabel("CSV lead data").fill(csv([1, 1, 1]));
  await page.getByRole("button", { name: "Import leads", exact: true }).click();
  await expect(page.getByText(/^3 imported/)).toBeVisible({ timeout: 30_000 });
  // The import is finished only once its reloads are: a click before that is ignored.
  await expect(
    page.getByText("Import finished · 3 new contacts · 0 matched."),
  ).toBeVisible({ timeout: 30_000 });

  await page.getByLabel("List name").fill("Re-upload list");
  await page.getByLabel("CSV lead data").fill(csv([2, 1, 1]));
  await expect(
    page.getByLabel("Only update scripts of leads already here"),
  ).toBeVisible();
  const messages: string[] = [];
  page.on("dialog", (dialog) => {
    messages.push(dialog.message());
    void dialog.accept();
  });
  await clickUntil(
    page.getByRole("button", { name: "Import leads", exact: true }),
    () =>
      expect(page.getByTestId("reupload-summary")).toHaveText(
        "1 replaced · 2 unchanged",
        { timeout: 5_000 },
      ),
    60_000,
  );
  expect(messages).toEqual([
    expect.stringContaining("1 script will be replaced and 2 unchanged."),
  ]);
  await page.getByRole("button", { name: "Undo script changes" }).click();
  await expect(
    page.getByText("Restored the previous script on 1 lead."),
  ).toBeVisible();
});
