"""
Pytest configuration and shared fixtures for all backend tests.
Provides async client, database setup, and auth headers.
"""
import pytest
import asyncio
from httpx import AsyncClient
from datetime import datetime
from bson import ObjectId

@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


@pytest.fixture
async def client():
    """
    Async HTTP client for testing FastAPI endpoints.
    Initializes the app and provides async test client.
    """
    from backend.app.main import app
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def pharmacist_headers():
    """Headers for pharmacist user"""
    return {
        "Authorization": "Bearer test-pharmacist-token",
        "user-role": "pharmacist",
        "user-id": "pharmacist-001"
    }


@pytest.fixture
def doctor_headers():
    """Headers for doctor user"""
    return {
        "Authorization": "Bearer test-doctor-token",
        "user-role": "doctor",
        "user-id": "doctor-001"
    }


@pytest.fixture
def admin_headers():
    """Headers for admin user"""
    return {
        "Authorization": "Bearer test-admin-token",
        "user-role": "admin",
        "user-id": "admin-001"
    }


@pytest.fixture
def patient_headers():
    """Headers for patient user (should have no access to DDI endpoints)"""
    return {
        "Authorization": "Bearer test-patient-token",
        "user-role": "patient",
        "user-id": "patient-001"
    }


@pytest.fixture
async def test_ddi_alert_data():
    """Sample DDI alert data for testing"""
    return {
        "subject_id": "TEST_SUBJECT_001",
        "hadm_id": "TEST_HADM_001",
        "drug_a": "metoprolol",
        "drug_b": "verapamil",
        "severity": "high",
        "source": "openfda",
        "evidence": {
            "description": "Beta-blockers and calcium channel blockers can cause bradycardia",
            "recommendations": "Monitor heart rate, consider alternative therapy"
        },
        "detected_at": datetime.utcnow().isoformat(),
        "status": "DETECTED"
    }


@pytest.fixture
def test_escalation_data():
    """Sample escalation data for testing"""
    return {
        "alert_id": str(ObjectId()),
        "pharmacist_id": "pharmacist-001",
        "escalation_reason": "High severity interaction requiring clinical judgment",
        "escalated_at": datetime.utcnow().isoformat(),
        "status": "PENDING_REVIEW"
    }


@pytest.fixture
def test_override_data():
    """Sample override data for testing"""
    return {
        "alert_id": str(ObjectId()),
        "doctor_id": "doctor-001",
        "decision": "OVERRIDE",
        "clinical_justification": "Patient requires both medications for cardiac management",
        "override_at": datetime.utcnow().isoformat(),
        "status": "OVERRIDDEN"
    }
