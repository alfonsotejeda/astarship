import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { RouteTimeline } from "./RouteTimeline";
import type { RouteStop } from "./RouteTimeline";

const stops: RouteStop[] = [
  {
    id: "museo",
    time: "09:00",
    name: "Museo",
    place: "Centro",
    type: "visita",
    effort: "low",
    duration: "1 h 30 min",
  },
  {
    id: "parque",
    time: "11:30",
    name: "Parque",
    effort: "high",
    status: "realizada",
    rating: 4,
  },
  {
    id: "mirador",
    time: "13:00",
    name: "Mirador",
    effort: "medium",
    status: "pendiente",
  },
];

describe("RouteTimeline", () => {
  it("muestra las paradas y el esfuerzo acumulado", () => {
    render(<RouteTimeline stops={stops} />);

    expect(screen.getByRole("list", { name: "Orden de recorrido" })).toBeInTheDocument();
    expect(screen.getByText("Museo")).toBeInTheDocument();
    expect(screen.getByText("Parque")).toBeInTheDocument();
    expect(screen.getByText("Mirador")).toBeInTheDocument();
    expect(screen.getByText("09:00")).toBeInTheDocument();
    expect(screen.getByText("Esfuerzo acumulado: 1 puntos")).toBeInTheDocument();
    expect(screen.getByText("Esfuerzo acumulado: 4 puntos")).toBeInTheDocument();
    expect(screen.getByText("Esfuerzo acumulado: 6 puntos")).toBeInTheDocument();
    expect(screen.getByText("Realizada")).toBeInTheDocument();
  });

  it("solo permite registrar la parada actual y notifica realizada/abandonada", async () => {
    const user = userEvent.setup();
    const onVisit = vi.fn();

    render(<RouteTimeline stops={stops} currentIndex={2} onVisit={onVisit} />);

    expect(screen.getAllByRole("button", { name: "La hice" })).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: "No la hice" })).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "La hice" }));
    expect(onVisit).toHaveBeenCalledWith(stops[2], "realizada");

    await user.click(screen.getByRole("button", { name: "No la hice" }));
    expect(onVisit).toHaveBeenCalledWith(stops[2], "abandonada");
  });

  it("permite valorar una parada realizada", async () => {
    const user = userEvent.setup();
    const onRate = vi.fn();

    render(<RouteTimeline stops={stops} onVisit={vi.fn()} onRate={onRate} />);

    const rating = screen.getByRole("radiogroup", { name: "Valora Parque" });
    await user.click(within(rating).getByRole("radio", { name: "5 de 5" }));

    expect(onRate).toHaveBeenCalledWith(stops[1], 5);
  });

  it("ofrece buscar alternativas a cada parada solo si se pide", async () => {
    const user = userEvent.setup();
    const onUnavailable = vi.fn();

    const { rerender } = render(<RouteTimeline stops={stops} />);
    expect(screen.queryByRole("button", { name: /no se puede hacer/ })).not.toBeInTheDocument();

    rerender(<RouteTimeline stops={stops} onUnavailable={onUnavailable} />);
    expect(screen.getAllByRole("button", { name: /no se puede hacer/ })).toHaveLength(3);

    await user.click(screen.getByRole("button", { name: "Parque no se puede hacer: buscar alternativas" }));
    expect(onUnavailable).toHaveBeenCalledWith(1);
  });

  it("oculta el esfuerzo acumulado cuando se pide", () => {
    render(<RouteTimeline stops={stops} showCumulative={false} />);

    expect(screen.queryByText(/Esfuerzo acumulado/)).not.toBeInTheDocument();
    expect(screen.queryByText("Esfuerzo acum.")).not.toBeInTheDocument();
  });
});
