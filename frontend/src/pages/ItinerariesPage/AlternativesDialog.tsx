import { useState } from "react";
import { Alert } from "@/components/Alert/Alert";
import { Button } from "@/components/Button/Button";
import { Dialog } from "@/components/Dialog/Dialog";
import { EmptyState } from "@/components/EmptyState/EmptyState";
import { Field } from "@/components/Field/Field";
import { LoadingPanel } from "@/components/QueryStatus/QueryStatus";
import { useAlternatives } from "@/lib/api/attractions";
import type { AttractionAlternative, AttractionRoute } from "@/lib/api/attractions";
import { cheapestRoute, chooseAlternatives, costText, finishMinutes, TRAVEL_MODE_LABEL } from "@/lib/attraction";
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
  // Draws the chosen way on the itinerary's map; label names the alternative and the way
  onShowRoute?: (route: AttractionRoute, label: string) => void;
  onClose: () => void;
};

function minutesFrom(typed: string) {
  const value = Number(typed);
  return Number.isInteger(value) && value >= 1 ? value : null;
}

// How the group gets there, leg by leg
function RouteLegs({ route, onShow }: { route: AttractionRoute; onShow?: () => void }) {
  if (route.legs.length === 0) {
    // At the attraction the group is already at: the route is empty, not free travel
    return <p className="alternatives__here">Está aquí mismo: el grupo no tiene que viajar.</p>;
  }

  return (
    <div className="alternatives__route">
      <div className="alternatives__route-head">
        <span className="alternatives__route-title">Cómo llegar</span>
        <span className="alternatives__route-total">
          {formatDuration(route.minutes)} · {costText(route.cost)}
        </span>
      </div>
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
      {onShow && (
        <div className="alternatives__route-actions">
          <Button variant="ghost" size="sm" icon="route" onClick={onShow}>
            Ver en el mapa
          </Button>
        </div>
      )}
    </div>
  );
}

type PickProps = {
  // "La más rápida" or "La más barata"
  label: string;
  alternative: AttractionAlternative;
  route: AttractionRoute;
  minutes: number;
  onShow?: () => void;
};

// One proposal, with whether it fits in the time the group has
function Pick({ label, alternative, route, minutes, onShow }: PickProps) {
  const finish = finishMinutes(alternative, route);
  const fits = finish <= minutes;

  return (
    <section className="alternatives__item" aria-label={`${label}: ${alternative.activity.name}`}>
      <span className="alternatives__label">{label}</span>
      <div className="alternatives__item-head">
        <h3 className="alternatives__name">{alternative.activity.name}</h3>
        <span className="alternatives__muted">
          {alternative.activity.attraction_name} · dura {formatDuration(alternative.activity.duration)}
        </span>
      </div>
      <p className={`alternatives__verdict alternatives__verdict--${fits ? "fits" : "late"}`}>
        {fits
          ? `Entra: con el viaje, termina en ${formatDuration(finish)} de los ${formatDuration(minutes)} que hay.`
          : `No entra: con el viaje necesita ${formatDuration(finish)} y hay ${formatDuration(minutes)}.`}
      </p>
      <RouteLegs route={route} onShow={onShow} />
    </section>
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
  onShowRoute,
  onClose,
}: AlternativesDialogProps) {
  const [typed, setTyped] = useState(String(initialMinutes));
  // The last valid number typed: the proposals follow it as the guide types, with no new request
  const [minutes, setMinutes] = useState(initialMinutes);
  const alternatives = useAlternatives(attractionId, activity.id, itineraryId);

  const error = minutesFrom(typed) === null ? "Escribe un número entero de minutos, 1 o más." : undefined;
  const { quickest, cheapest, others } = chooseAlternatives(alternatives.data ?? [], minutes);

  // Each way gets its own button; the label says which alternative and which way
  const show = (alternative: AttractionAlternative, route: AttractionRoute, way?: string) =>
    onShowRoute &&
    (() => onShowRoute(route, `«${alternative.activity.name}»${way ? `, ${way}` : ""}`));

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
        {startTime && ` a las ${formatTime(startTime)}`}. Te proponemos, entre las actividades de la misma categoría y
        tipo{itineraryId !== undefined && " que no están ya en el itinerario"}, la que antes termina contando el viaje.
      </p>

      <div className="alternatives__form">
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
          onChange={event => {
            setTyped(event.target.value);
            const value = minutesFrom(event.target.value);
            if (value !== null) setMinutes(value);
          }}
        />
        {minutesReason && <p className="alternatives__reason">De dónde sale: {minutesReason}</p>}
      </div>

      {alternatives.isPending && <LoadingPanel rows={3} />}

      {alternatives.isError && (
        <Alert tone="bad" title="No se pudieron buscar las alternativas">
          {alternatives.error.message}
        </Alert>
      )}

      {alternatives.data?.length === 0 && (
        <EmptyState icon="route" title="No hay ninguna alternativa">
          No hay otra actividad aprobada de la misma categoría y tipo a la que se pueda llegar desde {attractionName}.
        </EmptyState>
      )}

      {quickest && (
        <>
          {finishMinutes(quickest) > minutes && (
            <Alert tone="warn" title={`Ninguna entra en ${formatDuration(minutes)}`}>
              Ni siquiera la más rápida: si el grupo puede alargar, es la mejor opción.
            </Alert>
          )}

          <Pick
            label={cheapest ? "La más rápida" : "La más rápida y la más barata"}
            alternative={quickest}
            route={quickest.quickest}
            minutes={minutes}
            onShow={show(quickest, quickest.quickest, "la más rápida")}
          />

          {cheapest && (
            <Pick
              label="La más barata"
              alternative={cheapest}
              route={cheapestRoute(cheapest)}
              minutes={minutes}
              onShow={show(cheapest, cheapestRoute(cheapest), "la más barata")}
            />
          )}

          <h3 className="alternatives__others-title">Otras que entran en {formatDuration(minutes)}</h3>
          {others.length === 0 ? (
            <p className="alternatives__muted">Ninguna más. Sube el tiempo para ver si entra alguna otra.</p>
          ) : (
            <ul className="alternatives__others">
              {others.map(alternative => (
                <li key={alternative.activity.id} className="alternatives__other">
                  <span>
                    <strong>{alternative.activity.name}</strong>
                    <span className="alternatives__muted">
                      {" "}
                      · {alternative.activity.attraction_name} · termina en {formatDuration(finishMinutes(alternative))}
                    </span>
                  </span>
                  {onShowRoute && alternative.quickest.legs.length > 0 && (
                    <Button variant="ghost" size="sm" icon="route" onClick={show(alternative, alternative.quickest)}>
                      Ver en el mapa
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Dialog>
  );
}
