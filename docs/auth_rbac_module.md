# Authentication & RBAC Module

## Stack
- Backend: FastAPI + MongoDB + JWT
- Frontend Auth UI: HTML5 + CSS3 + Vanilla JavaScript
- Password hashing: bcrypt via passlib

## MongoDB Schema Design

### users collection
```json
{
  "_id": "ObjectId",
  "username": "string (unique)",
  "password": "bcrypt hash",
  "role": "patient | doctor | pharmacist | admin",
  "approval_status": "pending | approved",
  "approved_by": "string | null",
  "approved_at": "datetime | null",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

### sessions collection
```json
{
  "_id": "ObjectId",
  "session_id": "uuid",
  "username": "string",
  "role": "patient | doctor | pharmacist | admin",
  "access_jti": "string",
  "refresh_jti": "string",
  "refresh_token_hash": "bcrypt hash",
  "created_at": "datetime",
  "updated_at": "datetime",
  "expires_at": "datetime",
  "revoked": "boolean",
  "revoked_at": "datetime | null"
}
```

## API Endpoints

### Public
- `POST /auth/signup` - create account
- `POST /auth/register` - alias for signup (compatibility)
- `POST /auth/login` - username/password login and session creation
- `POST /auth/refresh` - rotate access+refresh tokens

### Authenticated
- `POST /auth/logout` - revoke current session
- `GET /auth/me` - current user profile

### Admin only
- `GET /auth/pending-clinicians` - list pending doctor/pharmacist accounts
- `POST /auth/approve/{username}` - approve clinician account

## Approval Rules
- `doctor` and `pharmacist` users are created with `approval_status = pending`
- `patient` and `admin` users are created with `approval_status = approved`
- Pending users cannot log in

## Role Protection Middleware
- RBAC is enforced through `require_role([...])` dependency in backend routes.
- Authentication validates:
  - access token signature/expiry
  - token type (`access`)
  - active, non-revoked MongoDB session
  - account approval status

## Frontend Auth UI
- `medrec-frontend/public/auth/login.html`
- `medrec-frontend/public/auth/signup.html`
- `medrec-frontend/public/auth/auth.js`
- `medrec-frontend/public/auth/styles.css`

## Admin Bootstrap
Create first admin account:

```powershell
python backend/scripts/seed_admin.py
```

Or use env vars:
- `BOOTSTRAP_ADMIN_USERNAME`
- `BOOTSTRAP_ADMIN_PASSWORD`
