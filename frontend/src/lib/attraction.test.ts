import { describe, expect, it } from "vitest";
import type { Activity } from "@/lib/api/activities";
import type { Attraction, AttractionAlternative, AttractionRoute } from "@/lib/api/attractions";
import { chooseAlternatives, finishMinutes, routePoints } from "./attraction";

function attraction(id: number, name: string): Attraction {
  return { id, name, address: "", latitude: 23 + id / 100, longitude: -82 - id / 100, city_id: null, activity_count: 1 };
}

const attractions = [attraction(1, "Museo"), attraction(2, "Plaza"), attraction(3, "Galería")];

const route: AttractionRoute = {
  minutes: 22,
  cost: 0,
  meters: 1300,
  legs: [
    { attraction_id: 2, name: "Plaza", meters: 1100, minutes: 19, cost: 0, mode: "walk" },
    { attraction_id: 3, name: "Galería", meters: 200, minutes: 3, cost: 0, mode: "walk" },
  ],
};

describe("routePoints", () => {
  it("starts where the group is and follows the legs, marking the alternative", () => {
    const points = routePoints(1, route, attractions);

    expect(points.map(point => point.label)).toEqual(["Sale de Museo", "Plaza", "Galería"]);
    expect(points.map(point => point.highlighted)).toEqual([false, false, true]);
    expect(points[2]).toMatchObject({ lat: 23.03, lng: -82.03, to: "/attractions/3" });
  });

  it("is only the starting point when the alternative is where the group already is", () => {
    const here = routePoints(1, { minutes: 0, cost: 0, meters: 0, legs: [] }, attractions);

    expect(here.map(point => point.label)).toEqual(["Sale de Museo"]);
  });

  it("leaves out an attraction it can't place", () => {
    const points = routePoints(1, route, attractions.filter(item => item.id !== 2));

    expect(points.map(point => point.label)).toEqual(["Sale de Museo", "Galería"]);
  });
});

// Only the totals matter here: when each way arrives and what it costs
function way(minutes: number, cost: number): AttractionRoute {
  return { minutes, cost, meters: 0, legs: [] };
}

function alternative(id: number, duration: number, quickest: AttractionRoute, cheapest = quickest) {
  const activity = { id, name: `Actividad ${id}`, duration } as Activity;
  return { activity, quickest, cheapest } satisfies AttractionAlternative;
}

describe("chooseAlternatives", () => {
  // As the API sends them, soonest finished first: 45, 100 and 130 minutes
  const here = alternative(1, 45, way(0, 0));
  const concert = alternative(2, 90, way(10, 3.95), way(22, 0));
  const dinner = alternative(3, 120, way(10, 2));

  it("puts the soonest finished first, fitting in the time or not", () => {
    const choice = chooseAlternatives([concert, dinner], 60);

    expect(choice.quickest).toBe(concert);
    expect(finishMinutes(concert)).toBe(100); // more than the 60 there are
  });

  it("names the cheapest way, even to the quickest alternative by another route", () => {
    const choice = chooseAlternatives([concert, dinner], 150);

    expect(choice.cheapest).toBe(concert); // on foot it is free; the taxi costs 3.95
    expect(finishMinutes(concert, concert.cheapest)).toBe(112);
  });

  it("shows no cheapest one when the quickest way already costs least", () => {
    expect(chooseAlternatives([here, concert], 150).cheapest).toBeNull();
  });

  it("keeps, of two free ones, the one finished sooner", () => {
    const freeLater = alternative(4, 200, way(5, 0));

    expect(chooseAlternatives([dinner, here, freeLater], 150).cheapest).toBe(here);
  });

  it("lists the others that fit in the minutes, without repeating the two above", () => {
    const choice = chooseAlternatives([here, concert, dinner], 120);

    expect(choice.others).toEqual([concert]); // dinner needs 130
    expect(chooseAlternatives([here, concert, dinner], 130).others).toEqual([concert, dinner]);
  });
});
