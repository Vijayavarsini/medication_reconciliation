import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';

const PatientSearchPage = () => {
  const [subjectId, setSubjectId] = useState('');
  const [hadmId, setHadmId] = useState('');
  const navigate = useNavigate();

  const handleSubmit = (event) => {
    event.preventDefault();
    if (subjectId && hadmId) {
      navigate(`/patient/${subjectId}/${hadmId}`);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white mb-2">Patient Search</h1>
        <p className="text-dark-300">Find a patient admission to view reconciliation details.</p>
      </div>

      <div className="card p-6">
        <form onSubmit={handleSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="label">Subject ID</label>
            <input
              type="number"
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              placeholder="e.g., 10004235"
              className="input-field w-full"
              required
            />
          </div>
          <div>
            <label className="label">Hospital Admission ID (HADM_ID)</label>
            <input
              type="number"
              value={hadmId}
              onChange={(e) => setHadmId(e.target.value)}
              placeholder="e.g., 24181354"
              className="input-field w-full"
              required
            />
          </div>
          <div className="flex items-end">
            <button type="submit" className="btn-primary">
              <Search className="w-4 h-4 mr-2" />
              Search
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default PatientSearchPage;
