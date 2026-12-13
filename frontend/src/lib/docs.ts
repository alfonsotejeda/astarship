/** Helpers of the public documentation page: heading ids, its outline and link kinds. */

export type DocHeading = { id: string; text: string; level: 2 | 3 };

/** Turn a heading into the id its anchor uses: "Cómo se reparte" → "como-se-reparte". */
export function slugify(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

/** Drop the inline markdown a heading may carry, so its text matches what is rendered. */
function plainText(markdown: string): string {
  return markdown
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[*_`]/g, "")
    .trim();
}

/** Return the second and third level headings of a page, skipping fenced code. */
export function outline(markdown: string): DocHeading[] {
  const headings: DocHeading[] = [];
  let inFence = false;

  for (const line of markdown.split("\n")) {
    if (line.startsWith("```")) inFence = !inFence;
    if (inFence) continue;

    const match = /^(#{2,3}) (.+)$/.exec(line);
    if (!match) continue;
    const text = plainText(match[2]);
    headings.push({ id: slugify(text), text, level: match[1].length as 2 | 3 });
  }
  return headings;
}

export type LinkKind = "doc" | "anchor" | "external" | "app";

/** Tell how a link inside the docs should open: in the router, on the page or in a new tab. */
export function linkKind(href: string): LinkKind {
  if (href.startsWith("#")) return "anchor";
  if (/^(https?:|mailto:)/.test(href)) return "external";
  if (href === "/docs" || href.startsWith("/docs/") || href.startsWith("/docs#")) return "doc";
  return "app";
}
