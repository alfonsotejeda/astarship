import type { Category } from "@/lib/api/catalogs";

// Same limit as the column in the database
export const CATEGORY_NAME_MAX = 255;

const CATEGORY_USES: Record<string, string> = {
  activities: "actividades",
  packages: "paquetes",
  itineraries: "itinerarios",
};

function listText(items: string[]) {
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} y ${items[items.length - 1]}`;
}

// The API only rejects an exact repeat; "cultura" next to "Cultura" would be confusing too
export function categoryNameError(name: string, categories: Category[], editingId?: number) {
  const trimmed = name.trim();
  if (!trimmed) return "Escribe un nombre.";
  if (trimmed.length > CATEGORY_NAME_MAX) return `Usa como mucho ${CATEGORY_NAME_MAX} caracteres.`;
  const lower = trimmed.toLocaleLowerCase("es");
  const repeated = categories.some(
    category => category.id !== editingId && category.name.trim().toLocaleLowerCase("es") === lower,
  );
  return repeated ? "Ya hay una categoría con ese nombre." : undefined;
}

export function categoryErrorText(message: string) {
  if (message.includes("already exists")) return "Ya hay una categoría con ese nombre.";
  const uses = /still used by (.+)$/.exec(message);
  if (uses) {
    const keys = uses[1].split(", ");
    const names = listText(keys.map(use => CATEGORY_USES[use] ?? use));
    // A generated itinerary stores every category of its package, and nothing removes them afterwards
    if (keys.includes("itineraries")) {
      return `La usan ${names}. Los itinerarios guardados la conservan, así que no se puede borrar; sí puedes renombrarla.`;
    }
    return `La usan ${names}: quítasela antes de borrarla.`;
  }
  return message;
}
