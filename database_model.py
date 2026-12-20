from datetime import date

from sqlalchemy import Column, Date, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import relationship

from database import Base
patient_disease = Table(
    "patient_disease",
    Base.metadata,
    Column("p_id", Integer, ForeignKey("patients.id", ondelete="CASCADE"), primary_key=True),
    Column("d_id", Integer, ForeignKey("disease.id", ondelete="CASCADE"), primary_key=True),
)


class Patient(Base):
    __tablename__ = "patients"

    id = Column("id", Integer, primary_key=True, index=True, autoincrement=True)
    name = Column("Name", String(30), nullable=False)
    age = Column("Age", Integer, nullable=False)
    province = Column("province", String(14), nullable=True)
    city = Column("City", String(30), nullable=True)
    street_tole = Column("street/tole", String(45), nullable=True)

    diseases = relationship("Disease", secondary=patient_disease, back_populates="patients")
    reports = relationship("Report", back_populates="patient")


class Disease(Base):
    __tablename__ = "disease"

    id = Column("id", Integer, primary_key=True, index=True, autoincrement=True)
    disease_name = Column("disease_name", String(45), nullable=False, unique=True)

    patients = relationship("Patient", secondary=patient_disease, back_populates="diseases")


class Report(Base):
    __tablename__ = "report"

    id = Column("id", Integer, primary_key=True, index=True, autoincrement=True)
    p_id = Column("p_id", Integer, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    name = Column("name", String(30), nullable=False)
    report_description = Column("report_description", Text, nullable=True)
    date = Column("Date", Date, default=date.today, nullable=True)
    checked_by = Column("checked_by", String(30), nullable=True)

    patient = relationship("Patient", back_populates="reports")
