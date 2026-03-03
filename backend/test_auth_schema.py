import pytest
from pydantic import ValidationError

from backend.app.schemas.auth import UserCreate, ALLOWED_ROLES


def test_user_create_default_role_is_patient():
    user = UserCreate(username="validuser", password="longpassword")
    assert user.role == "patient"


def test_user_create_rejects_short_password():
    with pytest.raises(ValidationError):
        UserCreate(username="validuser", password="short")


def test_allowed_roles_contains_required_roles():
    assert ALLOWED_ROLES == {"admin", "patient", "doctor", "pharmacist"}
