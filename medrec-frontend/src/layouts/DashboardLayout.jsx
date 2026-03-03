import Sidebar from '../components/Sidebar';
import Navbar from '../components/Navbar';

/**
 * Dashboard Layout Component
 * Wraps all authenticated pages with sidebar and navbar
 */
const DashboardLayout = ({ children, hideTopIcons = false }) => {
  return (
    <div className="flex h-screen bg-dark-900 overflow-hidden">
      {/* Sidebar */}
      <Sidebar />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col lg:ml-64 overflow-hidden min-w-0">
        {/* Top Navbar */}
        <Navbar hideActionIcons={hideTopIcons} />

        {/* Page Content */}
        <main className="flex-1 overflow-y-auto px-3 py-4 sm:px-5 sm:py-5 lg:px-8 lg:py-7">
          <div className="max-w-7xl mx-auto w-full">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
};

export default DashboardLayout;
