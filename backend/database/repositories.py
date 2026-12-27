"""Tenant-scoped repository methods enforcing business_id isolation."""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import (
    AuditEvent,
    Business,
    BusinessConfiguration,
    ColumnMapping,
    DatasetImport,
    DatasetMetadata,
    Membership,
    TokenBlocklist,
    User,
)


class TenantRepository:
    """All tenant-owned queries require explicit `business_id` scoping."""

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        return db.scalar(select(User).where(User.email == email.lower().strip()))

    @staticmethod
    def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
        return db.scalar(select(User).where(User.user_id == user_id))

    @staticmethod
    def is_token_revoked(db: Session, jti: str) -> bool:
        return db.scalar(select(TokenBlocklist).where(TokenBlocklist.jti == jti)) is not None

    @staticmethod
    def get_membership(db: Session, user_id: str, business_id: str) -> Optional[Membership]:
        return db.scalar(
            select(Membership).where(
                Membership.user_id == user_id,
                Membership.business_id == business_id,
            )
        )

    @staticmethod
    def list_user_businesses(db: Session, user_id: str) -> List[tuple]:
        stmt = (
            select(Business, Membership.role)
            .join(Membership, Business.business_id == Membership.business_id)
            .where(Membership.user_id == user_id)
            .order_by(Business.created_at.desc())
        )
        return list(db.execute(stmt).all())

    @staticmethod
    def get_business_scoped(db: Session, business_id: str) -> Optional[Business]:
        return db.scalar(select(Business).where(Business.business_id == business_id))

    @staticmethod
    def get_business_config(db: Session, business_id: str) -> Optional[BusinessConfiguration]:
        return db.scalar(select(BusinessConfiguration).where(BusinessConfiguration.business_id == business_id))

    @staticmethod
    def list_members(db: Session, business_id: str) -> List[tuple]:
        stmt = (
            select(Membership, User)
            .join(User, Membership.user_id == User.user_id)
            .where(Membership.business_id == business_id)
            .order_by(Membership.created_at.asc())
        )
        return list(db.execute(stmt).all())

    @staticmethod
    def list_imports(db: Session, business_id: str) -> List[DatasetImport]:
        stmt = (
            select(DatasetImport)
            .where(DatasetImport.business_id == business_id)
            .order_by(DatasetImport.created_at.desc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_import_scoped(db: Session, business_id: str, import_id: str) -> Optional[DatasetImport]:
        return db.scalar(
            select(DatasetImport).where(
                DatasetImport.business_id == business_id,
                DatasetImport.import_id == import_id,
            )
        )

    @staticmethod
    def find_completed_import_by_checksum(db: Session, business_id: str, checksum: str, dataset_type: str) -> Optional[DatasetImport]:
        return db.scalar(
            select(DatasetImport).where(
                DatasetImport.business_id == business_id,
                DatasetImport.file_checksum == checksum,
                DatasetImport.dataset_type == dataset_type,
                DatasetImport.status == "COMPLETED",
            )
        )

    @staticmethod
    def get_column_mapping(db: Session, business_id: str, dataset_type: str) -> Optional[ColumnMapping]:
        return db.scalar(
            select(ColumnMapping).where(
                ColumnMapping.business_id == business_id,
                ColumnMapping.dataset_type == dataset_type,
            )
        )

    @staticmethod
    def list_datasets(db: Session, business_id: str) -> List[DatasetMetadata]:
        stmt = (
            select(DatasetMetadata)
            .where(DatasetMetadata.business_id == business_id)
            .order_by(DatasetMetadata.created_at.desc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def record_audit(
        db: Session,
        action: str,
        actor_user_id: Optional[str] = None,
        business_id: Optional[str] = None,
        resource_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> AuditEvent:
        ev = AuditEvent(
            actor_user_id=actor_user_id,
            business_id=business_id,
            action=action,
            resource_id=resource_id,
            metadata_json=metadata or {},
        )
        db.add(ev)
        return ev
