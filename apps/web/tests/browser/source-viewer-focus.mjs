import assert from "node:assert/strict";

/**
 * Browser regression using the existing browser tool's Playwright-compatible API.
 * The caller supplies a /ask page with a grounded answer containing a citation and
 * its evidence card. Use synthetic evidence in an isolated test runtime, never a
 * private document. This is separate from Node unit tests and requires a browser.
 */
export async function verifySourceViewerFocus(page, labels) {
  const openers = page.getByRole("button", { name: labels.open, exact: true });
  const viewer = page.getByRole("region", { name: labels.viewer, exact: true });
  assert.ok(await openers.count() >= 2, "Need citation and evidence source controls");

  async function assertViewerFocused(message) {
    assert.equal(await viewer.evaluate((element) => element === document.activeElement), true, message);
  }
  async function assertOpenerFocused(opener, message) {
    assert.equal(await opener.evaluate((element) => element === document.activeElement), true, message);
  }

  await openers.first().press("Enter");
  await assertViewerFocused("Opening must focus the source viewer");
  const savedPdf = page.getByRole("link", { name: labels.savedPdf, exact: true });
  await savedPdf.waitFor({ state: "visible" });
  const originalBlob = await savedPdf.getAttribute("href", {});

  await openers.last().press("Enter");
  await assertViewerFocused("Reopening the same document/page must refocus the viewer");
  assert.equal(await savedPdf.getAttribute("href", {}), originalBlob,
    "Reopening must retain the existing PDF instead of refetching/remounting it");

  await viewer.press("Escape");
  assert.equal(await viewer.count(), 0, "Escape must close the viewer");
  await assertOpenerFocused(openers.last(), "Escape must return focus to the latest trigger");

  await openers.first().press("Enter");
  await assertViewerFocused("Opening again after Escape must focus the viewer");
  await page.getByRole("button", { name: labels.close, exact: true }).press("Enter");
  assert.equal(await viewer.count(), 0, "Close button must close the viewer");
  await assertOpenerFocused(openers.first(), "Close must return focus to its trigger");
  return "Opening, same-page reopening, PDF retention, Escape, close and return focus passed";
}
