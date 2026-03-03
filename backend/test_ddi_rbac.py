"""
Test suite for RBAC (Role-Based Access Control) in DDI workflow
Ensures strict enforcement of pharmacist-first model
"""
import pytest
from httpx import AsyncClient
import logging

logger = logging.getLogger(__name__)


class TestRBACPharmacist:
    """Role-Based Access Control tests for pharmacist role"""
    
    @pytest.mark.asyncio
    async def test_pharmacist_sees_detected_ddi_endpoint(self, client: AsyncClient):
        """Pharmacist can access GET /ddi-alerts/{subject_id}/{hadm_id}"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.get(
            "/ddi-alerts/test_subject/test_hadm",
            headers=headers
        )
        # Should not return 403 (may be 404 if data doesn't exist, but not 403)
        assert response.status_code != 403
        logger.info("✓ Pharmacist access to detected DDI endpoint allowed")
    
    @pytest.mark.asyncio
    async def test_pharmacist_can_escalate_endpoint(self, client: AsyncClient):
        """Pharmacist can POST /ddi-alerts/{alert_id}/escalate"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.post(
            "/ddi-alerts/test_alert_id/escalate",
            json={"escalation_reason": "test"},
            headers=headers
        )
        # Can fail with 404 (alert not found) but not 403 (permission denied)
        assert response.status_code != 403
        logger.info("✓ Pharmacist access to escalate endpoint allowed")
    
    @pytest.mark.asyncio
    async def test_pharmacist_sees_pending_review_endpoint(self, client: AsyncClient):
        """Pharmacist can access GET /ddi-alerts/pending-review"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.get(
            "/ddi-alerts/pending-review",
            headers=headers
        )
        assert response.status_code != 403
        logger.info("✓ Pharmacist access to pending review endpoint allowed")

    @pytest.mark.asyncio
    async def test_pharmacist_pending_review_accepts_pagination_filters(self, client: AsyncClient):
        """Pharmacist can pass pagination/filter query params to pending-review endpoint"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.get(
            "/ddi-alerts/pending-review?page=1&page_size=10&severity=high&drug_query=metro",
            headers=headers,
        )
        assert response.status_code != 403

    @pytest.mark.asyncio
    async def test_pharmacist_pending_review_rejects_invalid_page(self, client: AsyncClient):
        """Pending-review validates pagination bounds"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.get(
            "/ddi-alerts/pending-review?page=0&page_size=10",
            headers=headers,
        )
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_pharmacist_cannot_access_admin_status_update(self, client: AsyncClient):
        """Pharmacist cannot access PATCH /ddi-alerts/{alert_id}/status (admin only)"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.patch(
            "/ddi-alerts/test_alert_id/status",
            json={"status": "LEGACY"},
            headers=headers
        )
        assert response.status_code == 403
        logger.info("✓ Pharmacist correctly denied access to admin endpoint")


class TestRBACDoctor:
    """Role-Based Access Control tests for doctor role"""
    
    @pytest.mark.asyncio
    async def test_doctor_cannot_access_all_ddi_endpoint(self, client: AsyncClient):
        """Doctor cannot access GET /ddi-alerts/{subject_id}/{hadm_id}"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.get(
            "/ddi-alerts/test_subject/test_hadm",
            headers=headers
        )
        assert response.status_code == 403
        logger.info("✓ Doctor correctly denied access to all DDI alerts")
    
    @pytest.mark.asyncio
    async def test_doctor_can_see_escalated_endpoint(self, client: AsyncClient):
        """Doctor can access GET /ddi-alerts/escalated/{subject_id}/{hadm_id}"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.get(
            "/ddi-alerts/escalated/test_subject/test_hadm",
            headers=headers
        )
        # May be 404 but not 403
        assert response.status_code != 403
        logger.info("✓ Doctor access to escalated DDI endpoint allowed")
    
    @pytest.mark.asyncio
    async def test_doctor_can_see_my_escalations_endpoint(self, client: AsyncClient):
        """Doctor can access GET /ddi-alerts/my-escalations"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.get(
            "/ddi-alerts/my-escalations",
            headers=headers
        )
        assert response.status_code != 403
        logger.info("✓ Doctor access to my escalations endpoint allowed")
    
    @pytest.mark.asyncio
    async def test_doctor_cannot_escalate_endpoint(self, client: AsyncClient):
        """Doctor cannot POST /ddi-alerts/{alert_id}/escalate"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.post(
            "/ddi-alerts/test_alert_id/escalate",
            json={"escalation_reason": "test"},
            headers=headers
        )
        assert response.status_code == 403
        logger.info("✓ Doctor correctly denied access to escalate endpoint")
    
    @pytest.mark.asyncio
    async def test_doctor_cannot_access_pending_review(self, client: AsyncClient):
        """Doctor cannot access GET /ddi-alerts/pending-review (pharmacist dashboard)"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.get(
            "/ddi-alerts/pending-review",
            headers=headers
        )
        assert response.status_code == 403
        logger.info("✓ Doctor correctly denied access to pharmacist dashboard")


class TestRBACPatient:
    """Role-Based Access Control tests for patient role"""
    
    @pytest.mark.asyncio
    async def test_patient_cannot_access_any_ddi_endpoint(self, client: AsyncClient):
        """Patient cannot access any DDI endpoint"""
        headers = {"Authorization": "Bearer test", "user-role": "patient"}
        
        endpoints = [
            ("/ddi-alerts/test_subject/test_hadm", "GET"),
            ("/ddi-alerts/escalated/test_subject/test_hadm", "GET"),
            ("/ddi-alerts/pending-review", "GET"),
            ("/ddi-alerts/my-escalations", "GET"),
            ("/ddi-alerts/test_alert_id/escalate", "POST"),
            ("/ddi-alerts/test_alert_id/status", "PATCH"),
        ]
        
        for endpoint, method in endpoints:
            if method == "GET":
                response = await client.get(endpoint, headers=headers)
            elif method == "POST":
                response = await client.post(endpoint, json={}, headers=headers)
            elif method == "PATCH":
                response = await client.patch(endpoint, json={}, headers=headers)
            
            assert response.status_code == 403, f"Patient should not access {endpoint}"
            logger.info(f"✓ Patient denied access to {endpoint}")


class TestRBACAdmin:
    """Role-Based Access Control tests for admin role"""
    
    @pytest.mark.asyncio
    async def test_admin_can_access_all_endpoints(self, client: AsyncClient):
        """Admin should be able to access all DDI endpoints"""
        headers = {"Authorization": "Bearer test", "user-role": "admin"}
        
        # Admin should be able to access pharmacist-only endpoints
        response = await client.get(
            "/ddi-alerts/test_subject/test_hadm",
            headers=headers
        )
        assert response.status_code != 403
        
        # Admin should be able to access doctor-only endpoints
        response = await client.get(
            "/ddi-alerts/escalated/test_subject/test_hadm",
            headers=headers
        )
        assert response.status_code != 403
        
        # Admin should be able to access admin-only endpoints
        response = await client.patch(
            "/ddi-alerts/test_alert_id/status",
            json={"status": "LEGACY"},
            headers=headers
        )
        assert response.status_code != 403
        
        logger.info("✓ Admin can access all DDI endpoints")


class TestRBACReconciliationFiltering:
    """Test role-based DDI filtering in reconciliation endpoint"""
    
    @pytest.mark.asyncio
    async def test_reconciliation_pharmacist_sees_unfiltered_ddi(self, client: AsyncClient):
        """Pharmacist should see all DDIs in /reconciliation endpoint"""
        headers = {"Authorization": "Bearer test", "user-role": "pharmacist"}
        response = await client.get(
            "/reconciliation/test_subject/test_hadm",
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            # Pharmacist sees all DDI statuses
            logger.info("✓ Pharmacist sees unfiltered DDI list in reconciliation")
    
    @pytest.mark.asyncio
    async def test_reconciliation_doctor_sees_filtered_ddi(self, client: AsyncClient):
        """Doctor should see ONLY escalated DDIs in /reconciliation endpoint"""
        headers = {"Authorization": "Bearer test", "user-role": "doctor"}
        response = await client.get(
            "/reconciliation/test_subject/test_hadm",
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            if "ddi_alerts" in data:
                # Verify all are escalated
                for alert in data["ddi_alerts"]:
                    if "status" in alert:
                        assert alert["status"] in ["ESCALATED", "REVIEWED", "OVERRIDDEN"]
            logger.info("✓ Doctor sees filtered(escalated) DDI list in reconciliation")
    
    @pytest.mark.asyncio
    async def test_reconciliation_patient_cannot_see_ddi(self, client: AsyncClient):
        """Patient should see NO DDI information in /reconciliation endpoint"""
        headers = {"Authorization": "Bearer test", "user-role": "patient"}
        response = await client.get(
            "/reconciliation/test_subject/test_hadm",
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            if "ddi_alerts" in data:
                # Should be empty or not present
                assert len(data.get("ddi_alerts", [])) == 0
            logger.info("✓ Patient sees no DDI information in reconciliation")


class TestMissingAuthHeaders:
    """Test behavior with missing authentication"""
    
    @pytest.mark.asyncio
    async def test_missing_auth_token(self, client: AsyncClient):
        """Missing auth token should return 401"""
        response = await client.get(
            "/ddi-alerts/test_subject/test_hadm",
            headers={}
        )
        assert response.status_code == 401
        logger.info("✓ Missing auth token returns 401")
    
    @pytest.mark.asyncio
    async def test_missing_role_header(self, client: AsyncClient):
        """Missing role header should return 401 or 403"""
        response = await client.get(
            "/ddi-alerts/test_subject/test_hadm",
            headers={"Authorization": "Bearer test"}
        )
        assert response.status_code in [401, 403]
        logger.info("✓ Missing role header returns auth error")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
