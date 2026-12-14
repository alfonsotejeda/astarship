/** Where each part runs and how they talk, drawn as one route from the browser to the data */

const STEPS = [
  { name: "Navegador", detail: "Cualquier dispositivo", place: "origin" },
  { name: "Frontend", detail: "React y TypeScript, en Vercel", place: "stop" },
  { name: "API", detail: "FastAPI, en Render", place: "stop", extra: "Red de atracciones en memoria" },
  { name: "Base de datos", detail: "PostgreSQL, en Neon", place: "destination" },
] as const;

const LINKS = ["HTTPS", "REST con JWT", "SQLAlchemy"];

export function LayersDiagram() {
  return (
    <figure className="docs-layers">
      <ol className="docs-layers__steps">
        {STEPS.map((step, index) => (
          <li key={step.name} className={`docs-layers__step docs-layers__step--${step.place}`}>
            <span className="docs-layers__dot" aria-hidden="true" />
            <span className="docs-layers__name">{step.name}</span>
            <span className="docs-layers__detail">{step.detail}</span>
            {"extra" in step && <span className="docs-layers__extra">{step.extra}</span>}
            {index < LINKS.length && <span className="docs-layers__link">{LINKS[index]}</span>}
          </li>
        ))}
      </ol>
      <figcaption className="sr-only">
        El navegador habla con el frontend por HTTPS, el frontend con la API por REST con JWT y la
        API con la base de datos mediante SQLAlchemy. La red de atracciones vive en la memoria de la API.
      </figcaption>
    </figure>
  );
}
