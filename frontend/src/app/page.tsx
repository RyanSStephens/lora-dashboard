"use client";

import { useEffect, useState } from "react";
import { SensorCard } from "@/components/SensorCard";
import { AnomalyFeed } from "@/components/AnomalyFeed";
import { useWebSocket } from "@/lib/useWebSocket";

interface Sensor {
  id: string;
  name: string;
  location: string;
  last_seen: string | null;
  active: boolean;
}

interface Anomaly {
  id: number;
  sensor_id: string;
  type: string;
  severity: string;
  description: string;
  analysis: string;
  created_at: string;
}

export default function Home() {
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [loading, setLoading] = useState(true);
  const { lastMessage, connected } = useWebSocket("ws://localhost:8000/ws");

  useEffect(() => {
    async function fetchData() {
      try {
        const [sensorsRes, anomaliesRes] = await Promise.all([
          fetch("/api/v1/sensors"),
          fetch("/api/v1/anomalies?limit=10"),
        ]);
        setSensors(await sensorsRes.json());
        setAnomalies(await anomaliesRes.json());
      } catch (e) {
        console.error("Failed to fetch:", e);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, []);

  // Handle real-time updates
  useEffect(() => {
    if (!lastMessage) return;
    const { event, data } = lastMessage;

    if (event === "reading") {
      // Update sensor's last_seen
      setSensors((prev) =>
        prev.map((s) =>
          s.id === data.sensor_id
            ? { ...s, last_seen: data.timestamp }
            : s
        )
      );
    }

    if (event === "anomaly") {
      setAnomalies((prev) => [data, ...prev].slice(0, 20));
    }
  }, [lastMessage]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">Loading sensors...</div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Connection status */}
      <div className="flex items-center gap-2 text-sm">
        <div
          className={`w-2 h-2 rounded-full ${
            connected ? "bg-green-400" : "bg-red-400"
          }`}
        />
        <span className="text-gray-500">
          {connected ? "Live" : "Disconnected"}
        </span>
        <span className="text-gray-600 ml-4">
          {sensors.length} sensor{sensors.length !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Sensor grid */}
      <section>
        <h2 className="text-lg font-semibold mb-4">Sensors</h2>
        {sensors.length === 0 ? (
          <p className="text-gray-500">
            No sensors registered. Send readings to the API to get started.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sensors.map((sensor) => (
              <SensorCard key={sensor.id} sensor={sensor} />
            ))}
          </div>
        )}
      </section>

      {/* Anomaly feed */}
      <section>
        <h2 className="text-lg font-semibold mb-4">Recent Anomalies</h2>
        <AnomalyFeed anomalies={anomalies} />
      </section>
    </div>
  );
}
