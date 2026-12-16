"use client";

import Link from "next/link";

import { DataLabelBadge } from "@/components/Badges";
import { Async, Empty } from "@/components/States";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useApi } from "@/lib/useApi";

export default function EquipmentPage() {
  const state = useApi(api.equipment);
  return (
    <>
      <h1>Equipment monitoring</h1>
      <p className="lead">
        Sensor readings and anomaly episodes. An anomaly detected means a score passed its frozen
        threshold; it is not a diagnosed fault.
      </p>
      <Async state={state} what="equipment">
        {(items) =>
          items.length === 0 ? (
            <Empty>No equipment yet. Seed the database with scripts/seed_db.py.</Empty>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>Unit</th>
                  <th>Type</th>
                  <th>Signals</th>
                  <th>Readings</th>
                  <th className="num">Anomaly episodes</th>
                  <th>Latest anomaly</th>
                </tr>
              </thead>
              <tbody>
                {items.map((e) => (
                  <tr key={e.id}>
                    <td>
                      <Link href={`/equipment/${e.id}`}>{e.code}</Link> {e.name}{" "}
                      <DataLabelBadge label={e.data_label} />
                    </td>
                    <td>{e.type.replace(/_/g, " ")}</td>
                    <td>{e.signals.length}</td>
                    <td>
                      {formatDateTime(e.reading_start)} to {formatDateTime(e.reading_end)}
                    </td>
                    <td className="num">{formatNumber(e.anomaly_count)}</td>
                    <td>{formatDateTime(e.latest_anomaly_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      </Async>
    </>
  );
}
