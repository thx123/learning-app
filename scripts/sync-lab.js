// Copies Python Lab from a checkout of its public repo into public/python/: `npm run sync-lab`.
// The checkout is expected beside this one; set PYTHON_LAB to use another folder.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const copied = ["index.html", "content", "src", "styles"];
const repo = "https://github.com/thx123/python-lab";

const app = fileURLToPath(new URL("..", import.meta.url));
const lab = resolve(process.env.PYTHON_LAB ?? join(app, "../python-lab"));
const target = join(app, "public/python");
const git = (...command) => execFileSync("git", command, { cwd: lab, encoding: "utf8" }).trim();

function stop(reason) {
  console.error(`Not copied: ${reason}`);
  process.exit(1);
}

// Only committed files from the public repo's main branch may end up here.
if (git("remote", "get-url", "origin").replace(/\.git$/, "") !== repo) {
  stop(`${lab} is not a clone of ${repo}.`);
}
if (git("status", "--porcelain", "--ignored")) stop(`${lab} has files that aren't committed.`);
git("fetch", "--quiet", "origin");
const commit = git("rev-parse", "HEAD");
if (commit !== git("rev-parse", "origin/main")) stop(`${lab} is not at origin/main. Pull first.`);

rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });
for (const name of copied) cpSync(join(lab, name), join(target, name), { recursive: true });
writeFileSync(join(target, "source.json"), `${JSON.stringify({ repo, commit }, null, 2)}\n`);
console.log(`Copied Python Lab at ${commit.slice(0, 7)}.`);
