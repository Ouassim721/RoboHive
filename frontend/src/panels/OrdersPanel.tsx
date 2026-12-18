// Flux des commandes : où en est chacune, qui s'en occupe, combien de temps il reste.

import { ORDER_LABELS, ORDER_STEPS } from "../labels";
import { update, useStore } from "../store";
import type { Order } from "../types";

const PRIORITY: Record<string, string> = { express: "Express", premium: "Premium", standard: "" };

function remaining(order: Order): string {
  if (order.status === "expediee") return order.late ? "partie en retard" : "partie à l'heure";
  if (order.left < 0) return `${-order.left} min de retard`;
  return `${order.left} min avant départ`;
}

function detail(order: Order): string {
  if (order.status === "recue") return "Attend un robot";
  if (order.status === "attribuee" || order.status === "prelevee") return `${ORDER_LABELS[order.status]}, ${order.robot ?? "robot"}`;
  if (order.status === "emballee") return `Emballée au poste ${(order.station ?? 0) + 1}`;
  return ORDER_LABELS[order.status];
}

export function OrdersPanel() {
  const { worlds } = useStore();
  const { orders, kpi } = worlds.at(-1)!.slow;
  return (
    <>
      <p className="lead">
        {kpi.recues} reçues, {kpi.emballees} emballées, {kpi.expediees} expédiées, {kpi.retards} en retard
      </p>
      <ol className="orders">
        {orders.map((order) => {
          const step = ORDER_STEPS.indexOf(order.status);
          return (
            <li key={order.id} className={order.late ? "late" : ""}>
              <div className="row">
                <strong>#{order.id}</strong>
                {PRIORITY[order.priority] && <span className={`badge ${order.priority}`}>{PRIORITY[order.priority]}</span>}
                <span className="grow">
                  {order.units} article{order.units > 1 ? "s" : ""}
                </span>
                <span className="time">{remaining(order)}</span>
              </div>
              <div className="steps" title={ORDER_STEPS.map((s) => ORDER_LABELS[s]).join(" → ")}>
                {ORDER_STEPS.map((s, i) => (
                  <i key={s} className={i <= step ? "done" : ""} />
                ))}
                {order.robot && ["attribuee", "prelevee"].includes(order.status) ? (
                  <button className="link" onClick={() => update({ selected: order.robot })}>
                    {detail(order)}
                  </button>
                ) : (
                  <span>{detail(order)}</span>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      {!orders.length && <p className="empty">Aucune commande pour l'instant. Lancez la simulation.</p>}
    </>
  );
}
