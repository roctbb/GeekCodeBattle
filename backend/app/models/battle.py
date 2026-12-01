from sqlalchemy.dialects.postgresql import UUID

from ..extensions import db
from .base import UUIDPKMixin, utcnow


class Battle(UUIDPKMixin, db.Model):
    __tablename__ = "battles"

    title = db.Column(db.Text, nullable=False)
    mode = db.Column(db.Text, nullable=False, default='duel', server_default='duel')
    duration_seconds = db.Column(db.Integer, nullable=False, default=1800, server_default='1800')
    status = db.Column(db.Text, nullable=False, default="draft")
    invite_code = db.Column(db.String(32), unique=True, nullable=True)
    fair_mode = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    guard_room_id = db.Column(db.String(36))
    guard_actor_id = db.Column(db.Integer)
    guard_version = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    stopped_at = db.Column(db.DateTime(timezone=True), nullable=True)
    room_size = db.Column(db.Integer, nullable=False, default=2)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class BattleMember(db.Model):
    """Invite admission survives leaving the matchmaking queue and battle completion."""
    __tablename__ = "battle_members"
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey("battles.id"), primary_key=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), primary_key=True)
    joined_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class BattleGuardBinding(db.Model):
    __tablename__ = 'battle_guard_bindings'
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey('battles.id'), primary_key=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), primary_key=True)
    restriction_id = db.Column(db.String(36), nullable=False, unique=True)
    device_id = db.Column(db.String(36), nullable=False)
    router_id = db.Column(db.String(36), nullable=False)
    released = db.Column(db.Boolean, nullable=False, default=False)


class BattleGuardAttempt(db.Model):
    """Durable cancellation intent exists before any Guard network call."""
    __tablename__ = 'battle_guard_attempts'
    id = db.Column(UUID(as_uuid=True), primary_key=True)
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey('battles.id'), nullable=False, index=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False)
    proof_ids = db.Column(db.JSON, nullable=False, default=list)
    released = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
