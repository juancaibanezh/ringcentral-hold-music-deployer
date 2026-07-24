from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

from rc_media_deployer.domain.models import ExtensionTarget, SiteTarget


class Base(DeclarativeBase):
    pass


class SiteRow(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    audio_match_name: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    aliases: Mapped[list[AliasRow]] = relationship(cascade="all, delete-orphan")
    extensions: Mapped[list[ExtensionRow]] = relationship(cascade="all, delete-orphan")


class AliasRow(Base):
    __tablename__ = "site_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    alias: Mapped[str] = mapped_column(String(200))


class ExtensionRow(Base):
    __tablename__ = "site_extensions"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    ringcentral_id: Mapped[str] = mapped_column(String(100))
    number: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    extension_type: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class DeploymentRow(Base):
    __tablename__ = "deployments"
    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(30))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(40))


class ResultRow(Base):
    __tablename__ = "extension_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    deployment_id: Mapped[int] = mapped_column(ForeignKey("deployments.id"))
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    extension_id: Mapped[str] = mapped_column(String(100))
    audio_name: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(40))
    http_status: Mapped[int | None] = mapped_column(nullable=True)
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class Database:
    def __init__(self, path: Path) -> None:
        self.engine = create_engine(f"sqlite:///{path}")

    def create(self) -> None:
        Base.metadata.create_all(self.engine)

    def list_sites(self) -> list[SiteTarget]:
        with Session(self.engine) as session:
            rows = session.scalars(select(SiteRow).where(SiteRow.active.is_(True))).unique().all()
            return [
                SiteTarget(
                    id=row.id,
                    name=row.name,
                    audio_match_name=row.audio_match_name,
                    aliases=tuple(a.alias for a in row.aliases),
                    extensions=tuple(
                        ExtensionTarget(e.ringcentral_id, e.number, e.name, e.extension_type)
                        for e in row.extensions
                        if e.active
                    ),
                )
                for row in rows
            ]

    def add_site(
        self,
        name: str,
        audio_match_name: str,
        aliases: list[str],
        extensions: list[ExtensionTarget],
    ) -> None:
        with Session(self.engine) as session:
            row = SiteRow(name=name, audio_match_name=audio_match_name)
            row.aliases = [AliasRow(alias=a) for a in aliases]
            row.extensions = [
                ExtensionRow(
                    ringcentral_id=e.ringcentral_id,
                    number=e.number,
                    name=e.name,
                    extension_type=e.extension_type,
                )
                for e in extensions
            ]
            session.add(row)
            session.commit()

    def begin_deployment(self, period: str) -> int:
        with Session(self.engine) as session:
            row = DeploymentRow(period=period, started_at=datetime.now(UTC), status="RUNNING")
            session.add(row)
            session.commit()
            return row.id

    def add_result(
        self,
        deployment_id: int,
        site_id: int,
        extension_id: str,
        audio_name: str,
        status: str,
        http_status: int | None,
        attempts: int,
        error: str | None,
    ) -> None:
        with Session(self.engine) as session:
            session.add(
                ResultRow(
                    deployment_id=deployment_id,
                    site_id=site_id,
                    extension_id=extension_id,
                    audio_name=audio_name,
                    status=status,
                    http_status=http_status,
                    attempts=attempts,
                    error=error,
                )
            )
            session.commit()

    def finish_deployment(self, deployment_id: int, status: str) -> None:
        with Session(self.engine) as session:
            row = session.get(DeploymentRow, deployment_id)
            assert row is not None
            row.status = status
            row.completed_at = datetime.now(UTC)
            session.commit()

    def history(self) -> list[DeploymentRow]:
        with Session(self.engine) as session:
            return list(
                session.scalars(select(DeploymentRow).order_by(DeploymentRow.id.desc())).all()
            )
