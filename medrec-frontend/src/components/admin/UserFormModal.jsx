import { useEffect, useState } from 'react';

const ROLE_OPTIONS = [
  { value: 'admin', label: 'Admin' },
  { value: 'doctor', label: 'Doctor' },
  { value: 'pharmacist', label: 'Pharmacist' },
];

const STATUS_OPTIONS = [
  { value: 'active', label: 'Active' },
  { value: 'disabled', label: 'Disabled' },
];

const UserFormModal = ({ isOpen, onClose, onSubmit, initialValues }) => {
  const [formState, setFormState] = useState({
    username: '',
    password: '',
    role: 'doctor',
    status: 'active',
  });

  useEffect(() => {
    if (initialValues) {
      setFormState({
        username: initialValues.username || '',
        password: '',
        role: initialValues.role || 'doctor',
        status: initialValues.status || 'active',
      });
    } else {
      setFormState({
        username: '',
        password: '',
        role: 'doctor',
        status: 'active',
      });
    }
  }, [initialValues]);

  if (!isOpen) {
    return null;
  }

  const isEdit = Boolean(initialValues);

  const handleChange = (key, value) => {
    setFormState((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    onSubmit(formState);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div className="card p-6 w-full max-w-lg">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-white">
            {isEdit ? 'Edit User' : 'Create User'}
          </h3>
          <button className="text-dark-300" onClick={onClose}>
            ✕
          </button>
        </div>
        <form className="space-y-4" onSubmit={handleSubmit}>
          <div>
            <label className="label">UserName</label>
            <input
              className="input-field w-full"
              value={formState.username}
              onChange={(event) => handleChange('username', event.target.value)}
              disabled={isEdit}
              required
            />
          </div>

          {!isEdit && (
            <div>
              <label className="label">Password</label>
              <input
                type="password"
                className="input-field w-full"
                value={formState.password}
                onChange={(event) => handleChange('password', event.target.value)}
                required
              />
            </div>
          )}

          <div>
            <label className="label">Role</label>
            <select
              className="input-field w-full"
              value={formState.role}
              onChange={(event) => handleChange('role', event.target.value)}
            >
              {ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {!isEdit && (
            <div>
              <label className="label">Status</label>
              <select
                className="input-field w-full"
                value={formState.status}
                onChange={(event) => handleChange('status', event.target.value)}
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="flex items-center justify-end gap-3">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary">
              {isEdit ? 'Save Changes' : 'Create User'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default UserFormModal;
