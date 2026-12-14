import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { Link, NavLink, useLocation, useNavigate, useParams } from "react-router";
import { useTheme } from "@/app/providers/theme/ThemeContext";
import { Button } from "@/components/Button/Button";
import { Icon } from "@/components/Icon/Icon";
import { Skeleton } from "@/components/Skeleton/Skeleton";
import { outline } from "@/lib/docs";
import type { DocHeading } from "@/lib/docs";
import { Markdown } from "./Markdown";
import { DOC_PAGES, docPath } from "./pages";
import type { DocPage } from "./pages";
import "./DocsPage.css";

// Scalar is heavy and only the API page needs it
const ApiReference = lazy(() => import("./ApiReference"));

/** The heading closest to the top of the screen, to mark it in the outline */
function useActiveHeading(headings: DocHeading[]): string | null {
  const [active, setActive] = useState<string | null>(null);

  useEffect(() => {
    const elements = headings
      .map(heading => document.getElementById(heading.id))
      .filter((element): element is HTMLElement => element !== null);
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      entries => {
        const visible = entries.filter(entry => entry.isIntersecting);
        if (visible.length > 0) setActive(visible[0].target.id);
      },
      { rootMargin: "-80px 0px -70% 0px" },
    );
    elements.forEach(element => observer.observe(element));
    return () => observer.disconnect();
  }, [headings]);

  return active;
}

function RouteNav({ current }: { current: DocPage | undefined }) {
  const currentIndex = current ? DOC_PAGES.indexOf(current) : 0;
  // How far along the route the reader is, from 0 at the first stop to 1 at the last
  const progress = currentIndex / (DOC_PAGES.length - 1);

  return (
    <ol className="docs-route__stops" style={{ "--progress": progress } as CSSProperties}>
      {DOC_PAGES.map((page, index) => {
        const place = index === 0 ? "origin" : index === DOC_PAGES.length - 1 ? "destination" : "stop";
        const passed = index < currentIndex ? " docs-route__stop--passed" : "";
        return (
          <li key={page.slug} className={`docs-route__stop docs-route__stop--${place}${passed}`}>
            <NavLink
              to={docPath(page)}
              end
              className="docs-route__link"
              aria-current={page === current ? "page" : undefined}
            >
              <span className="docs-route__dot" aria-hidden="true" />
              <span className="docs-route__text">
                <span className="docs-route__title">{page.title}</span>
                <span className="docs-route__summary">{page.summary}</span>
              </span>
            </NavLink>
          </li>
        );
      })}
    </ol>
  );
}

function Outline({ headings }: { headings: DocHeading[] }) {
  const active = useActiveHeading(headings);
  return (
    <nav className="docs-toc" aria-label="En esta página">
      <p className="docs-toc__title">En esta página</p>
      <ul>
        {headings.map(heading => (
          <li key={heading.id} className={heading.level === 3 ? "docs-toc__sub" : undefined}>
            <a href={`#${heading.id}`} aria-current={heading.id === active ? "location" : undefined}>
              {heading.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function NextStops({ index }: { index: number }) {
  const previous = DOC_PAGES[index - 1];
  const next = DOC_PAGES[index + 1];
  return (
    <nav className="docs-next" aria-label="Otras páginas">
      {previous ? (
        <Link to={docPath(previous)} className="docs-next__link docs-next__link--previous">
          <span className="docs-next__hint">Anterior</span>
          <span className="docs-next__title">{previous.title}</span>
        </Link>
      ) : (
        <span />
      )}
      {next && (
        <Link to={docPath(next)} className="docs-next__link docs-next__link--next">
          <span className="docs-next__hint">Siguiente parada</span>
          <span className="docs-next__title">{next.title}</span>
          <span className="docs-next__summary">{next.summary}</span>
        </Link>
      )}
    </nav>
  );
}

function ApiPage() {
  return (
    <>
      <div className="docs-prose">
        <h1>Referencia de la API</h1>
        <p>
          Esta referencia se genera en vivo a partir del documento OpenAPI que publica la propia
          API, así que siempre coincide con el código desplegado. Cada endpoint muestra sus
          parámetros, el cuerpo que espera y sus respuestas.
        </p>
        <p>
          El botón <strong>Probar</strong> de cada endpoint envía una petición real a la API. Los
          endpoints protegidos piden un token: inicia sesión con <code>POST /api/auth/login</code>,
          copia el <code>access_token</code> de la respuesta, elige <strong>HTTPBearer</strong> en
          el apartado de autenticación y pégalo ahí.
        </p>
        <p>
          En producción trabaja con datos reales: limítate a iniciar sesión y a hacer consultas{" "}
          <code>GET</code>, que no cambian nada.
        </p>
      </div>
      <Suspense fallback={<Skeleton height={240} />}>
        <ApiReference />
      </Suspense>
    </>
  );
}

export function DocsPage() {
  const { page: slug = "" } = useParams();
  const { hash } = useLocation();
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  // The open menu belongs to one page: following a link closes it
  const [menuFor, setMenuFor] = useState<string | null>(null);
  const menuOpen = menuFor === slug;

  const index = DOC_PAGES.findIndex(page => page.slug === slug);
  const page = DOC_PAGES[index] as DocPage | undefined;
  const headings = useMemo(() => (page?.content ? outline(page.content) : []), [page]);
  const isApi = page?.slug === "api";

  useEffect(() => {
    document.title = page ? `${page.slug ? page.title : "Documentación"} · Astarship` : "Astarship";
  }, [page]);

  // A new page starts at the top, or at the heading its link points to. On the API page
  // the hash belongs to Scalar, which scrolls to it itself.
  useEffect(() => {
    if (isApi) return;
    const target = hash ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [slug, hash, isApi]);

  return (
    <div className="docs">
      <header className="docs-top">
        <Link to="/docs" className="docs-top__brand">
          <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" width={28} height={28} />
          <span className="docs-top__name">Astarship</span>
          <span className="docs-top__section">Documentación</span>
        </Link>
        <div className="docs-top__actions">
          <Button
            variant="ghost"
            size="sm"
            icon={theme === "light" ? "moon" : "sun"}
            aria-label={theme === "light" ? "Usar tema oscuro" : "Usar tema claro"}
            onClick={toggleTheme}
          />
          <Button variant="primary" size="sm" onClick={() => navigate("/")}>
            Abrir la app
          </Button>
        </div>
      </header>

      <div className={`docs-body${isApi ? " docs-body--wide" : ""}${headings.length > 0 ? " docs-body--toc" : ""}`}>
        <aside className="docs-route" data-open={menuOpen || undefined}>
          <button
            type="button"
            className="docs-route__toggle"
            aria-expanded={menuOpen}
            aria-controls="docs-route-stops"
            onClick={() => setMenuFor(menuOpen ? null : slug)}
          >
            <Icon name="route" />
            <span>{page ? page.title : "Secciones"}</span>
            <Icon name="chevron-down" />
          </button>
          <nav id="docs-route-stops" className="docs-route__nav" aria-label="Secciones de la documentación">
            <RouteNav current={page} />
          </nav>
        </aside>

        <main className="docs-main">
          {page === undefined ? (
            <div className="docs-prose">
              <h1>Esta página no existe</h1>
              <p>
                Puede que el enlace sea de una versión anterior. Empieza por la{" "}
                <Link to="/docs">primera parada</Link> o elige una sección del recorrido.
              </p>
            </div>
          ) : isApi ? (
            <ApiPage />
          ) : (
            <article className="docs-prose">
              <Markdown content={page.content ?? ""} />
            </article>
          )}
          {page !== undefined && <NextStops index={index} />}
        </main>

        {headings.length > 0 && <Outline headings={headings} />}
      </div>
    </div>
  );
}
