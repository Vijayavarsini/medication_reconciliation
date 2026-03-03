# Medication Reconciliation Frontend

A production-ready React frontend for Clinical Decision Support System (CDSS) focused on medication reconciliation.

## 🚀 Tech Stack

- **React 19** - UI framework
- **Vite** - Build tool and dev server
- **React Router** - Client-side routing
- **Tailwind CSS** - Utility-first styling
- **Axios** - HTTP client
- **Lucide React** - Icon library
- **React Toastify** - Toast notifications

## 📁 Project Structure

```
src/
├── api/
│   └── api.js                 # Axios configuration & API endpoints
├── components/
│   ├── AlertOverrideModal.jsx # Modal for overriding alerts
│   ├── DDIAlertCard.jsx       # Drug-drug interaction alert card
│   ├── DuplicateAlertCard.jsx # Duplicate therapy alert card
│   ├── EmptyState.jsx         # Empty state component
│   ├── LoadingSpinner.jsx     # Loading indicator
│   ├── MedicationChangeCard.jsx # Medication changes display
│   ├── Navbar.jsx             # Top navigation bar
│   ├── ProtectedRoute.jsx     # Route protection wrapper
│   ├── RiskBadge.jsx          # Risk level badge
│   └── Sidebar.jsx            # Side navigation
├── contexts/
│   └── AuthContext.jsx        # Authentication context & hooks
├── layouts/
│   └── DashboardLayout.jsx    # Main dashboard layout
├── pages/
│   ├── AdminDashboard.jsx     # Admin dashboard
│   ├── DoctorDashboard.jsx    # Doctor dashboard
│   ├── Login.jsx              # Login page
│   ├── PatientDashboard.jsx   # Patient dashboard
│   ├── PatientDetail.jsx      # Patient reconciliation detail
│   ├── PatientTimeline.jsx    # Patient medication timeline
│   └── PharmacistDashboard.jsx # Pharmacist dashboard
├── utils/
│   └── errorHandler.js        # Error handling utilities
├── App.jsx                    # Main app component & routing
└── main.jsx                   # App entry point
```

## 🎨 Features

### Authentication
- Role-based login (doctor, pharmacist, admin, patient)
- JWT token storage in localStorage
- Auto-redirect based on user role
- Protected routes with role validation

### Doctor Dashboard
- High-risk patients overview
- Patient search by Subject ID + Admission ID
- Quick stats: risk patients, DDI alerts, reviewed patients
- Direct navigation to patient details

### Pharmacist Dashboard
- Alert review table across all patients
- Risk level filtering (High/Medium/Low)
- Alert count and status tracking
- Direct override capabilities

### Admin Dashboard
- System statistics overview
- Audit log viewing
- User management (placeholder)
- System health monitoring

### Patient Dashboard
- View own medications
- Risk score and factors
- Educational information
- Safety tips

### Patient Detail View
- Complete medication reconciliation
- Medication changes (started/stopped/continued)
- Drug-drug interaction alerts
- Therapeutic duplication alerts
- Override alert functionality (for authorized roles)
- Risk scoring with detailed factors

### Patient Timeline
- Chronological medication history
- Risk score trends across admissions
- DDI count tracking
- Summary statistics

## 🔐 Authentication

### User Roles
- `doctor` - Full access to patients, alerts, timeline
- `pharmacist` - Alert management, patient viewing
- `admin` - System administration, audit logs
- `patient` - View own medications only

### Login
Default endpoint: `POST http://127.0.0.1:8000/auth/login`

Request body (form-encoded):
```
username=your_username
password=your_password
```

Response:
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer"
}
```

## 🛠️ Setup & Installation

### Prerequisites
- Node.js 18+ and npm
- Backend API running on `http://127.0.0.1:8000`

### Installation

```bash
# Navigate to frontend directory
cd medrec-frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The app will be available at `http://localhost:5173`

### Build for Production

```bash
npm run build
```

## 🎨 Theme & Styling

### Color Palette
- **Primary (Teal)**: `#14b8a6` - Accent color for buttons, links
- **Dark Background**: `#0f172a` - Main background
- **Card Background**: `#1e293b` - Card/component background
- **Text**: `#f8fafc` - Primary text
- **Risk Colors**:
  - Low: `#10b981` (green)
  - Medium: `#f59e0b` (amber)
  - High: `#ef4444` (red)

### Custom Tailwind Classes
- `.card` - Standard card with shadow and border
- `.card-hover` - Card with hover effect
- `.btn-primary` - Primary action button
- `.btn-secondary` - Secondary button
- `.btn-danger` - Danger/delete button
- `.input-field` - Form input styling
- `.badge-low/medium/high` - Risk level badges

## 📡 API Integration

### Base URL
```javascript
const baseURL = "http://127.0.0.1:8000";
```

### Available Endpoints

#### Authentication
- `POST /auth/login` - User login
- `POST /auth/register` - User registration

#### Reconciliation
- `GET /reconciliation/{subject_id}/{hadm_id}` - Get patient reconciliation

#### Dashboard
- `GET /dashboard/high-risk` - Get high-risk patients
- `GET /dashboard/audit-logs` - Get audit logs (admin only)

#### Alerts
- `POST /alerts/override` - Override an alert

#### Timeline
- `GET /timeline/{subject_id}` - Get patient timeline

#### Patients
- `GET /patients/` - List all patients

### Request Interceptor
All authenticated requests automatically include:
```
Authorization: Bearer {token}
```

### Response Interceptor
- Handles 401 errors with auto-logout
- Displays error toasts for failed requests

## 🧪 Testing

### Manual Testing Checklist

1. **Login Flow**
   - [ ] Login with valid credentials
   - [ ] Login with invalid credentials (should show error)
   - [ ] Auto-redirect based on role
   - [ ] Token stored in localStorage

2. **Doctor Dashboard**
   - [ ] High-risk patients table loads
   - [ ] Patient search works
   - [ ] Navigation to patient detail works
   - [ ] Stats display correctly

3. **Patient Detail**
   - [ ] Reconciliation data loads
   - [ ] Risk badge displays correctly
   - [ ] Medication changes show properly
   - [ ] DDI alerts render
   - [ ] Duplicate alerts render
   - [ ] Override modal opens and submits

4. **Navigation**
   - [ ] Sidebar links work
   - [ ] Role-based menu items display
   - [ ] Logout works
   - [ ] Protected routes block unauthorized access

5. **Responsive Design**
   - [ ] Mobile view renders correctly
   - [ ] Sidebar collapses on mobile
   - [ ] Tables are scrollable
   - [ ] Forms are usable on small screens

## 🔧 Configuration

### Environment Variables
Create `.env` file in project root:
```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Update `src/api/api.js`:
```javascript
const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
});
```

## 📝 Development Guidelines

### Component Structure
- Use functional components with hooks
- Keep components small and focused
- Extract reusable logic into custom hooks
- Use JSDoc for type documentation

### Styling
- Use Tailwind utility classes
- Keep responsive design in mind
- Follow the established color palette
- Use custom components classes for consistency

### State Management
- Context API for global auth state
- Local state for component-specific data
- No prop drilling - use context when needed

### Error Handling
- Always wrap API calls in try-catch
- Use `showErrorToast` for user-facing errors
- Log errors to console for debugging

## 🚀 Deployment

### Production Build
```bash
npm run build
```

### Preview Production Build
```bash
npm run preview
```

### Deploy to Vercel/Netlify
1. Connect repository
2. Set build command: `npm run build`
3. Set publish directory: `dist`
4. Add environment variables

## 📚 Additional Resources

- [React Documentation](https://react.dev)
- [Tailwind CSS](https://tailwindcss.com)
- [React Router](https://reactrouter.com)
- [Vite](https://vitejs.dev)

## 🤝 Contributing

1. Follow the existing code style
2. Write descriptive commit messages
3. Test thoroughly before submitting
4. Update documentation as needed

## 📄 License

MIT License - See LICENSE file for details
