import { describe, expect, it } from "vitest";
import { categoryQuota, quota, travel } from "./docsDemo";

// The same cases as backend/tests/services/test_itinerary_generator.py and test_attraction_network_tariff.py
describe("quota", () => {
  it("rounds halves up", () => {
    expect(quota(50, 5)).toBe(3);
    expect(quota(30, 5)).toBe(2);
  });

  it("may add up to more than the total, as the generator does", () => {
    expect(quota(50, 5) + quota(30, 5)).toBe(5);
    expect([34, 33, 33].map(value => quota(value, 3))).toEqual([1, 1, 1]);
    expect([50, 50].map(value => quota(value, 3))).toEqual([2, 2]);
  });
});

describe("categoryQuota", () => {
  it("asks for one activity for any positive share", () => {
    expect(categoryQuota(10, 4)).toBe(1);
    expect(categoryQuota(0, 4)).toBe(0);
  });
});

describe("travel", () => {
  it("walks short distances for free at 1 m/s, up to 1.2 km included", () => {
    expect(travel(1_000)).toEqual({ mode: "walk", seconds: 1_000, cost: 0 });
    expect(travel(1_200)?.mode).toBe("walk");
  });

  it("takes a taxi beyond", () => {
    const taxi = travel(4_000);
    expect(taxi?.mode).toBe("taxi");
    expect(taxi?.seconds).toBeCloseTo(360 + 4_000 / (20 / 3.6));
    expect(taxi?.cost).toBeCloseTo(8);
  });

  it("does not connect attractions more than 50 km apart", () => {
    expect(travel(50_001)).toBeNull();
    expect(travel(50_000)).not.toBeNull();
  });
});
