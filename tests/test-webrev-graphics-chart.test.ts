import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const assets = import.meta.dir + "/../plugins/annotate-document/scripts/graphics/";
const script = readFileSync(assets + "chart.js", "utf8");
const css = readFileSync(assets + "chart.css", "utf8");

class Shape {
  attrs: Record<string, string> = {};
  children: Shape[] = [];
  textContent = "";
  constructor(readonly tag: string) {}
  setAttribute(key: string, value: string) {
    this.attrs[key] = value;
  }
  appendChild(child: Shape) {
    this.children.push(child);
  }
}

const { parseChart, renderChart } = new Function("document", script + "\nreturn {parseChart, renderChart}")({
  createElementNS(ns: string, tag: string) {
    expect(ns).toBe("http://www.w3.org/2000/svg");
    return new Shape(tag);
  },
});
const chart = {
  form: "bars",
  title: "Delay",
  unit: "ms",
  rows: [
    ["East, ①", 10],
    ["西", 30],
  ],
};
const render = (overrides = {}): Shape => renderChart(JSON.stringify({ ...chart, ...overrides }));

test("assets can be inlined and values stay in text nodes", () => {
  expect(script + css).not.toMatch(/<\/(script|style)/i);
  const literal = '<img src=x onerror="x">';
  const svg = render({ title: literal });
  expect(svg.attrs.role).toBe("img");
  expect(svg.attrs["aria-label"]).toBe(literal + "; East, ①: 10 ms; 西: 30 ms");
  expect(svg.attrs.viewBox).toBe("0 0 " + svg.attrs.width + " " + svg.attrs.height);
  expect(svg.children[0].textContent).toBe(literal);
  expect(svg.children.every((n) => n.attrs.class.startsWith("wc-"))).toBe(true);
});

test("bar lengths share a zero baseline, including negative values", () => {
  const svg = render({
    rows: [
      ["A", -1],
      ["B", 3],
    ],
  });
  const [a, b] = svg.children.filter(
    (n) => n.attrs.class === "wc-negative" || n.attrs.class === "wc-positive",
  );
  expect(+a.attrs.x + +a.attrs.width).toBe(+b.attrs.x);
  expect(+b.attrs.width).toBe(3 * +a.attrs.width);
});

test("columns and line preserve input order and shares show exact values", () => {
  const columns = render({ form: "columns" }).children.filter((n) => n.tag === "rect");
  expect(+columns[1].attrs.height).toBeCloseTo(3 * +columns[0].attrs.height);
  const line = render({ form: "line" }).children;
  const points = line.filter((n) => n.tag === "circle").map((n) => n.attrs.cx + "," + n.attrs.cy);
  expect(points.length).toBe(2);
  expect(line.find((n) => n.tag === "polyline")?.attrs.points).toBe(points.join(" "));
  const shares = render({ form: "share" })
    .children.map((n) => n.textContent)
    .join(" ");
  expect(shares).toContain("10 ms  (25.0%)");
  expect(shares).toContain("30 ms  (75.0%)");
});

test("short labels sit under the marks, long labels have a numbered key", () => {
  for (const form of ["line", "columns"]) {
    const direct = render({ form }).children.filter((n) => n.tag === "text");
    expect(direct.map((n) => n.textContent)).toEqual(["Delay", "10 ms", "East, ①", "30 ms", "西"]);
    expect(+direct[1].attrs.y).toBeLessThan(+direct[2].attrs.y);
    const dense = render({ form, rows: Array(12).fill(["東京駅の改札口", 12]) });
    expect(dense.children.some((n) => n.textContent === "12. 東京駅の改札口   12 ms")).toBe(true);
    expect(dense.children.some((n) => n.attrs.class === "wc-value")).toBe(false);
  }
});

test("a percentage already expressed as a share appears once", () => {
  const shares = render({
    form: "share",
    unit: "%",
    rows: [
      ["card", 70],
      ["wallet", 30],
    ],
  });
  expect(shares.children.filter((n) => n.tag === "text").map((n) => n.textContent)).toEqual([
    "Delay",
    "card   70 %",
    "wallet   30 %",
  ]);
});

test("finite extremes and all-zero series keep geometry finite", () => {
  const max = Number.MAX_VALUE;
  for (const form of ["bars", "line", "columns", "share"]) {
    for (const rows of [
      [
        ["A", max],
        ["B", form === "share" ? max : -max],
      ],
      [["A", 0]],
    ]) {
      if (form === "share" && rows.length === 1) continue;
      expect(JSON.stringify(render({ form, rows }))).not.toMatch(/NaN|Infinity/);
    }
  }
});

test("invalid charts fail with one line of text", () => {
  for (const override of [
    { form: "pie" },
    { rows: [] },
    { extra: true },
    { title: " " },
    { unit: 1 },
    { rows: [["a", "1"]] },
    { rows: [["a", null]] },
    { rows: [["", 1]] },
    { rows: [["a", 1, 2]] },
    { rows: Array(201).fill(["a", 1]) },
    { form: "share", rows: [["a", 0]] },
    {
      form: "share",
      rows: [
        ["a", -1],
        ["b", 3],
      ],
    },
  ]) {
    expect(() => render(override)).toThrow(/^[^\r\n]+$/);
  }
  for (const invalid of ["{\n?", "null", JSON.stringify(chart).replace("10", "1e999")]) {
    expect(() => parseChart(invalid)).toThrow(/^[^\r\n]+$/);
  }
});

test("caps count rows and UTF-8 bytes", () => {
  const input = JSON.stringify({ ...chart, rows: Array(200).fill(["西", 1]) });
  const padded = input + " ".repeat(65536 - new TextEncoder().encode(input).length);
  expect(parseChart(padded).rows.length).toBe(200);
  expect(() => parseChart(padded + " ")).toThrow("64 KiB");
});
