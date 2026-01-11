interface Anomaly {
  id: number;
  sensor_id: string;
  type: string;
  severity: string;
  description: string;
  analysis: string;
  created_at: string;
}

interface AnomalyFeedProps {
  anomalies: Anomaly[];
}

const severityColors: Record<string, string> = {
  info: "border-blue-800 bg-blue-950",
  warning: "border-yellow-800 bg-yellow-950",
  critical: "border-red-800 bg-red-950",
};

const severityBadge: Record<string, string> = {
  info: "bg-blue-900 text-blue-300",
  warning: "bg-yellow-900 text-yellow-300",
  critical: "bg-red-900 text-red-300",
};

export function AnomalyFeed({ anomalies }: AnomalyFeedProps) {
  if (anomalies.length === 0) {
    return <p className="text-gray-500">No anomalies detected.</p>;
  }

  return (
    <div className="space-y-3">
      {anomalies.map((a) => (
        <div
          key={a.id}
          className={`border rounded-lg p-4 ${
            severityColors[a.severity] || severityColors.info
          }`}
        >
          <div className="flex items-center gap-3 mb-2">
            <span
              className={`text-xs font-medium px-2 py-0.5 rounded ${
                severityBadge[a.severity] || severityBadge.info
              }`}
            >
              {a.severity.toUpperCase()}
            </span>
            <span className="text-sm text-gray-400">{a.type}</span>
            <span className="text-xs text-gray-600 ml-auto">
              {new Date(a.created_at).toLocaleString()}
            </span>
          </div>
          <p className="text-sm text-gray-300">{a.description}</p>
          {a.analysis && (
            <p className="text-xs text-gray-500 mt-2 italic">{a.analysis}</p>
          )}
          <p className="text-xs text-gray-600 mt-1">Sensor: {a.sensor_id}</p>
        </div>
      ))}
    </div>
  );
}
