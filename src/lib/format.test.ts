import { expect, test } from "vitest";
import { format, type Format } from "./format";

// In these texts, [ and ] are the ends of the selection, and ^ is the cursor.
function press(kind: Format, marked: string) {
  const start = marked.search(/[[^]/);
  const isCursor = marked[start] === "^";
  const text = marked.replace(/[[\]^]/g, "");
  const end = isCursor ? start : marked.indexOf("]") - 1;
  const { from, to, insert, select } = format(kind, text, start, end);
  const after = text.slice(0, from) + insert + text.slice(to);
  const [a, b] = select;
  return a === b ? `${after.slice(0, a)}^${after.slice(a)}` : `${after.slice(0, a)}[${after.slice(a, b)}]${after.slice(b)}`;
}

test.each([
  ["a word", "Give [one] detail", "Give [**one**] detail"],
  ["a word again", "Give [**one**] detail", "Give [one] detail"],
  ["a word between its stars", "Give **[one]** detail", "Give [one] detail"],
  ["a word with a space", "Give [one ]detail", "Give [**one** ]detail"],
  ["nothing", "Give ^", "Give **[bold text]**"],
  ["words that are partly bold", "[one **true** detail]", "[**one true detail**]"],
  ["several lines", "[- One\n\nTwo]", "[- **One**\n\n**Two**]"],
])("bold: %s", (_, before, after) => expect(press("bold", before)).toBe(after));

test.each([
  ["the line with the cursor", "Start ^with them", "## Start with them^"],
  ["the same line again", "## Start ^with them", "Start with them^"],
  ["a smaller heading", "### Start^", "## Start^"],
  ["an empty text", "^", "## [Heading]"],
  ["a line between others", "One\nT^wo\nThree", "One\n\n## Two^\n\nThree"],
])("heading: %s", (_, before, after) => expect(press("heading", before)).toBe(after));

test.each([
  ["lines", "[One\nTwo]", "[- One\n- Two]"],
  ["the same lines again", "[- One\n- Two]", "[One\nTwo]"],
  ["a selection that ends on the next line", "[One\n]Two", "[- One]\n\nTwo"],
  ["a line below a list", "- One\nT^wo", "- One\n- Two^"],
  ["an item with text below", "One^\nMore", "- One^\n\nMore"],
  ["a heading", "## One^", "- One^"],
  ["an empty line", "One\n\n^", "One\n\n- [List item]"],
])("list: %s", (_, before, after) => expect(press("list", before)).toBe(after));

const table = "| [First column] | Second column |\n|---|---|\n| Text | Text |\n| Text | Text |";
test.each([
  ["an empty text", "^", table],
  ["the middle of a paragraph", "O^ne\nTwo\n\nThree", `One\nTwo\n\n${table}\n\nThree`],
  ["the line below a paragraph", "One\n^", `One\n\n${table}`],
  ["the end of the text", "One^", `One\n\n${table}`],
])("table: in %s", (_, before, after) => expect(press("table", before)).toBe(after));
