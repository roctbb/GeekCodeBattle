from sqlalchemy import UniqueConstraint, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID

from ..extensions import db
from .base import UUIDPKMixin, utcnow


class CooperativeGame(db.Model):
    __tablename__ = 'cooperative_games'
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey('battles.id'), primary_key=True)
    room_id = db.Column(UUID(as_uuid=True), db.ForeignKey('rooms.id'), nullable=False, unique=True)
    world = db.Column(db.JSON, nullable=False)
    checker_delays = db.Column(db.JSON)
    last_tick_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class CooperativeReward(UUIDPKMixin, db.Model):
    __tablename__ = 'cooperative_rewards'
    __table_args__ = (
        UniqueConstraint('battle_id', 'student_id', 'task_id', name='uq_coop_reward_solution'),
        UniqueConstraint('battle_id', 'x', 'y', name='uq_coop_tower_cell'),
        CheckConstraint('level between 1 and 3', name='ck_coop_tower_level'),
    )
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey('battles.id'), nullable=False)
    student_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False)
    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey('tasks.id'), nullable=False)
    level = db.Column(db.Integer, nullable=False)
    tower_type = db.Column(db.Text)
    x = db.Column(db.Integer)
    y = db.Column(db.Integer)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    placed_at = db.Column(db.DateTime(timezone=True))


class CooperativeStudyFocus(db.Model):
    __tablename__ = 'cooperative_study_focus'
    battle_id = db.Column(UUID(as_uuid=True), db.ForeignKey('battles.id'), primary_key=True)
    student_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), primary_key=True)
    match_id = db.Column(UUID(as_uuid=True), db.ForeignKey('matches.id'))
    client_id = db.Column(db.String(36))
    sequence = db.Column(db.Integer, nullable=False, default=0)
    accounted_clock = db.Column(db.Float, nullable=False, default=0)
    accounted_at = db.Column(db.DateTime(timezone=True))
    last_seen_at = db.Column(db.DateTime(timezone=True))


class CooperativeTaskStudy(db.Model):
    __tablename__ = 'cooperative_task_study'
    match_id = db.Column(UUID(as_uuid=True), db.ForeignKey('matches.id'), primary_key=True)
    student_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), primary_key=True)
    active_seconds = db.Column(db.Float, nullable=False, default=0)
    complete_history = db.Column(db.Boolean, nullable=False, default=True)
    pending_submission_id = db.Column(UUID(as_uuid=True), db.ForeignKey('submissions.id'))
    sample_submission_id = db.Column(UUID(as_uuid=True), db.ForeignKey('submissions.id'))
    accepted_seconds = db.Column(db.Float)
    accepted_submitted_at = db.Column(db.DateTime(timezone=True))


class CooperativeSubmissionTiming(db.Model):
    __tablename__ = 'cooperative_submission_timing'
    submission_id = db.Column(UUID(as_uuid=True), db.ForeignKey('submissions.id'), primary_key=True)
    active_seconds = db.Column(db.Float)
    game_clock = db.Column(db.Float)
