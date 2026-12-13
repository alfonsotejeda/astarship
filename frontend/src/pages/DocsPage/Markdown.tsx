import { Children, isValidElement, useState } from "react";
import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import { Link } from "react-router";
import remarkGfm from "remark-gfm";
import { Icon } from "@/components/Icon/Icon";
import { linkKind, slugify } from "@/lib/docs";
import aggregation from "./assets/agg.png";
import entities from "./assets/ent.png";
import relations from "./assets/rel.png";
import { LayersDiagram } from "./widgets/LayersDiagram";
import { QuotaWidget } from "./widgets/QuotaWidget";
import { TariffWidget } from "./widgets/TariffWidget";

/** Images are named in the markdown and bundled from here, so they follow the app's base path */
const IMAGES: Record<string, string> = { entities, relations, aggregation };

/** A fenced block with one of these languages renders a live widget instead of code */
const WIDGETS: Record<string, () => ReactNode> = {
  "widget-quota": () => <QuotaWidget />,
  "widget-tariff": () => <TariffWidget />,
  "widget-layers": () => <LayersDiagram />,
};

/** The text inside rendered children, to build a heading's id the same way as the outline */
function textOf(children: ReactNode): string {
  return Children.toArray(children)
    .map(child => {
      if (typeof child === "string" || typeof child === "number") return String(child);
      if (isValidElement<{ children?: ReactNode }>(child)) return textOf(child.props.children);
      return "";
    })
    .join("");
}

function CodeBlock({ code, language }: { code: string; language?: string }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="docs-code">
      <div className="docs-code__bar">
        <span>{language ?? "texto"}</span>
        <button type="button" className="docs-code__copy" onClick={copy}>
          <Icon name={copied ? "check" : "copy"} size={14} />
          {copied ? "Copiado" : "Copiar"}
        </button>
      </div>
      <pre>
        <code>{code}</code>
      </pre>
    </div>
  );
}

const components: Components = {
  h2: ({ children }) => <h2 id={slugify(textOf(children))}>{children}</h2>,
  h3: ({ children }) => <h3 id={slugify(textOf(children))}>{children}</h3>,
  a: ({ href = "", children }) => {
    const kind = linkKind(href);
    if (kind === "doc") return <Link to={href}>{children}</Link>;
    if (kind === "external") {
      return (
        <a href={href} target="_blank" rel="noreferrer">
          {children}
        </a>
      );
    }
    return <a href={href}>{children}</a>;
  },
  // Every quote is a note in these pages: something to keep in mind, set apart from the text
  blockquote: ({ children }) => (
    <aside className="docs-note">
      <Icon name="info" size={18} />
      <div>{children}</div>
    </aside>
  ),
  table: ({ children }) => (
    <div className="docs-table">
      <table>{children}</table>
    </div>
  ),
  img: ({ src, alt }) => {
    const url = typeof src === "string" ? (IMAGES[src] ?? src) : undefined;
    return (
      <a className="docs-figure" href={url} target="_blank" rel="noreferrer">
        <img src={url} alt={alt ?? ""} loading="lazy" />
      </a>
    );
  },
  // The block itself is drawn by `code`, which knows its language
  pre: ({ children }) => <>{children}</>,
  code: ({ className, children }) => {
    const language = /language-([\w-]+)/.exec(className ?? "")?.[1];
    const code = String(children).replace(/\n$/, "");
    if (language && WIDGETS[language]) return WIDGETS[language]();
    if (language || code.includes("\n")) return <CodeBlock code={code} language={language} />;
    return <code>{children}</code>;
  },
};

export function Markdown({ content }: { content: string }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
      {content}
    </ReactMarkdown>
  );
}
