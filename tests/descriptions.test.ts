// Every description a session lists at start is paid for in every session, so each stays at 300 characters or fewer.
import { expect, test } from "bun:test";
import { join } from "node:path";

const ROOT = join(import.meta.dir, "..");
const LIMIT = 300;
const PATTERNS = ["plugins/*/skills/*/SKILL.md", "plugins/*/commands/*.md", "plugins/*/agents/*.md"];

type Frontmatter = { description?: string; when_to_use?: string };

const files = PATTERNS.flatMap(pattern => [...new Bun.Glob(pattern).scanSync(ROOT)]).sort();

async function listedText(file: string): Promise<string> {
  const match = (await Bun.file(join(ROOT, file)).text()).match(/^---\n([\s\S]*?)\n---\n/);
  if (!match) return "";
  const { description, when_to_use } = Bun.YAML.parse(match[1]) as Frontmatter;
  return [description, when_to_use].filter(Boolean).join(" ").trim();
}

test("the scan finds the shipped skills, commands and agents", () => {
  expect(files.length).toBeGreaterThan(40);
});

test.each(files)("%s has a description of at most 300 characters", async file => {
  const length = [...(await listedText(file))].length;
  expect(length).toBeGreaterThan(0);
  expect(length).toBeLessThanOrEqual(LIMIT);
});

test("peer-chat keeps its trigger and both exclusions", async () => {
  const text = await listedText("plugins/peer-chat/skills/peer-chat/SKILL.md");
  for (const part of ["Chat from ", "Not for a one-shot task", "read-only second opinion"]) expect(text).toContain(part);
});
