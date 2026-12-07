import { describe, expect, it, vi } from "vitest";
import type { ItineraryDay, ItineraryDetail, ItinerarySummary } from "@/lib/api/itineraries";
import { exportPdf } from "@/lib/pdf";
import {
  availableTime,
  BREAK_MINUTES,
  CRITERION_LABEL,
  ITINERARY_STATUS,
  dayLabel,
  exportItinerary,
  guideOptions,
  isBalanced,
  isMine,
  itineraryStatus,
  listStatus,
  matchesSearch,
  maxDayEffort,
  packageOptions,
  proportionText,
  reviewQueue,
  toCriteria,
  toStops,
} from "./itinerary";

vi.mock("@/lib/pdf", () => ({ exportPdf: vi.fn() }));

const day: ItineraryDay = {
  day: 1,
  date: "2026-10-14",
  stops: [
    {
      activity_id: 7,
      order: 1,
      start_time: "09:00:00",
      activity_name: "Museo",
      attraction_id: 4,
      attraction_name: "Centro",
      activity_type_code: "visita",
      effort_level: 1,
      duration_minutes: 90,
    },
    {
      activity_id: 8,
      order: 2,
      start_time: "11:30",
      activity_name: "Parque",
      attraction_id: 6,
      attraction_name: "Bosque",
      activity_type_code: "excursion",
      effort_level: 3,
      duration_minutes: 60,
    },
  ],
};

function summary(overrides: Partial<ItinerarySummary>): ItinerarySummary {
  return {
    id: 1,
    status: "pending",
    assigned: false,
    creation_date: "2026-01-01",
    submitted_date: null,
    package_id: 10,
    package_name: "Andes",
    guide_id: 20,
    guide_name: "Gil",
    is_mine: false,
    review: null,
    days: 1,
    activity_count: 2,
    effort: { low: 1, medium: 0, high: 1 },
    proportion_types: [],
    criteria_met: 1,
    criteria_total: 1,
    ...overrides,
  };
}

function detail(overrides: Partial<ItineraryDetail> = {}): ItineraryDetail {
  return {
    id: 12,
    status: "approved",
    assigned: false,
    creation_date: "2026-10-01",
    submitted_date: "2026-10-02T10:00:00",
    activity_count: 2,
    package_id: 10,
    package_name: "Andes",
    package_categories: [],
    guide_id: 20,
    guide_name: "Gil",
    is_mine: false,
    review: null,
    replaces_id: null,
    proportion_types: [],
    avoid_late_high_effort: false,
    days: [day],
    criteria: [],
    discarded: [],
    history: [],
    ...overrides,
  };
}

describe("lib/itinerary", () => {
  it("traduce estados y proporciones", () => {
    expect(itineraryStatus({ status: "approved", assigned: false })).toBe("aprobado");
    expect(itineraryStatus({ status: "approved", assigned: true })).toBe("asignado");
    expect(ITINERARY_STATUS.rejected).toBe("rechazado");
    expect(
      proportionText([
        { activity_type_code: "visita", value: 40 },
        { activity_type_code: "excursion", value: 60 },
      ]),
    ).toBe("40 / 60 %");
  });

  it("etiqueta los criterios de generación", () => {
    expect(CRITERION_LABEL.activity_count).toBe("Total de actividades");
    expect(toCriteria([{ key: "activity_count", target: "10", actual: "8", ok: false }])).toEqual([
      { key: "activity_count", target: "10", actual: "8", ok: false, label: "Total de actividades" },
    ]);
  });

  it("convierte un día de la API en paradas de la línea de tiempo", () => {
    expect(toStops(day)).toEqual([
      {
        id: 7,
        time: "09:00",
        name: "Museo",
        place: "Centro",
        placeTo: "/attractions/4",
        type: "visita",
        effort: "low",
        duration: "1 h 30 min",
      },
      {
        id: 8,
        time: "11:30",
        name: "Parque",
        place: "Bosque",
        placeTo: "/attractions/6",
        type: "excursion",
        effort: "high",
        duration: "1 h",
      },
    ]);
  });

  it("calcula el tiempo que tiene el grupo cuando una parada no se puede hacer", () => {
    // Museo at 09:00, Parque at 11:30: 150 min, less the break
    expect(availableTime(day, 0)).toEqual({
      minutes: 150 - BREAK_MINUTES,
      reason: "Hasta «Parque» a las 11:30, menos 30 min de descanso.",
    });
    // The last one of the day has no next start to keep: as long as the activity itself
    expect(availableTime(day, 1)).toEqual({
      minutes: 60,
      reason: "Lo que dura la actividad: es la última del día.",
    });
    // Stops closer than the break still leave a valid window for the API
    const tight = { ...day, stops: [day.stops[0], { ...day.stops[1], start_time: "09:15:00" }] };
    expect(availableTime(tight, 0).minutes).toBe(1);
  });

  it("formatea el día y calcula el esfuerzo máximo", () => {
    expect(dayLabel(day)).toBe("Día 1 · 14 oct");
    // The days of an itinerary are a plan: they have a number and no date
    expect(dayLabel({ day: 2, stops: [] })).toBe("Día 2");
    expect(
      maxDayEffort([
        day,
        {
          day: 2,
          date: "2026-10-15",
          stops: [{ ...day.stops[1], activity_id: 9 }],
        },
      ]),
    ).toBe(4);
  });

  it("deriva el estado de una lista y si cumple los criterios", () => {
    expect(listStatus(summary({ status: "validated" }))).toBe("validated");
    expect(listStatus(summary({ status: "approved", assigned: true }))).toBe("assigned");
    expect(isBalanced(summary({ criteria_met: 3, criteria_total: 3 }))).toBe(true);
    expect(isBalanced(summary({ criteria_met: 2, criteria_total: 3 }))).toBe(false);
    // Unknown until the API checks the criteria: not balanced, not "0 of 0"
    expect(isBalanced(summary({ criteria_met: undefined, criteria_total: undefined }))).toBe(false);
  });

  it("sabe si un itinerario es tuyo aunque la API no lo diga", () => {
    expect(isMine(summary({ guide_id: 20, is_mine: undefined }), 20)).toBe(true);
    expect(isMine(summary({ guide_id: 20, is_mine: undefined }), 21)).toBe(false);
    // When the API does say it, it has the last word
    expect(isMine(summary({ guide_id: 20, is_mine: false }), 20)).toBe(false);
  });

  it("no inventa nombres ni coincidencias cuando la API no los trae", () => {
    const item = summary({ id: 1, package_id: 12, package_name: undefined, guide_id: 22, guide_name: undefined });

    expect(packageOptions([item], "Todos")[1]).toEqual({ value: "12", label: "Paquete 12" });
    expect(guideOptions([item])[1]).toEqual({ value: "22", label: "Guía 22" });
    expect(matchesSearch(item, "undefined")).toBe(false);
  });

  it("construye las opciones de paquete y guía sin duplicados", () => {
    const items = [
      summary({ id: 1, package_id: 10, package_name: "Andes", guide_id: 20, guide_name: "Gil" }),
      summary({ id: 2, package_id: 11, package_name: "Cuba", guide_id: 20, guide_name: "Gil" }),
      summary({ id: 3, package_id: 10, package_name: "Andes", guide_id: 21, guide_name: "Ana" }),
    ];

    expect(packageOptions(items, "Todos los paquetes")).toEqual([
      { value: "", label: "Todos los paquetes" },
      { value: "10", label: "Andes" },
      { value: "11", label: "Cuba" },
    ]);
    expect(guideOptions(items)).toEqual([
      { value: "", label: "Todos" },
      { value: "20", label: "Gil" },
      { value: "21", label: "Ana" },
    ]);
  });

  it("busca por código, paquete o guía", () => {
    const item = summary({ id: 1, package_name: "Andes", guide_name: "Gil" });

    expect(matchesSearch(item, "andes")).toBe(true);
    expect(matchesSearch(item, "  GIL  ")).toBe(true);
    expect(matchesSearch(item, "IT-0001")).toBe(true);
    expect(matchesSearch(item, "caribe")).toBe(false);
  });

  it("ordena la cola de revisión por fecha de envío y luego por id", () => {
    const queue = reviewQueue([
      summary({ id: 4, review: "approve", submitted_date: "2026-10-03" }),
      summary({ id: 2, review: "validate", submitted_date: "2026-10-02" }),
      summary({ id: 3, review: "validate", submitted_date: "2026-10-02" }),
      summary({ id: 1, review: null, submitted_date: "2026-10-01" }),
      // Without `review` the API hasn't said the user can review it
      summary({ id: 5, review: undefined, submitted_date: "2026-10-01" }),
    ]);

    expect(queue.map(item => item.id)).toEqual([2, 3, 4]);
  });

  it("exporta el itinerario a PDF con una fila por parada", () => {
    exportItinerary(detail(), [{ code: "visita", label: "Visita" }]);

    expect(exportPdf).toHaveBeenCalledWith({
      title: "Itinerario IT-0012 · Andes",
      filter: "1 días · 2 actividades",
      columns: ["Día", "Hora", "Actividad", "Lugar", "Tipo", "Esfuerzo", "Duración"],
      rows: [
        ["Día 1 · 14 oct", "09:00", "Museo", "Centro", "Visita", "Bajo", "1 h 30 min"],
        ["Día 1 · 14 oct", "11:30", "Parque", "Bosque", "", "Alto", "1 h"],
      ],
    });
  });
});
