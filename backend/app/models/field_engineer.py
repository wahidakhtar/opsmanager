from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP
from sqlalchemy.sql import func
from app.core.database import Base


class FieldEngineer(Base):
    __tablename__ = "field_engineers"

    id           = Column(Integer, primary_key=True)
    name         = Column(String, nullable=False)
    phone        = Column(String)
    bank_account = Column(String)
    ifsc         = Column(String)
    upi_id       = Column(String)
    active_flag  = Column(Boolean, nullable=False, default=True)
    created_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version      = Column(Integer, nullable=False, default=1)
