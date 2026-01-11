interface SensorCardProps {
  sensor: {
    id: string;
    name: string;
    location: string;
    last_seen: string | null;
    active: boolean;
  };
}

export function SensorCard({ sensor }: SensorCardProps) {
  const lastSeen = sensor.last_seen
    ? new Date(sensor.last_seen).toLocaleString()
    : "Never";

  const isStale =
    sensor.last_seen &&
    Date.now() - new Date(sensor.last_seen).getTime() > 10 * 60 * 1000;

  return (
    <div className="border border-gray-800 rounded-lg p-4 bg-gray-900 hover:border-gray-700 transition-colors">
      <div className="flex items-center justify-between mb-2">
        <h3 className="font-medium text-gray-200">{sensor.name}</h3>
        <div
          className={`w-2 h-2 rounded-full ${
            !sensor.active
              ? "bg-gray-600"
              : isStale
              ? "bg-yellow-400"
              : "bg-green-400"
          }`}
          title={!sensor.active ? "Inactive" : isStale ? "Stale" : "Active"}
        />
      </div>
      <div className="text-sm text-gray-500 space-y-1">
        <p>ID: {sensor.id}</p>
        {sensor.location && <p>Location: {sensor.location}</p>}
        <p>Last seen: {lastSeen}</p>
      </div>
    </div>
  );
}
