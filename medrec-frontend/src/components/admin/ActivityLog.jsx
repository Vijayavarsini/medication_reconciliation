const ActivityLog = ({ items }) => {
  return (
    <div className="card p-6">
      <h3 className="text-lg font-semibold text-white mb-4">Recent Activity</h3>
      <div className="space-y-3">
        {items.map((event, index) => (
          <div
            key={`${event.event_type}-${index}`}
            className="p-3 rounded-lg bg-dark-900/50 border border-dark-700"
          >
            <div className="flex items-center justify-between">
              <p className="text-sm text-white font-medium">
                {event.event_type.replace(/_/g, ' ')}
              </p>
              <p className="text-xs text-dark-400">
                {new Date(event.timestamp).toLocaleString()}
              </p>
            </div>
            <p className="text-xs text-dark-300 mt-1">
              {event.clinician_id ? `By ${event.clinician_id}` : 'System event'}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};

export default ActivityLog;
