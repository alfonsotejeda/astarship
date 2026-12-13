import { ROLE_LABEL } from "@/app/providers/auth/roles";
import type { BackendRole } from "@/lib/api/auth";
import type { Account, Authorization, GroupTourist } from "@/lib/api/people";

export type Permissions = Pick<Authorization, "can_generate" | "can_validate">;

// Changes not saved yet, by authorizationKey
export type PermissionDraft = Record<string, Permissions>;

const NONE: Permissions = { can_generate: false, can_validate: false };

export function authorizationKey(guideId: number, packageId: number) {
  return `${guideId}:${packageId}`;
}

export function savedPermissions(authorizations: Authorization[], guideId: number, packageId: number): Permissions {
  const found = authorizations.find(item => item.guide_id === guideId && item.package_id === packageId);
  return found ? { can_generate: found.can_generate, can_validate: found.can_validate } : NONE;
}

// Drafted cells that differ from what is saved; a cell toggled back is not a change
export function pendingChanges(authorizations: Authorization[], draft: PermissionDraft): Authorization[] {
  return Object.entries(draft).flatMap(([key, permissions]) => {
    const [guideId, packageId] = key.split(":").map(Number);
    const saved = savedPermissions(authorizations, guideId, packageId);
    const changed =
      saved.can_generate !== permissions.can_generate || saved.can_validate !== permissions.can_validate;
    return changed ? [{ guide_id: guideId, package_id: packageId, ...permissions }] : [];
  });
}

// Each checkbox counts on its own: a cell with both toggled is two permissions
export function changedBoxes(authorizations: Authorization[], changes: Authorization[]) {
  return changes.reduce((count, change) => {
    const saved = savedPermissions(authorizations, change.guide_id, change.package_id);
    return count + Number(saved.can_generate !== change.can_generate) + Number(saved.can_validate !== change.can_validate);
  }, 0);
}

export function changesText(count: number) {
  return count === 1 ? "1 permiso cambiado" : `${count} permisos cambiados`;
}

export function emailError(email: string) {
  if (!email.trim()) return "Escribe el email.";
  if (!/^\S+@\S+\.\S+$/.test(email.trim())) return "Escribe un email válido, como nombre@dominio.com.";
  return undefined;
}

export function passwordError(password: string) {
  if (!password) return "Escribe una contraseña.";
  if (password.length < 8) return "Al menos 8 caracteres.";
  return undefined;
}

export const BACKEND_ROLE_LABEL: Record<BackendRole, string> = {
  admin: ROLE_LABEL.admin,
  guide: ROLE_LABEL.guide,
  operations_manager: ROLE_LABEL.manager,
  tourist: ROLE_LABEL.tourist,
};

export function matchesAccount(account: Account, query: string, role: string) {
  const text = query.trim().toLowerCase();
  return (
    (!text || account.name.toLowerCase().includes(text) || account.email.toLowerCase().includes(text)) &&
    (!role || account.role === role)
  );
}

// What each table the API names means for the person: rows that tie them to their current role
const ROLE_TIES: Record<string, string> = {
  activities: "actividades",
  activity_validations: "validaciones de actividades",
  assignments: "asignaciones",
  authorizations: "permisos en paquetes",
  bookings: "reservas",
  itineraries: "itinerarios",
  itinerary_approvals: "aprobaciones de itinerarios",
  itinerary_validations: "validaciones de itinerarios",
  memberships: "un grupo de viaje",
  modification_requests: "solicitudes de cambio",
  package_validations: "validaciones de paquetes",
  packages: "paquetes",
  travel_groups: "grupos que guía",
};

// Turns the API's 409 for a role change into a sentence for the admin
export function roleChangeErrorText(message: string) {
  if (message.includes("own role")) return "No puedes cambiar tu propio rol: pídeselo a otro administrador.";
  if (message.includes("already")) return "Ya tiene ese rol.";
  const ties = /still has (.+) as \w+$/.exec(message);
  if (ties) {
    const names = ties[1].split(", ").map(table => ROLE_TIES[table] ?? table);
    return `Todavía tiene ${names.join(", ")} con su rol actual. Quítaselos antes de cambiarle el rol.`;
  }
  return message;
}

export function matchesTourist(tourist: GroupTourist, query: string, packageId: string) {
  const text = query.trim().toLowerCase();
  return (
    (!text || tourist.name.toLowerCase().includes(text)) &&
    (!packageId || tourist.packages.some(pkg => String(pkg.id) === packageId))
  );
}
