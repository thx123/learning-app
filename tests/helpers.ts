import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery";

export async function signUp(page: Page) {
  const email = `${randomUUID()}@example.com`;
  // The sign-in page has the same fields, so wait until it is gone.
  await expect(page.getByRole("heading", { name: "Create an account" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  return email;
}

/** Whether the studio has saved what was typed. */
export const status = (page: Page) => page.locator(".status").getByRole("status");

/** The card at the top of a course's page in the studio. */
export const standing = (page: Page) => page.getByRole("region", { name: "What learners see" });

// Runs Python in api/, on the browser tests' own database.
export function runInApi(...options: string[]) {
  return execFileSync("uv", ["run", "--directory", "api", "--locked", "python", ...options], {
    encoding: "utf8",
    env: { ...process.env, DATABASE_URL: process.env.BROWSER_DATABASE_URL },
  });
}

export async function openStudio(page: Page) {
  await page.goto("/sign-up/?next=/courses/");
  runInApi("-m", "learning_api.editors", "add", await signUp(page));
  await page.goto("/studio/");
}

export async function checkLayout(page: Page, { axe = true } = {}) {
  await expect(page).toHaveTitle(/Learning App/); // It can arrive just after the page.
  if (axe) expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  expect(overflow, page.url()).toBeLessThanOrEqual(0);
}
