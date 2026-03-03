import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Clock } from 'lucide-react';

const TimelineSearchPage = () => {
  const [subjectId, setSubjectId] = useState('');
  const navigate = useNavigate();

  const handleSubmit = (event) => {
    event.preventDefault();
    if (subjectId) {
      navigate(`/timeline/${subjectId}`);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white mb-2">Patient Timeline</h1>
        <p className="text-dark-300">View longitudinal risk and reconciliation activity.</p>
      </div>

      <div className="card p-6">
        <form onSubmit={handleSubmit} className="grid grid-cols-1 md:grid-cols-2 gap-4">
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
          <div className="flex items-end">
            <button type="submit" className="btn-primary">
              <Clock className="w-4 h-4 mr-2" />
              View Timeline
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default TimelineSearchPage;
