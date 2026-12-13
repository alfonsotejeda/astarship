import { ApiReferenceReact } from "@scalar/api-reference-react";
import "@scalar/api-reference-react/style.css";
import { useEffect, useState } from "react";
import { useTheme } from "@/app/providers/theme/ThemeContext";
import { Button } from "@/components/Button/Button";
import { Skeleton } from "@/components/Skeleton/Skeleton";

// Empty in development: Vite proxies /openapi.json and /api to the local API
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

type SpecState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; spec: Record<string, unknown> };

/**
 * The interactive reference, built by Scalar from the API's own OpenAPI document.
 *
 * The page downloads the document itself so it can say why it waits (Render wakes up) and
 * offer a retry, and so the "try it" requests go to the API rather than to this site.
 */
async function fetchSpec(signal: AbortSignal): Promise<SpecState> {
  try {
    const response = await fetch(`${API_BASE}/openapi.json`, { signal });
    if (!response.ok) return { status: "error" };
    return { status: "ready", spec: await response.json() };
  } catch {
    return { status: "error" };
  }
}

export default function ApiReference() {
  const { theme } = useTheme();
  const [state, setState] = useState<SpecState>({ status: "loading" });
  // Each retry bumps it, which downloads the document again
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void fetchSpec(controller.signal).then(result => {
      if (!controller.signal.aborted) setState(result);
    });
    return () => controller.abort();
  }, [attempt]);

  const retry = () => {
    setState({ status: "loading" });
    setAttempt(current => current + 1);
  };

  if (state.status === "loading") {
    return (
      <div className="docs-api__status" role="status">
        <p>
          Cargando la referencia desde la API. Si la API estaba dormida, tarda alrededor de un
          minuto en despertar.
        </p>
        <Skeleton height={18} width="60%" />
        <Skeleton height={18} width="80%" />
        <Skeleton height={18} width="45%" />
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="docs-api__status" role="alert">
        <p>
          No se pudo leer el documento OpenAPI de {API_BASE || "la API local"}. Comprueba que la
          API está en marcha y vuelve a intentarlo.
        </p>
        <Button icon="route" onClick={retry}>
          Volver a intentar
        </Button>
      </div>
    );
  }

  return (
    <div className="docs-api__reference">
      {/* Scalar reads the theme only when it mounts, so a theme change mounts it again */}
      <ApiReferenceReact
        key={theme}
        configuration={{
          content: state.spec,
          // The paths already start with /api; only the host changes between environments
          servers: [{ url: API_BASE || window.location.origin, description: "API de Astarship" }],
          forceDarkModeState: theme,
          hideDarkModeToggle: true,
          hideClientButton: true,
          telemetry: false,
          showDeveloperTools: "never",
          // Nothing goes to Scalar's services: no telemetry, AI agent or MCP. With no proxyUrl the
          // "try it" requests go straight to the API (checked against a remote server)
          mcp: { disabled: true },
          agent: { disabled: true },
          localization: { locale: "es" },
          documentDownloadType: "json",
          // The clients the team uses: the terminal, the frontend and the backend's tests
          httpClients: ["shell/curl", "js/fetch", "python/requests"],
          defaultHttpClient: { targetKey: "shell", clientKey: "curl" },
        }}
      />
    </div>
  );
}
