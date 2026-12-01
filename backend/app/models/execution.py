from sqlalchemy.dialects.postgresql import UUID

from ..extensions import db


class BattleExecution(db.Model):
    __tablename__ = "battle_executions"
    id = db.Column(UUID(as_uuid=True), primary_key=True)
    practice = db.Column(db.Boolean, nullable=False)
    snapshot = db.Column(db.JSON, nullable=False)
    progress = db.Column(db.JSON)
    dispatched_at = db.Column(db.DateTime(timezone=True))
    next_dispatch_at = db.Column(db.DateTime(timezone=True))
    dispatch_attempts = db.Column(db.Integer, nullable=False, default=0, server_default='0')


class ExecutionArtifact(db.Model):
    __tablename__ = "battle_execution_artifacts"
    digest = db.Column(db.String(64), primary_key=True)
    content = db.Column(db.LargeBinary, nullable=False)
    source_only = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
