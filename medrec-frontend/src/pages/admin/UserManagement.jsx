import { useCallback, useEffect, useMemo, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { adminAPI } from '../../api/api';
import LoadingSpinner from '../../components/LoadingSpinner';
import EmptyState from '../../components/EmptyState';
import UserFilters from '../../components/admin/UserFilters';
import UserTable from '../../components/admin/UserTable';
import UserFormModal from '../../components/admin/UserFormModal';
import Pagination from '../../components/admin/Pagination';
import { showErrorToast, showSuccessToast } from '../../utils/errorHandler';

const UserManagement = () => {
  const [users, setUsers] = useState([]);
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total_pages: 1, total: 0 });
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ search: '', role: '', status: '' });
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);

  const loadUsers = useCallback(async (overridePage) => {
    setLoading(true);
    try {
      const response = await adminAPI.listUsers({
        page: overridePage || meta.page,
        page_size: meta.page_size,
        search: filters.search || undefined,
        role: filters.role || undefined,
        status: filters.status || undefined,
      });
      setUsers(response.data.items || []);
      setMeta({
        page: response.data.page,
        page_size: response.data.page_size,
        total_pages: response.data.total_pages,
        total: response.data.total,
      });
    } catch (error) {
      showErrorToast(error, 'Failed to load users');
    } finally {
      setLoading(false);
    }
  }, [filters, meta.page, meta.page_size]);

  useEffect(() => {
    const timeout = setTimeout(() => {
      loadUsers(1);
    }, 300);

    return () => clearTimeout(timeout);
  }, [filters, loadUsers]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const pageInfo = useMemo(() => ({
    page: meta.page,
    totalPages: meta.total_pages,
  }), [meta.page, meta.total_pages]);

  const handlePageChange = (page) => {
    loadUsers(page);
  };

  const handleCreate = () => {
    setEditingUser(null);
    setIsModalOpen(true);
  };

  const handleEdit = (user) => {
    setEditingUser(user);
    setIsModalOpen(true);
  };

  const handleToggleStatus = async (user) => {
    const nextStatus = user.status === 'active' ? 'disabled' : 'active';
    try {
      await adminAPI.updateUserStatus(user.username, { status: nextStatus });
      showSuccessToast(`User ${user.username} is now ${nextStatus}`);
      loadUsers();
    } catch (error) {
      showErrorToast(error, 'Failed to update user status');
    }
  };

  const handleSubmit = async (payload) => {
    try {
      if (editingUser) {
        await adminAPI.updateUser(editingUser.username, { role: payload.role });
        showSuccessToast('User updated');
      } else {
        await adminAPI.createUser({
          username: payload.username,
          password: payload.password,
          role: payload.role,
          status: payload.status,
        });
        showSuccessToast('User created');
      }
      setIsModalOpen(false);
      setEditingUser(null);
      loadUsers();
    } catch (error) {
      showErrorToast(error, 'Failed to save user');
    }
  };

  return (
    <div className="space-y-6">
      <div className="card p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">User Management</h1>
          <p className="text-dark-300">Manage clinician and admin accounts</p>
        </div>
        <button className="btn-primary inline-flex items-center justify-center gap-2 w-full sm:w-auto" onClick={handleCreate}>
          <UserPlus className="w-4 h-4" />
          Create User
        </button>
      </div>

      <UserFilters filters={filters} onChange={setFilters} />

      {loading ? (
        <div className="card p-10">
          <LoadingSpinner size="lg" message="Loading users..." />
        </div>
      ) : users.length === 0 ? (
        <EmptyState
          title="No users found"
          description="Try adjusting your search or filters."
        />
      ) : (
        <>
          <UserTable users={users} onEdit={handleEdit} onToggleStatus={handleToggleStatus} />
          <Pagination page={pageInfo.page} totalPages={pageInfo.totalPages} onPageChange={handlePageChange} />
        </>
      )}

      <UserFormModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleSubmit}
        initialValues={editingUser}
      />
    </div>
  );
};

export default UserManagement;
