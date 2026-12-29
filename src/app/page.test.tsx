// The browser tests always have a demo link, so the home page without one is only drawn here.
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, test, vi } from "vitest";
import Home from "./page";

vi.mock("next/server", () => ({ connection: async () => {} }));
afterEach(() => vi.unstubAllEnvs());

async function drawHome(demoLink: string) {
  vi.stubEnv("DEMO_LINK", demoLink);
  const html = renderToStaticMarkup(await Home());
  const headings = [...html.matchAll(/<h([1-3])[^>]*>(.*?)<\/h\1>/g)].map(([, level, text]) => `${level} ${text}`);
  return { html, headings };
}

const always = [
  "2 Learn to use AI at work",
  "2 Practice Python",
  "2 Try a Python question",
  "3 Filter or choose?",
];

test("the studio comes first when there is a demo link", async () => {
  const { headings } = await drawHome("http://localhost:3000/try/example/");
  expect(headings).toEqual(["1 Learning App", "2 Try making a course", ...always]);
});

test("without a demo link, nothing mentions the studio", async () => {
  const { html, headings } = await drawHome("");
  expect(headings).toEqual(["1 Learning App", ...always]);
  expect(html).not.toMatch(/studio|making a course/);
});
