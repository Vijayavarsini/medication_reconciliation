import { Link, useLocation } from 'react-router-dom';
import { 
  LayoutDashboard, 
  Users, 
  Clock, 
  Heart,
  Menu,
  X
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useState } from 'react';
import clsx from 'clsx';

const Sidebar = () => {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const { user } = useAuth();
  const location = useLocation();

  // Role-based navigation items
  const getNavigationItems = () => {
    const role = user?.role;

    const commonItems = [
      {
        name: 'Dashboard',
        icon: LayoutDashboard,
        path: `/${role}/dashboard`,
        roles: ['doctor', 'pharmacist', 'admin'],
      },
    ];

    const roleSpecificItems = [
      {
        name: 'Patient Search',
        icon: Users,
        path: '/patients',
        roles: ['doctor', 'pharmacist'],
      },
      {
        name: 'User Management',
        icon: Users,
        path: '/admin/users',
        roles: ['admin'],
      },
      {
        name: 'Timeline',
        icon: Clock,
        path: '/timeline',
        roles: ['doctor'],
      },
      {
        name: 'My Medications',
        icon: Heart,
        path: '/patient/dashboard',
        roles: [],
      },
    ];

    return [...commonItems, ...roleSpecificItems].filter((item) =>
      item.roles.includes(role)
    );
  };

  const navItems = getNavigationItems();

  const isActive = (path) => {
    return location.pathname === path || location.pathname.startsWith(path + '/');
  };

  return (
    <>
      {/* Mobile Toggle Button */}
      <button
        onClick={() => setIsCollapsed(!isCollapsed)}
        className="lg:hidden fixed top-4 left-4 z-50 p-2.5 bg-dark-700/90 backdrop-blur rounded-xl border border-dark-500/70 shadow-card"
      >
        {isCollapsed ? (
          <Menu className="w-5 h-5 text-white" />
        ) : (
          <X className="w-5 h-5 text-white" />
        )}
      </button>

      {/* Sidebar */}
      <aside
        className={clsx(
          'fixed top-0 left-0 h-full bg-gradient-to-b from-dark-700/95 to-dark-800/92 backdrop-blur border-r border-dark-500/70 transition-all duration-300 z-40 shadow-card',
          isCollapsed ? '-translate-x-full lg:translate-x-0 lg:w-20' : 'w-64',
          'lg:translate-x-0'
        )}
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="flex items-center justify-center h-16 border-b border-dark-500/70 px-3">
            {!isCollapsed ? (
              <div className="flex items-center space-x-2">
                <div className="w-9 h-9 bg-primary-500 rounded-xl flex items-center justify-center shadow-card">
                  <Heart className="w-5 h-5 text-white" />
                </div>
                <span className="text-lg font-bold text-white">MedRec</span>
              </div>
            ) : (
              <Heart className="w-6 h-6 text-primary-500" />
            )}
          </div>

          {/* Navigation */}
          <nav className="flex-1 px-3 py-5 space-y-1.5 overflow-y-auto">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.path);

              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={clsx(
                    'flex items-center px-3 py-2.5 rounded-xl transition-all duration-200',
                    active
                      ? 'bg-primary-400/18 text-primary-200 border border-primary-300/45 shadow-card'
                      : 'text-dark-200 hover:bg-dark-600/80 hover:text-white border border-transparent hover:border-dark-400/50',
                    isCollapsed ? 'justify-center' : 'space-x-3'
                  )}
                  title={isCollapsed ? item.name : ''}
                >
                  <Icon className={clsx('flex-shrink-0', isCollapsed ? 'w-5 h-5' : 'w-5 h-5')} />
                  {!isCollapsed && (
                    <span className="font-medium text-sm">{item.name}</span>
                  )}
                </Link>
              );
            })}
          </nav>

          {/* Role Badge */}
          {!isCollapsed && (
            <div className="p-4 border-t border-dark-700">
              <div className="flex items-center space-x-2 px-3 py-2 bg-dark-600/75 rounded-xl border border-dark-500/80">
                <div className="w-2 h-2 bg-primary-400 rounded-full animate-pulse" />
                <div className="flex-1">
                  <p className="text-xs text-dark-300">Role</p>
                  <p className="text-sm font-medium text-white capitalize">
                    {user?.role || 'Unknown'}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* Mobile Overlay */}
      {!isCollapsed && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setIsCollapsed(true)}
        />
      )}
    </>
  );
};

export default Sidebar;
