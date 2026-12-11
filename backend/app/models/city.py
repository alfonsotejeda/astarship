"""City model."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class City(Base):
    """A city where attractions are and packages go.

    Attractions and packages pick it from a list instead of typing it, so a package finds
    the activities of its own city even if someone would have written its name another way.
    """

    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
