import alternatives from "./content/alternativas.md?raw";
import architecture from "./content/arquitectura.md?raw";
import model from "./content/modelo-de-datos.md?raw";
import generator from "./content/generador.md?raw";
import home from "./content/inicio.md?raw";
import reports from "./content/reportes.md?raw";
import roles from "./content/roles.md?raw";
import setup from "./content/puesta-en-marcha.md?raw";
import team from "./content/equipo.md?raw";

export type DocPage = {
  /** Last part of the URL; empty for the first page, served at /docs */
  slug: string;
  title: string;
  /** One line under the title in the sidebar and at the foot of the previous page */
  summary: string;
  /** Markdown of the page; the API page has none, it renders the interactive reference */
  content?: string;
};

/** The pages in reading order: the sidebar draws them as stops along one route */
export const DOC_PAGES: DocPage[] = [
  { slug: "", title: "Astarship", summary: "Qué es y cómo recorrer esta guía", content: home },
  { slug: "roles", title: "Roles", summary: "Quién hace qué en la agencia", content: roles },
  { slug: "generador", title: "Generador de itinerarios", summary: "Cómo se eligen y ordenan las actividades", content: generator },
  { slug: "alternativas", title: "Alternativas en ruta", summary: "Dijkstra sobre la red de atracciones", content: alternatives },
  { slug: "modelo-de-datos", title: "Modelo de datos", summary: "Entidades, relaciones y restricciones", content: model },
  { slug: "reportes", title: "Reportes", summary: "Las seis consultas sobre la agencia", content: reports },
  { slug: "arquitectura", title: "Arquitectura y calidad", summary: "Capas, patrones y pruebas", content: architecture },
  { slug: "api", title: "Referencia de la API", summary: "Todos los endpoints, para probarlos aquí mismo" },
  { slug: "puesta-en-marcha", title: "Puesta en marcha", summary: "Levantarlo en local y desplegarlo", content: setup },
  { slug: "equipo", title: "Equipo", summary: "HAVING Fe", content: team },
];

export function docPath(page: DocPage): string {
  return page.slug ? `/docs/${page.slug}` : "/docs";
}
