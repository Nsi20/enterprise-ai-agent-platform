"""Cognito Authentication and Role-Based Access Control (RBAC) Engine."""

from enum import Enum
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from app.router.schemas import TargetNode, RiskLevel

class UserRole(str, Enum):
    """Enterprise Role Definitions."""
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    ANALYST = "ANALYST"
    EMPLOYEE = "EMPLOYEE"
    AUDITOR = "AUDITOR"

class UserIdentity(BaseModel):
    user_id: str
    username: str
    email: str
    role: UserRole
    department: str

# Mock Cognito User Directory
MOCK_USERS: Dict[str, UserIdentity] = {
    "usr_admin_01": UserIdentity(user_id="usr_admin_01", username="sarah_admin", email="sarah@nexora.internal", role=UserRole.ADMIN, department="Executive"),
    "usr_mgr_01": UserIdentity(user_id="usr_mgr_01", username="marcus_mgr", email="marcus@nexora.internal", role=UserRole.MANAGER, department="Engineering"),
    "usr_analyst_01": UserIdentity(user_id="usr_analyst_01", username="elena_analyst", email="elena@nexora.internal", role=UserRole.ANALYST, department="Finance"),
    "usr_emp_01": UserIdentity(user_id="usr_emp_01", username="david_emp", email="david@nexora.internal", role=UserRole.EMPLOYEE, department="Engineering"),
    "usr_default_01": UserIdentity(user_id="usr_default_01", username="demo_user", email="user@nexora.internal", role=UserRole.MANAGER, department="Engineering")
}

class RBACEngine:
    """Evaluates User Identity permissions against requested target node and risk level."""

    @classmethod
    def get_identity(cls, user_id: str) -> UserIdentity:
        """Retrieves verified user identity from directory."""
        return MOCK_USERS.get(user_id, MOCK_USERS["usr_default_01"])

    @classmethod
    def check_permission(cls, user_id: str, target_node: TargetNode, risk_level: RiskLevel) -> Dict[str, Any]:
        """Validates if user role has permissions to execute target node action."""
        user = cls.get_identity(user_id)

        # ADMIN: Full access to all nodes
        if user.role == UserRole.ADMIN:
            return {"authorized": True, "user": user, "reason": "Admin role has unrestricted permission."}

        # EMPLOYEE: Restricted to RAG search and Direct reply
        if user.role == UserRole.EMPLOYEE:
            if target_node in [TargetNode.RAG_SEARCH, TargetNode.DIRECT_REPLY]:
                return {"authorized": True, "user": user, "reason": "Employee role authorized for documentation search."}
            else:
                return {
                    "authorized": False, 
                    "user": user, 
                    "reason": f"Employee role lacks permission for target node '{target_node.value}'."
                }

        # ANALYST: Authorized for RAG, SQL DB, Direct reply (no MCP write tools)
        if user.role == UserRole.ANALYST:
            if target_node in [TargetNode.RAG_SEARCH, TargetNode.SQL_DB, TargetNode.DIRECT_REPLY]:
                return {"authorized": True, "user": user, "reason": "Analyst role authorized for query and database search."}
            else:
                return {
                    "authorized": False, 
                    "user": user, 
                    "reason": f"Analyst role lacks authorization for '{target_node.value}'."
                }

        # MANAGER / DEFAULT: Standard operational permissions
        return {"authorized": True, "user": user, "reason": "Manager role authorized."}
