import { describe, expect, it } from "vitest";
import { categoryErrorText, categoryNameError } from "./catalogBase";

const categories = [
  { id: 1, name: "Cultura" },
  { id: 2, name: "Gastronomía" },
];

describe("categoryNameError", () => {
  it("asks for a name when it is empty or only spaces", () => {
    expect(categoryNameError("", categories)).toBe("Escribe un nombre.");
    expect(categoryNameError("   ", categories)).toBe("Escribe un nombre.");
  });

  it("rejects names longer than the column", () => {
    expect(categoryNameError("a".repeat(256), categories)).toBe("Usa como mucho 255 caracteres.");
  });

  it("rejects a repeat ignoring case and spaces", () => {
    expect(categoryNameError("  cultura ", categories)).toBe("Ya hay una categoría con ese nombre.");
  });

  it("lets a category keep its own name while renaming", () => {
    expect(categoryNameError("cultura", categories, 1)).toBeUndefined();
  });

  it("accepts a new name", () => {
    expect(categoryNameError("Playa", categories)).toBeUndefined();
  });
});

describe("categoryErrorText", () => {
  it("translates a repeated name", () => {
    expect(categoryErrorText("Category with that name already exists")).toBe("Ya hay una categoría con ese nombre.");
  });

  it("names what still uses the category", () => {
    expect(categoryErrorText("Category is still used by packages")).toBe(
      "La usan paquetes: quítasela antes de borrarla.",
    );
    expect(categoryErrorText("Category is still used by activities, packages")).toBe(
      "La usan actividades y paquetes: quítasela antes de borrarla.",
    );
  });

  it("does not ask to remove it from saved itineraries, which keep it", () => {
    expect(categoryErrorText("Category is still used by activities, packages, itineraries")).toBe(
      "La usan actividades, paquetes y itinerarios. Los itinerarios guardados la conservan, así que no se puede borrar; sí puedes renombrarla.",
    );
  });

  it("keeps any other message as it is", () => {
    expect(categoryErrorText("Category not found")).toBe("Category not found");
  });
});
