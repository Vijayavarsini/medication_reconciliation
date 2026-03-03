const UserFilters = ({ filters, onChange }) => {
  return (
    <div className="card p-4 flex flex-col lg:flex-row lg:items-center gap-4">
      <input
        type="text"
        className="input-field w-full lg:w-1/3"
        placeholder="Search by username"
        value={filters.search}
        onChange={(event) => onChange({ ...filters, search: event.target.value })}
      />

      <select
        className="input-field w-full lg:w-1/4"
        value={filters.role}
        onChange={(event) => onChange({ ...filters, role: event.target.value })}
      >
        <option value="">All Roles</option>
        <option value="admin">Admin</option>
        <option value="doctor">Doctor</option>
        <option value="pharmacist">Pharmacist</option>
      </select>

      <select
        className="input-field w-full lg:w-1/4"
        value={filters.status}
        onChange={(event) => onChange({ ...filters, status: event.target.value })}
      >
        <option value="">All Status</option>
        <option value="active">Active</option>
        <option value="disabled">Disabled</option>
      </select>
    </div>
  );
};

export default UserFilters;
