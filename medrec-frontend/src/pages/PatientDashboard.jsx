import { useEffect, useState } from 'react';
import { Pill, Info } from 'lucide-react';
import { dashboardAPI } from '../api/api';
import LoadingSpinner from '../components/LoadingSpinner';
import { showErrorToast } from '../utils/errorHandler';

export default function PatientDashboard() {
  const [dashboardData, setDashboardData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchPatientDashboard = async () => {
      try {
        const dashboardResponse = await dashboardAPI.getPatientDashboard();
        setDashboardData(dashboardResponse.data);
      } catch (error) {
        showErrorToast(error, 'Failed to load patient dashboard');
      } finally {
        setLoading(false);
      }
    };

    fetchPatientDashboard();
  }, []);

  const patientData = dashboardData || {
    medications: [],
    show_cleaned_medications: false,
    has_accepted_alerts: false,
    has_overridden_alerts: false,
  };

  const showCleanedMedications = typeof patientData?.show_cleaned_medications === 'boolean'
    ? patientData.show_cleaned_medications
    : Boolean(patientData?.has_overridden_alerts) && !Boolean(patientData?.has_accepted_alerts);

  const showReviewMessage = !showCleanedMedications;

  if (loading) {
    return (
      <div className="card p-10">
        <LoadingSpinner size="lg" message="Loading your medication dashboard..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Current Medications */}
      <div className="card p-6">
        <h2 className="text-xl font-semibold text-white mb-4 flex items-center space-x-2">
          <Pill className="w-5 h-5 text-primary-500" />
          <span>Current Medications</span>
        </h2>
        {showReviewMessage ? (
          <div className="p-4 bg-blue-500/5 border border-blue-500/20 rounded-lg">
            <div className="flex items-start space-x-3">
              <Info className="w-5 h-5 text-blue-400 flex-shrink-0 mt-0.5" />
              <p className="text-sm text-blue-200">
                prescription is being reviewed
              </p>
            </div>
          </div>
        ) : patientData.medications.length === 0 ? (
          <p className="text-sm text-dark-400">No active medications found for this admission.</p>
        ) : (
          <div className="space-y-3">
            {patientData.medications.map((medication, index) => (
              <div
                key={`${medication}-${index}`}
                className="p-4 bg-dark-900/50 rounded-lg border border-dark-700 hover:border-primary-500/30 transition-colors"
              >
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 bg-primary-500/10 rounded-lg flex items-center justify-center flex-shrink-0">
                    <Pill className="w-5 h-5 text-primary-400" />
                  </div>
                  <div className="flex-1">
                    <p className="text-white font-medium">{medication}</p>
                    <p className="text-xs text-dark-400 mt-0.5">
                      Prescription active
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Educational Section */}
      <div className="card p-6 bg-gradient-to-br from-primary-500/5 to-purple-500/5 border-primary-500/20">
        <h2 className="text-xl font-semibold text-white mb-4">
          💡 Medication Safety Tips
        </h2>
        <div className="space-y-3 text-sm text-dark-200">
          <p className="flex items-start space-x-2">
            <span className="text-primary-400 font-bold">1.</span>
            <span>
              Always take medications as prescribed by your healthcare provider
            </span>
          </p>
          <p className="flex items-start space-x-2">
            <span className="text-primary-400 font-bold">2.</span>
            <span>
              Inform your doctor about all medications, including over-the-counter drugs
            </span>
          </p>
          <p className="flex items-start space-x-2">
            <span className="text-primary-400 font-bold">3.</span>
            <span>
              Never stop taking prescribed medications without consulting your doctor
            </span>
          </p>
          <p className="flex items-start space-x-2">
            <span className="text-primary-400 font-bold">4.</span>
            <span>
              Report any unusual side effects to your healthcare team immediately
            </span>
          </p>
        </div>
      </div>
    </div>
  );
}
