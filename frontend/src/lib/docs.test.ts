import { describe, expect, it } from "vitest";
import { linkKind, outline, slugify } from "./docs";

describe("slugify", () => {
  it("drops accents, case and punctuation", () => {
    expect(slugify("Cómo se reparte: tipos y categorías")).toBe("como-se-reparte-tipos-y-categorias");
  });

  it("keeps the codes of the requirements readable", () => {
    expect(slugify("RC-6 · Correlación")).toBe("rc-6-correlacion");
  });
});

describe("outline", () => {
  it("lists the second and third level headings with their ids", () => {
    const markdown = "# Título\n\n## Primer paso\n\ntexto\n\n### Un detalle `code`\n";
    expect(outline(markdown)).toEqual([
      { id: "primer-paso", text: "Primer paso", level: 2 },
      { id: "un-detalle-code", text: "Un detalle code", level: 3 },
    ]);
  });

  it("ignores lines inside fenced code", () => {
    const markdown = "## Fuera\n\n```bash\n## dentro\n```\n";
    expect(outline(markdown).map(heading => heading.text)).toEqual(["Fuera"]);
  });

  it("keeps the text of a link in a heading", () => {
    expect(outline("## Ver [RF-33](/docs/alternativas)")[0].text).toBe("Ver RF-33");
  });
});

describe("linkKind", () => {
  it("routes docs links inside the app", () => {
    expect(linkKind("/docs")).toBe("doc");
    expect(linkKind("/docs/api")).toBe("doc");
    expect(linkKind("/docs#roles")).toBe("doc");
  });

  it("tells anchors, external and app links apart", () => {
    expect(linkKind("#como-funciona")).toBe("anchor");
    expect(linkKind("https://github.com")).toBe("external");
    expect(linkKind("/docsify")).toBe("app");
    expect(linkKind("/login")).toBe("app");
  });
});
