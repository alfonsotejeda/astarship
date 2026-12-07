import { useState } from "react";
import type { FormEvent } from "react";
import { Alert } from "@/components/Alert/Alert";
import { Button } from "@/components/Button/Button";
import { Dialog } from "@/components/Dialog/Dialog";
import { EmptyState } from "@/components/EmptyState/EmptyState";
import { Field } from "@/components/Field/Field";
import { LoadingPanel } from "@/components/QueryStatus/QueryStatus";
import { useAlternatives } from "@/lib/api/attractions";
import type { AttractionRoute } from "@/lib/api/attractions";
import { costText, TRAVEL_MODE_LABEL } from "@/lib/attraction";
import { formatDistance, formatDuration, formatTime } from "@/lib/format";
import "./AlternativesDialog.css";

type AlternativesDialogProps = {
  // The attraction where the group is; the routes start here
  attractionId: number;
  attractionName: string;
  // The activity that can't take place, and when it should have started
  activity: { id: number; name: string };
  startTime?: string;
  // The time the group has, worked out from the itinerary, and how; the guide can change it
  initialMinutes: number;
  minutesReason?: string;
  // The itinerary the group follows: what it already has planned is not proposed
  itineraryId?: number;
  onClose: () => void;
};

function minutesFrom(typed: string) {
  const value = Number(typed);
  return Number.isInteger(value) && value >= 1 ? value : null;
}

// Whenever the shortest way is also free, both searches land on the same route, and showing
// it twice says nothing; the legs decide it, since two routes can share their totals
function sameRoute(a: AttractionRoute, b: AttractionRoute) {
  return (
    a.minutes === b.minutes &&
    a.cost === b.cost &&
    a.legs.length === b.legs.length &&
    a.legs.every((leg, index) => leg.attraction_id === b.legs[index].attraction_id)
  );
}

// One of the two ways of getting there, with the legs that make it up
function RouteBlock({ title, hint, route }: { title: string; hint: string; route: AttractionRoute }) {
  return (
    <div className="alternatives__route">
      <div className="alternatives__route-head">
        <span className="alternatives__route-title">{title}</span>
        <span className="alternatives__route-total">
          {formatDuration(route.minutes)} · {costText(route.cost)}
        </span>
      </div>
      <p className="alternatives__hint">{hint}</p>
      <ol className="alternatives__legs">
        {route.legs.map(leg => (
          // A shortest route never passes through the same attraction twice
          <li key={leg.attraction_id} className="alternatives__leg">
            <span>
              {TRAVEL_MODE_LABEL[leg.mode]} hasta <strong>{leg.name}</strong>
            </span>
            <span className="alternatives__muted">
              {formatDistance(leg.meters)} · {leg.minutes} min
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function AlternativesDialog({
  attractionId,
  attractionName,
  activity,
  startTime,
  initialMinutes,
  minutesReason,
  itineraryId,
  onClose,
}: AlternativesDialogProps) {
  const [typed, setTyped] = useState(String(initialMinutes));
  // Only what the guide has confirmed reaches the API, so typing doesn't fire a request per key
  const [minutes, setMinutes] = useState<number | null>(initialMinutes);
  const alternatives = useAlternatives(attractionId, activity.id, minutes, itineraryId);

  const typedMinutes = minutesFrom(typed);
  const error = typed.trim() && typedMinutes === null ? "Escribe un número entero de minutos, 1 o más." : undefined;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (typedMinutes !== null) setMinutes(typedMinutes);
  }

  return (
    <Dialog
      open
      size="lg"
      title={`«${activity.name}» no se puede hacer`}
      onClose={onClose}
      actions={
        <Button variant="ghost" onClick={onClose}>
          Cerrar
        </Button>
      }
    >
      <p className="alternatives__intro">
        El grupo está en <strong>{attractionName}</strong>
        {startTime && ` a las ${formatTime(startTime)}`}. Estas son las actividades de la misma categoría y tipo a las
        que llega y que le caben en el tiempo que tiene
        {itineraryId !== undefined && ", sin repetir las que ya están en el itinerario"}.
      </p>

      <form className="alternatives__form" onSubmit={handleSubmit}>
        <Field
          id="alternatives-minutes"
          label="Tiempo disponible"
          suffix="min"
          type="number"
          min={1}
          inputMode="numeric"
          value={typed}
          error={error}
          hint={error ? undefined : "Para viajar hasta la alternativa y hacerla."}
          onChange={event => setTyped(event.target.value)}
        />
        <Button type="submit" variant="primary" disabled={typedMinutes === null || typedMinutes === minutes}>
          Buscar
        </Button>
        {minutesReason && <p className="alternatives__reason">De dónde sale: {minutesReason}</p>}
      </form>

      {alternatives.isPending && <LoadingPanel rows={3} />}

      {alternatives.isError && (
        <Alert tone="bad" title="No se pudieron buscar las alternativas">
          {alternatives.error.message}
        </Alert>
      )}

      {alternatives.data?.length === 0 && (
        <EmptyState icon="route" title="Ninguna alternativa cabe en ese tiempo">
          Prueba con más minutos, o el grupo tendrá que esperar.
        </EmptyState>
      )}

      {alternatives.data?.map(alternative => (
        <div key={alternative.activity.id} className="alternatives__item">
          <div className="alternatives__item-head">
            <h3 className="alternatives__name">{alternative.activity.name}</h3>
            <span className="alternatives__muted">
              {alternative.activity.attraction_name} · dura {formatDuration(alternative.activity.duration)}
            </span>
          </div>

          {alternative.quickest.legs.length === 0 ? (
            // A candidate at the attraction the group is already at: the route is empty, not free travel
            <p className="alternatives__here">Está aquí mismo: el grupo no tiene que viajar.</p>
          ) : alternative.cheapest && sameRoute(alternative.quickest, alternative.cheapest) ? (
            <RouteBlock
              title="La mejor ruta"
              hint="Es a la vez la que llega antes y la que menos cuesta."
              route={alternative.quickest}
            />
          ) : (
            <>
              <RouteBlock title="La más rápida" hint="Llega antes, aunque cueste más." route={alternative.quickest} />
              {alternative.cheapest ? (
                <RouteBlock title="La más barata" hint="Cuesta menos, aunque tarde más." route={alternative.cheapest} />
              ) : (
                <p className="alternatives__none">
                  Por la ruta más barata no da tiempo: solo se llega yendo por la más rápida.
                </p>
              )}
            </>
          )}
        </div>
      ))}
    </Dialog>
  );
}
