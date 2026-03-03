const UserTable = ({ users, onEdit, onToggleStatus }) => {
  return (
    <div className="card p-0 overflow-hidden">
      <table className="w-full text-left">
        <thead className="bg-dark-800">
          <tr className="text-xs text-dark-400 uppercase">
            <th className="px-4 py-3">UserName</th>
            <th className="px-4 py-3">Role</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Created</th>
            <th className="px-4 py-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody>
          {users.map((user) => (
            <tr key={user.username} className="border-t border-dark-700/60">
              <td className="px-4 py-3 text-sm text-white">{user.username}</td>
              <td className="px-4 py-3 text-sm text-dark-200 capitalize">{user.role}</td>
              <td className="px-4 py-3 text-sm">
                <span
                  className={
                    user.status === 'active'
                      ? 'badge-low'
                      : 'badge-high'
                  }
                >
                  {user.status}
                </span>
              </td>
              <td className="px-4 py-3 text-sm text-dark-300">
                {new Date(user.created_at).toLocaleDateString()}
              </td>
              <td className="px-4 py-3 text-sm text-right space-x-2">
                <button
                  className="btn-secondary"
                  onClick={() => onEdit(user)}
                >
                  Edit
                </button>
                <button
                  className={user.status === 'active' ? 'btn-danger' : 'btn-primary'}
                  onClick={() => onToggleStatus(user)}
                >
                  {user.status === 'active' ? 'Disable' : 'Enable'}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default UserTable;
