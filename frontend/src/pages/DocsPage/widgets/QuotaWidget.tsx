import { useState } from "react";
import { ProportionInput } from "@/components/ProportionInput/ProportionInput";
import type { Proportion } from "@/components/ProportionInput/ProportionInput";
import { MAX_TOTAL, MIN_TOTAL } from "@/lib/generator";
import { quota } from "@/lib/docsDemo";

const TYPES = [
  { key: "visita", label: "Visita", color: "var(--destination)" },
  { key: "excursion", label: "Excursión", color: "var(--origin)" },
  { key: "taller", label: "Taller", color: "var(--workshop)" },
] as const;

/** The quotas the generator derives from a proportion, with the guide's own control */
export function QuotaWidget() {
  const [total, setTotal] = useState(8);
  const [proportion, setProportion] = useState<Proportion>({ visita: 40, excursion: 35, taller: 25 });

  const quotas = TYPES.map(type => ({ ...type, count: quota(proportion[type.key], total) }));
  const sum = quotas.reduce((acc, item) => acc + item.count, 0);

  return (
    <figure className="docs-widget">
      <figcaption>Pruébalo: mueve la proporción y la cantidad</figcaption>
      <div className="docs-widget__body">
        <label className="docs-widget__range">
          <span>
            Cantidad de actividades <strong>{total}</strong>
          </span>
          <input
            type="range"
            min={MIN_TOTAL}
            max={MAX_TOTAL}
            value={total}
            onChange={event => setTotal(Number(event.target.value))}
          />
        </label>
        <ProportionInput id="docs-quota" value={proportion} onChange={setProportion} />
        <ul className="docs-quota" aria-live="polite">
          {quotas.map(item => (
            <li key={item.key}>
              <span className="docs-quota__label">{item.label}</span>
              <span className="docs-quota__dots" aria-hidden="true">
                {Array.from({ length: item.count }, (_, index) => (
                  <i key={index} style={{ background: item.color }} />
                ))}
              </span>
              <span className="docs-quota__count">{item.count}</span>
            </li>
          ))}
        </ul>
        <p className="docs-widget__note">
          {sum === total
            ? `Las cuotas suman ${total}: el generador intenta cumplir cada una exactamente.`
            : `Las cuotas suman ${sum} y se piden ${total}: al redondear cada tipo por su lado no siempre cuadran. El generador elige ${total} y el criterio de proporción marcará qué tipo quedó fuera de su cuota.`}
        </p>
      </div>
    </figure>
  );
}
