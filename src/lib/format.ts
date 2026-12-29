// What the formatting buttons in the studio do to a lesson's Markdown. Plain functions, so that they
// can be tested.
export type Format = "heading" | "bold" | "list" | "table";

// Replaces the text between `from` and `to`, and then selects a part of the new text.
export type Change = { from: number; to: number; insert: string; select: [number, number] };

const MARK = /^\s*(?:#{1,6}|[-*+]|\d+[.)])\s+/; // Of a heading or a list.
const isBullet = (line: string) => /^\s*[-*+]\s/.test(line);
const isHeading = (line: string) => line.startsWith("## ");

export function format(kind: Format, text: string, start: number, end: number): Change {
  if (kind === "bold") return bold(text, start, end);
  if (kind === "table") return table(text, end);
  return lines(kind, text, start, end);
}

// Asking for bold twice takes it away again, and so do the two below for a heading and a list.
function bold(text: string, start: number, end: number): Change {
  const chosen = text.slice(start, end);
  if (!chosen.trim()) return { from: end, to: end, insert: "**bold text**", select: [end + 2, end + 11] };
  const before = Math.max(0, start - 2);
  if (text.slice(before, start) === "**" && text.slice(end, end + 2) === "**") {
    return { from: before, to: end + 2, insert: chosen, select: [before, before + chosen.length] };
  }
  // Markdown needs the stars on each line, inside its spaces and after the mark of a list.
  const parts = chosen.split("\n").map(line => {
    const mark = MARK.exec(line)?.[0] ?? /^\s*/.exec(line)![0];
    const words = line.slice(mark.length).trimEnd();
    return { mark, words, rest: line.slice(mark.length + words.length) };
  });
  const isBold = parts.every(({ words }) => !words || /^\*\*[^*]+\*\*$/.test(words));
  const insert = parts
    .map(({ mark, words, rest }) => {
      const plain = words.replaceAll("**", "");
      return mark + (isBold || !plain ? plain : `**${plain}**`) + rest;
    })
    .join("\n");
  return { from: start, to: end, insert, select: [start, start + insert.length] };
}

// Turns every line that is touched into a heading or a list item.
function lines(kind: "heading" | "list", text: string, start: number, end: number): Change {
  const last = end > start && text[end - 1] === "\n" ? end - 1 : end; // Without the line after it.
  const from = text.lastIndexOf("\n", start - 1) + 1;
  const to = endOfLine(text, last);
  const [mark, sample, has] = kind === "heading" ? ["## ", "Heading", isHeading] : ["- ", "List item", isBullet];
  const chosen = text.slice(from, to).split("\n");
  const isEmpty = chosen.every(line => !line.trim());
  const removes = !isEmpty && chosen.every(line => !line.trim() || has(line));
  const block = isEmpty
    ? mark + sample
    : chosen.map(line => (line.trim() ? (removes ? "" : mark) + line.replace(MARK, "") : line)).join("\n");

  // Without an empty line between them, Markdown can join it with the text above or below.
  const isApart = (line: string) => !line.trim() || (kind === "list" && !removes && isBullet(line));
  const above = text.slice(0, Math.max(0, from - 1)).split("\n").at(-1)!;
  const below = text.slice(to + 1).split("\n")[0]!;
  const lead = isApart(above) ? "" : "\n";
  const first = from + lead.length;
  const until = first + block.length;
  return {
    from,
    to,
    insert: lead + block + (isApart(below) ? "" : "\n"),
    select: isEmpty ? [first + mark.length, until] : start === end ? [until, until] : [first, until],
  };
}

// Adds a table to fill in, after the paragraph, list or table that the cursor is in.
function table(text: string, end: number): Change {
  let at = endOfLine(text, end);
  while (at < text.length && text.slice(text.lastIndexOf("\n", at - 1) + 1, at).trim()) at = endOfLine(text, at + 1);
  const above = text.slice(0, at);
  const below = text.slice(at);
  const lead = above.trim() ? "\n".repeat(2 - Math.min(2, /\n*$/.exec(above)![0].length)) : "";
  const rest = below.trim() ? "\n".repeat(2 - Math.min(2, /^\n*/.exec(below)![0].length)) : "";
  const name = "First column";
  const rows = `| ${name} | Second column |\n|---|---|\n| Text | Text |\n| Text | Text |`;
  const first = at + lead.length + 2;
  return { from: at, to: at, insert: lead + rows + rest, select: [first, first + name.length] };
}

function endOfLine(text: string, from: number) {
  const at = text.indexOf("\n", from);
  return at < 0 ? text.length : at;
}
