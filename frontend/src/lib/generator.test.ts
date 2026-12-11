import { describe, expect, it } from "vitest";
import type { Activity } from "@/lib/api/activities";
import type { Package } from "@/lib/api/packages";
import { outsidePackage } from "./generator";

const HAVANA = 1;
const VINALES = 3;

const pkg = {
  destination: "Viñales",
  city_id: VINALES,
  categories: [{ id: 10, name: "Naturaleza" }],
} as Package;

function activity(category_id: number, city_id: number | null): Activity {
  return { id: 1, name: "Actividad", category_id, city_id } as Activity;
}

describe("outsidePackage", () => {
  it("offers an activity of a covered category in the package's city", () => {
    expect(outsidePackage(pkg, activity(10, VINALES))).toBeNull();
  });

  it("leaves out an activity of another city", () => {
    expect(outsidePackage(pkg, activity(10, HAVANA))).toBe("Su atracción no está en Viñales");
  });

  it("leaves out an activity of a category the package doesn't cover", () => {
    expect(outsidePackage(pkg, activity(20, VINALES), "Historia")).toBe(
      "Historia no está entre las categorías del paquete",
    );
  });

  it("still offers an activity whose attraction has no city", () => {
    expect(outsidePackage(pkg, activity(10, null))).toBeNull();
  });

  it("offers every city to a package whose destination was typed by hand", () => {
    expect(outsidePackage({ ...pkg, city_id: null }, activity(10, HAVANA))).toBeNull();
  });
});
