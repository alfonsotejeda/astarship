import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useBookPackage } from "@/lib/api/bookings";
import type { CatalogPackageDetail } from "@/lib/api/catalog";
import { BookingDialog } from "./BookingDialog";

vi.mock("@/lib/api/bookings", () => ({ useBookPackage: vi.fn() }));

const pkg: CatalogPackageDetail = {
  id: 3,
  name: "Andes",
  destination: "Perú",
  categories: [{ id: 1, name: "Aventura" }],
  itinerary_count: 2,
  min_days: 1,
  max_days: 3,
  attraction_count: 4,
  rating: 4.5,
  itineraries: [
    {
      id: 12,
      guide_name: "Gil",
      activity_count: 2,
      effort: { low: 1, medium: 0, high: 1 },
      rating: 4.2,
      days: [],
    },
    {
      id: 13,
      guide_name: "Ana",
      activity_count: 4,
      effort: { low: 2, medium: 1, high: 1 },
      rating: null,
      days: [],
    },
  ],
  attractions: [],
};

type BookMutation = ReturnType<typeof useBookPackage>;

type MutationOverrides = {
  mutate?: BookMutation["mutate"];
  isPending?: boolean;
  isError?: boolean;
  error?: Error | null;
};

function mutation(overrides: MutationOverrides = {}): BookMutation {
  return {
    mutate: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
    ...overrides,
  } as unknown as BookMutation;
}

function tomorrow() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 10);
}

function renderDialog(overrides: Partial<Parameters<typeof BookingDialog>[0]> = {}) {
  const onBooked = vi.fn();
  const onClose = vi.fn();

  render(<BookingDialog pkg={pkg} initialItineraryId={null} onBooked={onBooked} onClose={onClose} {...overrides} />);

  return { onBooked, onClose };
}

describe("BookingDialog", () => {
  beforeEach(() => {
    vi.mocked(useBookPackage).mockReturnValue(mutation());
  });

  it("muestra el paquete y usa el itinerario inicial como preferencia", () => {
    renderDialog({ initialItineraryId: 12 });

    expect(screen.getByRole("heading", { name: "Elegir «Andes»" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: /Itinerario preferido/ })).toHaveValue("12");
    expect(screen.getByRole("option", { name: /IT-0012/ })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /Sin preferencia/ })).toBeInTheDocument();
  });

  it("no envía la reserva sin fecha y muestra el error de validación", async () => {
    const user = userEvent.setup();
    const book = mutation();
    vi.mocked(useBookPackage).mockReturnValue(book);
    renderDialog();

    await user.click(screen.getByRole("button", { name: "Seleccionar paquete" }));

    expect(book.mutate).not.toHaveBeenCalled();
    expect(screen.getByText("Elige una fecha a partir de hoy.")).toBeInTheDocument();
    expect(screen.getByLabelText(/¿Cuándo quieres empezar\?/)).toHaveAttribute("aria-invalid", "true");
  });

  it("rechaza una fecha anterior a hoy", async () => {
    const user = userEvent.setup();
    const book = mutation();
    vi.mocked(useBookPackage).mockReturnValue(book);
    renderDialog();

    fireEvent.change(screen.getByLabelText(/¿Cuándo quieres empezar\?/), { target: { value: "2020-01-01" } });
    await user.click(screen.getByRole("button", { name: "Seleccionar paquete" }));

    expect(book.mutate).not.toHaveBeenCalled();
    expect(screen.getByText("Elige una fecha a partir de hoy.")).toBeInTheDocument();
  });

  it("envía la fecha, la preferencia y avisa al terminar", async () => {
    const user = userEvent.setup();
    const book = mutation();
    vi.mocked(useBookPackage).mockReturnValue(book);
    const { onBooked } = renderDialog({ initialItineraryId: 12 });

    const date = tomorrow();
    fireEvent.change(screen.getByLabelText(/¿Cuándo quieres empezar\?/), { target: { value: date } });
    await user.click(screen.getByRole("button", { name: "Seleccionar paquete" }));

    expect(book.mutate).toHaveBeenCalledWith(
      { packageId: 3, requested_start_date: date, preferred_itinerary_id: 12 },
      { onSuccess: onBooked },
    );
  });

  it("envía null como preferencia cuando no se elige itinerario", async () => {
    const user = userEvent.setup();
    const book = mutation();
    vi.mocked(useBookPackage).mockReturnValue(book);
    renderDialog();

    fireEvent.change(screen.getByLabelText(/¿Cuándo quieres empezar\?/), { target: { value: tomorrow() } });
    await user.click(screen.getByRole("button", { name: "Seleccionar paquete" }));

    expect(book.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ packageId: 3, preferred_itinerary_id: null }),
      expect.any(Object),
    );
  });

  it("muestra el error de la API y deshabilita el botón mientras envía", () => {
    vi.mocked(useBookPackage).mockReturnValue(
      mutation({
        isPending: true,
        isError: true,
        error: new Error("El paquete ya está reservado"),
      }),
    );

    renderDialog();

    expect(screen.getByRole("alert")).toHaveTextContent("No se pudo pedir el paquete");
    expect(screen.getByText("El paquete ya está reservado")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enviando…" })).toBeDisabled();
  });

  it("cierra al pulsar Cancelar", async () => {
    const user = userEvent.setup();
    const { onClose } = renderDialog();

    await user.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
