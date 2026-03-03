import { Plus, Minus, CheckCircle } from 'lucide-react';

/**
 * Medication Changes Card
 * @param {Object} props
 * @param {Object} props.changes - Medication changes
 * @param {string[]} props.changes.started - Started medications
 * @param {string[]} props.changes.stopped - Stopped medications
 * @param {string[]} props.changes.continued - Continued medications
 * @param {Object.<string, string>} [props.changes.started_dates] - Started medication dates (ISO date by medication name)
 * @param {Object.<string, string>} [props.changes.stopped_dates] - Stopped medication dates (ISO date by medication name)
 */
export default function MedicationChangeCard({ changes }) {
  const {
    started = [],
    stopped = [],
    continued = [],
    started_dates: startedDates = {},
    stopped_dates: stoppedDates = {},
  } = changes || {};

  const formatMedicationDate = (rawDate) => {
    if (!rawDate) return 'Date unavailable';

    const parsedDate = new Date(rawDate);
    if (Number.isNaN(parsedDate.getTime())) {
      return 'Date unavailable';
    }

    return new Intl.DateTimeFormat('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    }).format(parsedDate);
  };

  const renderMedicationRows = ({ medications, dateMap, emptyText, tone }) => {
    if (medications.length === 0) {
      return <p className="text-sm text-dark-400 py-2">{emptyText}</p>;
    }

    const markerToneClass = {
      success: 'bg-green-400',
      danger: 'bg-red-400',
      neutral: 'bg-dark-400',
    }[tone];

    return medications.map((medication, index) => {
      const showDate = tone !== 'neutral';
      const dateText = showDate
        ? formatMedicationDate(dateMap[medication])
        : '';

      return (
        <div
          key={`${medication}-${index}`}
          className="grid grid-cols-[1fr_auto] items-center gap-x-4 py-2.5 border-b border-dark-700/70 last:border-b-0"
        >
          <div className="flex items-center min-w-0">
            <span className={`w-1.5 h-1.5 rounded-full mr-2.5 flex-shrink-0 ${markerToneClass}`} />
            <span
              title={medication}
              className={`text-sm font-semibold min-w-0 truncate ${
                tone === 'danger'
                  ? 'text-dark-200 line-through opacity-75'
                  : tone === 'success'
                    ? 'text-dark-100'
                    : 'text-dark-300'
              }`}
            >
              {medication}
            </span>
          </div>

          <span
            className={`text-xs font-medium text-dark-400 text-right whitespace-nowrap ${
              showDate ? '' : 'opacity-0 select-none'
            }`}
            aria-hidden={!showDate}
          >
            {showDate ? dateText : 'No date'}
          </span>
        </div>
      );
    });
  };

  return (
    <div className="card p-6">
      <h3 className="text-lg font-semibold text-white mb-4">
        Medication Changes
      </h3>

      <div className="space-y-5">
        {/* Started Medications */}
        <div>
          <div className="flex items-center space-x-2 mb-2.5">
            <Plus className="w-4 h-4 text-green-400" />
            <h4 className="text-sm font-medium text-green-400">
              Started ({started.length})
            </h4>
          </div>
          <div className="ml-1 pr-1">
            {renderMedicationRows({
              medications: started,
              dateMap: startedDates,
              emptyText: 'No started medications',
              tone: 'success',
            })}
          </div>
        </div>

        {/* Stopped Medications */}
        <div>
          <div className="flex items-center space-x-2 mb-2.5">
            <Minus className="w-4 h-4 text-red-400" />
            <h4 className="text-sm font-medium text-red-400">
              Stopped ({stopped.length})
            </h4>
          </div>
          <div className="ml-1 pr-1">
            {renderMedicationRows({
              medications: stopped,
              dateMap: stoppedDates,
              emptyText: 'No stopped medications',
              tone: 'danger',
            })}
          </div>
        </div>

        {/* Continued Medications */}
        <div>
          <div className="flex items-center space-x-2 mb-2.5">
            <CheckCircle className="w-4 h-4 text-dark-400" />
            <h4 className="text-sm font-medium text-dark-300">
              Continued ({continued.length})
            </h4>
          </div>
          <div className="ml-1 pr-1">
            {renderMedicationRows({
              medications: continued,
              dateMap: {},
              emptyText: 'No continued medications',
              tone: 'neutral',
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
