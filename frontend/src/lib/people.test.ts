import { describe, expect, it } from "vitest";
import type { Account } from "@/lib/api/people";
import { matchesAccount, roleChangeErrorText } from "./people";

const ada: Account = { id: 1, name: "Ada Lovelace", email: "ada@example.com", role: "tourist" };

describe("matchesAccount", () => {
  it("finds an account by name or email, ignoring case", () => {
    expect(matchesAccount(ada, "lovelace", "")).toBe(true);
    expect(matchesAccount(ada, "ADA@EX", "")).toBe(true);
    expect(matchesAccount(ada, "grace", "")).toBe(false);
  });

  it("filters by role", () => {
    expect(matchesAccount(ada, "", "tourist")).toBe(true);
    expect(matchesAccount(ada, "", "guide")).toBe(false);
  });
});

describe("roleChangeErrorText", () => {
  it("names in Spanish what still ties the user to the role", () => {
    expect(roleChangeErrorText("User still has bookings, memberships as tourist")).toBe(
      "Todavía tiene reservas, un grupo de viaje con su rol actual. Quítaselos antes de cambiarle el rol.",
    );
  });

  it("explains the admin's own role and the same role", () => {
    expect(roleChangeErrorText("You cannot change your own role")).toContain("propio rol");
    expect(roleChangeErrorText("User is already guide")).toBe("Ya tiene ese rol.");
  });

  it("keeps any other message as it came", () => {
    expect(roleChangeErrorText("User not found")).toBe("User not found");
  });
});
