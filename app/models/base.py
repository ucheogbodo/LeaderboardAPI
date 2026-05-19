from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.
    Provides DeclarativeBase mapping which is standard in SQLAlchemy 2.0+.
    """
    pass
