# permission_manager.py
"""
Permission Manager for OTMS
Controls location-based and role-based access to features
"""

from typing import Dict, Optional
from sqlalchemy.orm import Session
from models import Location, LocationConfiguration, User
import json

class PermissionManager:
    """Manage location-based and role-based permissions"""
    
    @staticmethod
    def get_location_permissions(session: Session, location_id: int) -> Dict:
        """Get permissions for a specific location"""
        
        # Get location configuration
        config = session.query(LocationConfiguration).filter(
            LocationConfiguration.location_id == location_id
        ).first()
        
        if config and config.config_json:
            try:
                full_config = json.loads(config.config_json)
                return full_config.get("permissions", {})
            except:
                pass
        
        # Default: no permissions
        return {
            "tank_transactions": False,
            "yade_transactions": False,
            "tanker_transactions": False,
            "otr_vessel": False,
            "fso_operations": False,
            "is_head_office": False
        }
    
    @staticmethod
    def can_access_feature(session: Session, location_id: int, feature: str, user_role: str = None) -> bool:
        """
        Check if a feature is allowed at a location
        
        ADMIN OVERRIDE: Admins can access ALL features at ALL locations
        """
        # ADMIN OVERRIDE - Admins can access everything everywhere
        if user_role == "admin":
            return True
        
        # For non-admins, check location permissions
        permissions = PermissionManager.get_location_permissions(session, location_id)
        return permissions.get(feature, False)
    
    @staticmethod
    def is_head_office(session: Session, location_id: int) -> bool:
        """Check if location is Head Office"""
        permissions = PermissionManager.get_location_permissions(session, location_id)
        return permissions.get("is_head_office", False)
    
    @staticmethod
    def is_lagos_ho_location(session: Session, location_id: int) -> bool:
        """Check if a location is Lagos (HO)"""
        location = session.query(Location).filter(Location.id == location_id).first()
        if not location:
            return False
        
        # Check if location code is LAGOS or HO or name contains "Head Office"
        code = location.code.upper()
        name = location.name.upper()
        
        return code in ["LAGOS", "HO", "LAGOS (HO)"] or "HEAD OFFICE" in name or "LAGOS" in name
    
    @staticmethod
    def is_lagos_ho_user(user: Dict) -> bool:
        """
        Check if user is from Lagos (HO) location.
        Lagos (HO) users can access ALL locations based on their role.
        """
        # Admin is NOT considered HO user (admin is separate)
        if user.get("role") == "admin":
            return False
        
        # Check if user's home location is Lagos (HO)
        user_location_id = user.get("location_id")
        if not user_location_id:
            return False
        
        from db import get_session
        with get_session() as s:
            return PermissionManager.is_lagos_ho_location(s, user_location_id)
    
    @staticmethod
    def can_make_entries(session: Session, user_role: str, location_id: int) -> bool:
        """
        Check if user can make entries at this location
        
        ADMIN: Can make entries everywhere
        LAGOS (HO) USERS: Can make entries everywhere (operator & supervisor)
        SUPERVISOR/OPERATOR: Can make entries at their assigned location only
        """
        # ADMIN OVERRIDE - Admins can make entries everywhere
        if user_role == "admin":
            return True
        
        # All other roles can make entries
        if user_role in ["supervisor", "operator"]:
            return True
        
        return False
    
    @staticmethod
    def can_delete_entries(user: Dict) -> bool:
        """
        Check if user can delete entries.
        
        Rules:
        - Admin: Can delete everywhere
        - Supervisor (anywhere including Lagos HO): Can delete
        - Operator (anywhere including Lagos HO): Cannot delete
        """
        role = user.get("role", "operator")
        
        if role == "admin":
            return True
        
        if role == "supervisor":
            return True
        
        return False  # Operators cannot delete
    
    @staticmethod
    def can_access_management_pages(user: Dict) -> bool:
        """
        Check if user can access management pages (Users, Locations, Assets, etc.).
        
        ONLY ADMIN can access these pages.
        Lagos (HO) users with supervisor/operator role CANNOT.
        """
        return user.get("role") == "admin"
    
    @staticmethod
    def can_manage_system(session: Session, user_role: str, location_id: Optional[int]) -> bool:
        """
        Check if user can manage system (users, locations, assets, etc.)
        
        ONLY ADMIN can manage system
        Lagos (HO) users CANNOT manage system
        """
        return user_role == "admin"
    
    @staticmethod
    def get_accessible_locations(session: Session, user: Dict) -> list:
        """Get list of locations user can access"""
        
        role = user.get("role")
        user_location_id = user.get("location_id")
        
        # Admin can access all locations
        if role == "admin":
            locations = session.query(Location).filter(
                Location.is_active == True
            ).order_by(Location.name).all()
            
            return [{
                "id": loc.id,
                "name": loc.name,
                "code": loc.code,
                "is_ho": PermissionManager.is_head_office(session, loc.id)
            } for loc in locations]
        
        # Check if Lagos (HO) user
        if PermissionManager.is_lagos_ho_user(user):
            # Lagos (HO) users can access ALL locations
            locations = session.query(Location).filter(
                Location.is_active == True
            ).order_by(Location.name).all()
            
            return [{
                "id": loc.id,
                "name": loc.name,
                "code": loc.code,
                "is_ho": PermissionManager.is_head_office(session, loc.id)
            } for loc in locations]
        
        # Supervisor and Operator: only their assigned location
        if role in ["supervisor", "operator"] and user_location_id:
            location = session.query(Location).filter(
                Location.id == user_location_id,
                Location.is_active == True
            ).first()
            
            if location:
                return [{
                    "id": location.id,
                    "name": location.name,
                    "code": location.code,
                    "is_ho": PermissionManager.is_head_office(session, location.id)
                }]
        
        return []
    
    @staticmethod
    def get_accessible_locations_for_user(session: Session, user: Dict) -> list:
        """
        Get list of locations a user can access based on their role and home location.
        
        Rules:
        - Admin: ALL locations
        - Lagos (HO) Operator/Supervisor: ALL locations (for making entries)
        - Other Operator/Supervisor: ONLY their assigned location
        """
        role = user.get("role")
        user_location_id = user.get("location_id")
        
        # Admin can access all locations
        if role == "admin":
            locations = session.query(Location).filter(
                Location.is_active == True
            ).order_by(Location.name).all()
            return [{"id": loc.id, "name": loc.name, "code": loc.code} for loc in locations]
        
        # Check if Lagos (HO) user
        if PermissionManager.is_lagos_ho_user(user):
            # Lagos (HO) users can access ALL locations
            locations = session.query(Location).filter(
                Location.is_active == True
            ).order_by(Location.name).all()
            return [{"id": loc.id, "name": loc.name, "code": loc.code} for loc in locations]
        
        # Regular users: only their assigned location
        if user_location_id:
            location = session.query(Location).filter(
                Location.id == user_location_id,
                Location.is_active == True
            ).first()
            
            if location:
                return [{"id": location.id, "name": location.name, "code": location.code}]
        
        return []
    
    @staticmethod
    def get_available_pages(session: Session, user_role: str, location_id: Optional[int]) -> list:
        """
        Get list of pages user can access based on role
        
        IMPORTANT: ALWAYS show ALL transaction pages in sidebar
        Permission checking happens when user clicks the page
        """
        
        base_pages = []
        
        # Always available
        base_pages.extend([
            "🏠 Home",
            "📊 Dashboard",
        ])
        
        # ========== ALWAYS SHOW ALL TRANSACTION PAGES ==========
        # Permission check happens on page access, not in sidebar
        base_pages.extend([
            "🛢️ Tank Transactions",
            "🚢 YADE Transactions",
            "🚚 Tanker Transactions",
            "🚢 OTR-Vessel",
        ])
        
        # Reports (available to all)
        base_pages.extend([
            "📈 Reports",
            "📋 Out-Turn Report (OTR)",
            "📊 TOA-Yade",
            "📊 Material Balance",
        ])
        
        # MANAGEMENT PAGES - ONLY ADMIN
        if user_role == "admin":
            base_pages.extend([
                "➕ Add Asset",
                "📍 Manage Locations",
                "👥 Manage Users",
                "⚙️ Location Settings",
                "💾 Backup & Recovery",
                "📜 Audit Log",
            ])
        
        # User settings (available to all)
        base_pages.extend([
            "🔐 2FA Settings",
            "🔍 Login History",
        ])
        
        return base_pages
    
    @staticmethod
    def get_permission_summary(session: Session, location_id: int) -> str:
        """Get human-readable permission summary for a location"""
        
        permissions = PermissionManager.get_location_permissions(session, location_id)
        
        if permissions.get("is_head_office"):
            return "🏢 Head Office (Full Access to All Features)"
        
        allowed = []
        if permissions.get("tank_transactions"):
            allowed.append("Tank Transactions")
        if permissions.get("yade_transactions"):
            allowed.append("YADE Transactions")
        if permissions.get("tanker_transactions"):
            allowed.append("Tanker Transactions")
        if permissions.get("otr_vessel"):
            allowed.append("OTR-Vessel")
        
        if allowed:
            return "✅ " + ", ".join(allowed)
        else:
            return "❌ No transaction permissions"
    
    @staticmethod
    def get_allowed_locations_for_feature(session: Session, feature: str) -> list:
        """Get list of location names where a feature is allowed"""
        
        locations = session.query(Location).filter(Location.is_active == True).all()
        allowed = []
        
        for loc in locations:
            permissions = PermissionManager.get_location_permissions(session, loc.id)
            if permissions.get(feature, False) or permissions.get("is_head_office", False):
                allowed.append(loc.name)
        
        return allowed