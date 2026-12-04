import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, request, requestBackend, setToken } from "./client";

function respond(body: unknown, status = 200, statusText = "") {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    statusText,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  setToken(null);
});

afterEach(() => {
  setToken(null);
});

describe("request", () => {
  it("hace una petición GET a /api y devuelve el JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond([{ id: 1 }]));
    vi.stubGlobal("fetch", fetchMock);

    await expect(request<{ id: number }[]>("/things")).resolves.toEqual([{ id: 1 }]);

    expect(fetchMock).toHaveBeenCalledWith("/api/things", {
      method: "GET",
      headers: { "Content-Type": "application/json" },
      body: undefined,
    });
  });

  it("añade el token de autorización cuando hay sesión", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    setToken("abc123");

    await request("/me");

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/me",
      expect.objectContaining({
        headers: { "Content-Type": "application/json", Authorization: "Bearer abc123" },
      }),
    );
  });

  it("serializa el cuerpo en POST", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond({ id: 9 }, 201));
    vi.stubGlobal("fetch", fetchMock);

    await request("/things", "POST", { name: "Museo" });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/things",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ name: "Museo" }),
      }),
    );
  });

  it("no intenta leer el cuerpo en una respuesta 204", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(request("/things/1", "DELETE")).resolves.toBeUndefined();
  });

  it("lanza ApiError con el detalle de la API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(respond({ detail: "El paquete ya está reservado" }, 409, "Conflict")),
    );

    await expect(request("/packages/1/bookings", "POST", {})).rejects.toMatchObject({
      name: "Error",
      status: 409,
      message: "El paquete ya está reservado",
    });
  });

  it("junta los mensajes de validación de FastAPI", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        respond(
          {
            detail: [
              { loc: ["body", "name"], msg: "Field required" },
              { loc: ["body", "start"], msg: "Invalid date" },
            ],
          },
          422,
          "Unprocessable Entity",
        ),
      ),
    );

    await expect(request("/things", "POST", {})).rejects.toThrow("Field required. Invalid date");
  });

  it("usa el statusText cuando la respuesta de error no trae detalle", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond({}, 500, "Internal Server Error")));

    const error = await request("/boom").catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 500, message: "Internal Server Error" });
  });
});

describe("request con mocks activos", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("VITE_USE_MOCKS", "true");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("delega en el router de mocks en vez de llamar a fetch", async () => {
    const mockRequest = vi.fn().mockResolvedValue({ mocked: true });
    vi.doMock("@/mocks/router", () => ({ mockRequest }));
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const client = await import("./client");
    client.setToken("token-1");

    await expect(client.request("/things", "GET")).resolves.toEqual({ mocked: true });
    expect(mockRequest).toHaveBeenCalledWith("/things", "GET", undefined, "token-1");
    expect(fetchMock).not.toHaveBeenCalled();

    vi.doUnmock("@/mocks/router");
  });
});

describe("requestBackend", () => {
  it("siempre llama al backend aunque los mocks estén activos", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    const fetchMock = vi.fn().mockResolvedValue(respond({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(requestBackend("/auth/login", "POST", { email: "a@b.c" })).resolves.toEqual({ ok: true });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/login",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ email: "a@b.c" }) }),
    );
  });
});
