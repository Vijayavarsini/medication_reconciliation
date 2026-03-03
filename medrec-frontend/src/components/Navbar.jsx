import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useLocation, useNavigate } from 'react-router-dom';
import { LogOut, User, Bell } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { ddiAlertsAPI } from '../api/api';

const formatLocalDateTime = (value) => {
  if (!value) {
    return 'Unknown date/time';
  }

  const normalized =
    typeof value === 'string' && !/([zZ]|[+-]\d{2}:?\d{2})$/.test(value.trim())
      ? `${value.trim()}Z`
      : value;

  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? 'Unknown date/time' : parsed.toLocaleString();
};

const Navbar = ({ hideActionIcons = false }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const bellButtonRef = useRef(null);
  const dropdownPanelRef = useRef(null);
  const [isBellOpen, setIsBellOpen] = useState(false);
  const [loadingNotifications, setLoadingNotifications] = useState(false);
  const [doctorNotifications, setDoctorNotifications] = useState([]);
  const [dropdownStyle, setDropdownStyle] = useState({ top: 0, left: 0, width: 384, maxHeight: 420 });

  const isDoctor = user?.role === 'doctor';
  const currentPath = (location?.pathname || '').replace(/\/+$/, '');
  const isPatientDashboardPage = currentPath === '/patient/dashboard';
  const hideIcons = hideActionIcons || isPatientDashboardPage;

  const fetchDoctorNotifications = async () => {
    if (!isDoctor) {
      setDoctorNotifications([]);
      return;
    }

    try {
      setLoadingNotifications(true);
      const response = await ddiAlertsAPI.getMyEscalations();
      const notifications = response?.data?.notifications || [];
      setDoctorNotifications(notifications);
    } catch {
      setDoctorNotifications([]);
    } finally {
      setLoadingNotifications(false);
    }
  };

  const updateDropdownPosition = () => {
    const triggerRect = bellButtonRef.current?.getBoundingClientRect();

    if (!triggerRect) {
      return;
    }

    const viewportPadding = 12;
    const panelWidth = Math.min(384, Math.max(280, window.innerWidth - viewportPadding * 2));
    const preferredLeft = triggerRect.right - panelWidth;
    const left = Math.min(
      Math.max(viewportPadding, preferredLeft),
      window.innerWidth - panelWidth - viewportPadding,
    );
    const top = triggerRect.bottom + 8;
    const maxHeight = Math.max(180, window.innerHeight - top - viewportPadding);

    setDropdownStyle({ top, left, width: panelWidth, maxHeight });
  };

  useEffect(() => {
    fetchDoctorNotifications();

    if (!isDoctor) {
      return undefined;
    }

    const intervalId = setInterval(fetchDoctorNotifications, 30000);
    return () => clearInterval(intervalId);
  }, [isDoctor]);

  useEffect(() => {
    const handleClickOutside = (event) => {
      const targetNode = event.target;
      const clickedBell = bellButtonRef.current?.contains(targetNode);
      const clickedPanel = dropdownPanelRef.current?.contains(targetNode);

      if (!clickedBell && !clickedPanel) {
        setIsBellOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    if (!isBellOpen) {
      return undefined;
    }

    updateDropdownPosition();

    const handlePositionUpdate = () => updateDropdownPosition();
    window.addEventListener('resize', handlePositionUpdate);
    window.addEventListener('scroll', handlePositionUpdate, true);

    return () => {
      window.removeEventListener('resize', handlePositionUpdate);
      window.removeEventListener('scroll', handlePositionUpdate, true);
    };
  }, [isBellOpen]);

  useEffect(() => {
    setIsBellOpen(false);
  }, [location?.pathname]);

  const handleBellClick = async () => {
    const nextOpenState = !isBellOpen;
    setIsBellOpen(nextOpenState);

    if (nextOpenState && isDoctor) {
      await fetchDoctorNotifications();
    }
  };

  const handleNotificationClick = (notification) => {
    setIsBellOpen(false);
    navigate(`/patient/${notification.subject_id}/${notification.hadm_id}`);
  };

  return (
    <nav className="h-16 bg-gradient-to-r from-dark-700/90 via-dark-800/88 to-dark-700/90 backdrop-blur border-b border-dark-500/70 px-3 sm:px-5 lg:px-6 flex items-center justify-between shadow-card">
      {/* Left Section - Page Title */}
      <div className="flex items-center space-x-4 min-w-0">
        <h2 className="text-sm sm:text-base lg:text-lg font-semibold text-white truncate">
          Clinical Decision Support System
        </h2>
      </div>

      {/* Right Section - User Menu */}
      <div className="flex items-center space-x-2 sm:space-x-3 lg:space-x-4">
        {!hideIcons && (
          <>
            {/* Notifications */}
            <div className="relative">
              <button
                ref={bellButtonRef}
                onClick={handleBellClick}
                className="p-2 text-dark-200 hover:text-white hover:bg-dark-600/85 border border-transparent hover:border-dark-400/50 rounded-xl transition-colors relative"
              >
                <Bell className="w-5 h-5" />
                {isDoctor && doctorNotifications.length > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 bg-red-500 text-white text-[10px] rounded-full flex items-center justify-center">
                    {doctorNotifications.length > 99 ? '99+' : doctorNotifications.length}
                  </span>
                )}
              </button>
            </div>

            {isDoctor &&
              isBellOpen &&
              typeof document !== 'undefined' &&
              createPortal(
                <div
                  ref={dropdownPanelRef}
                  className="fixed overflow-y-auto bg-gradient-to-b from-dark-700 to-dark-800 border border-dark-500/70 rounded-xl shadow-card z-[80]"
                  style={{
                    top: `${dropdownStyle.top}px`,
                    left: `${dropdownStyle.left}px`,
                    width: `${dropdownStyle.width}px`,
                    maxHeight: `${dropdownStyle.maxHeight}px`,
                  }}
                >
                  <div className="px-4 py-3 border-b border-dark-500/70 flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">Pending DDI Escalations</h3>
                    <span className="text-xs text-dark-300">{doctorNotifications.length}</span>
                  </div>

                  {loadingNotifications ? (
                    <div className="px-4 py-6 text-sm text-dark-200">Loading notifications...</div>
                  ) : doctorNotifications.length === 0 ? (
                    <div className="px-4 py-6 text-sm text-dark-300">No pending DDI escalations.</div>
                  ) : (
                    <div>
                      {doctorNotifications.map((notification) => (
                        <button
                          key={notification.notification_id}
                          onClick={() => handleNotificationClick(notification)}
                          className="w-full text-left px-4 py-3 border-b border-dark-500/60 hover:bg-dark-600/80 transition-colors"
                        >
                          <div className="flex items-center justify-between mb-1">
                            <p className="text-sm font-medium text-white">
                              {notification.drug_a} + {notification.drug_b}
                            </p>
                            <span className="text-[10px] px-2 py-0.5 rounded-full bg-orange-500/20 text-orange-300">
                              {notification.severity}
                            </span>
                          </div>
                          <p className="text-xs text-dark-200">
                            Patient {notification.subject_id} • Admission {notification.hadm_id}
                          </p>
                          <p className="text-[11px] text-dark-300 mt-1">
                            Escalated {formatLocalDateTime(notification.escalated_at)}
                          </p>
                        </button>
                      ))}
                    </div>
                  )}
                </div>,
                document.body,
              )}

          </>
        )}

        {/* User Info */}
        <div className="flex items-center space-x-2 sm:space-x-3 px-2.5 sm:px-3 py-1.5 sm:py-2 bg-dark-600/80 rounded-xl border border-dark-500/80">
          <div className="flex items-center justify-center w-8 h-8 bg-primary-400/15 rounded-full">
            <User className="w-4 h-4 text-primary-300" />
          </div>
          <div className="hidden md:block">
            <p className="text-sm font-medium text-white">{user?.username || 'User'}</p>
            <p className="text-xs text-dark-300 capitalize">{user?.role || 'Unknown'}</p>
          </div>
        </div>

        {/* Logout Button */}
        <button
          onClick={logout}
          className="flex items-center space-x-2 px-3 sm:px-4 py-2 bg-red-500/10 hover:bg-red-500/20 text-red-300 rounded-xl transition-colors border border-red-500/30"
          title="Logout"
        >
          <LogOut className="w-4 h-4" />
          <span className="hidden md:inline text-sm font-medium">Logout</span>
        </button>
      </div>
    </nav>
  );
};

export default Navbar;
