import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Activity } from "@/lib/api/activities";
import { useAlternatives } from "@/lib/api/attractions";
import type { AttractionAlternative, AttractionRoute } from "@/lib/api/attractions";
import { AlternativesDialog } from "./AlternativesDialog";

vi.mock("@/lib/api/attractions", () => ({ useAlternatives: vi.fn() }));

const taxi: AttractionRoute = {
  minutes: 10,
  cost: 3.95,
  meters: 1300,
  legs: [{ attraction_id: 3, name: "Galería B", meters: 1300, minutes: 10, cost: 3.95, mode: "taxi" }],
};

const walking: AttractionRoute = {
  minutes: 22,
  cost: 0,
  meters: 1300,
  legs: [
    { attraction_id: 2, name: "Plaza de Armas", meters: 1100, minutes: 19, cost: 0, mode: "walk" },
    { attraction_id: 3, name: "Galería B", meters: 200, minutes: 3, cost: 0, mode: "walk" },
  ],
};

// 10 min by taxi + 90 = 100 min; 22 on foot + 90 = 112 min
const concert: AttractionAlternative = {
  activity: { id: 9, name: "Concierto", attraction_name: "Galería B", duration: 90 } as Activity,
  quickest: taxi,
  cheapest: walking,
};

function showDialog(initialMinutes: number, onShowRoute?: (route: AttractionRoute, label: string) => void) {
  render(
    <AlternativesDialog
      attractionId={1}
      attractionName="Museo"
      activity={{ id: 4, name: "Visita al Museo" }}
      initialMinutes={initialMinutes}
      onShowRoute={onShowRoute}
      onClose={() => {}}
    />,
  );
}

describe("AlternativesDialog", () => {
  beforeEach(() => {
    vi.mocked(useAlternatives).mockReturnValue({ data: [concert], isPending: false, isError: false } as ReturnType<
      typeof useAlternatives
    >);
  });

  it("proposes the quickest at once, saying it fits in the time there is", () => {
    showDialog(150);

    const quickest = screen.getByRole("region", { name: "La más rápida: Concierto" });
    expect(within(quickest).getByText(/^Entra: con el viaje, termina en 1 h 40 min/)).toBeTruthy();
    expect(screen.queryByText(/Ninguna entra/)).toBeNull();
  });

  it("warns when not even the quickest fits, and still proposes it", () => {
    showDialog(60);

    expect(screen.getByText("Ninguna entra en 1 h")).toBeTruthy();
    const quickest = screen.getByRole("region", { name: "La más rápida: Concierto" });
    expect(within(quickest).getByText(/^No entra: con el viaje necesita 1 h 40 min/)).toBeTruthy();
  });

  it("follows the minutes as they are typed, with no new search", async () => {
    showDialog(60);

    const field = screen.getByLabelText("Tiempo disponible");
    await userEvent.clear(field);
    await userEvent.type(field, "120");

    expect(screen.queryByText(/Ninguna entra/)).toBeNull();
    expect(vi.mocked(useAlternatives).mock.calls.every(call => call[1] === 4 && call.length === 3)).toBe(true);
  });

  it("hands the chosen way to the map, naming the alternative", async () => {
    const onShowRoute = vi.fn();
    showDialog(150, onShowRoute);

    const cheapest = screen.getByRole("region", { name: "La más barata: Concierto" });
    await userEvent.click(within(cheapest).getByRole("button", { name: "Ver en el mapa" }));

    expect(onShowRoute).toHaveBeenCalledWith(walking, "«Concierto», la más barata");
  });

  it("offers no map without somewhere to draw it", () => {
    showDialog(150);

    expect(screen.queryByRole("button", { name: "Ver en el mapa" })).toBeNull();
  });
});
