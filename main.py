from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import database_model as models
import module as schemas
from database import Base, engine, get_db

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Hospital Patient Information API",
    description="FastAPI server for managing Patients, Diseases, and Medical Reports.",
    version="1.0.0",
    lifespan=lifespan,
)


def _get_patient_or_404(patient_id: int, db: Session) -> models.Patient:
    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return patient


def _resolve_diseases_by_name(
    db: Session,
    disease_names: Optional[List[str]] = None,
) -> List[models.Disease]:
    if not disease_names:
        return []

    resolved: List[models.Disease] = []
    seen_ids = set()
    for name in disease_names:
        existing = (
            db.query(models.Disease)
            .filter(func.lower(models.Disease.disease_name) == name.lower())
            .first()
        )
        if not existing:
            existing = models.Disease(disease_name=name)
            db.add(existing)
            db.flush()
        if existing.id not in seen_ids:
            resolved.append(existing)
            seen_ids.add(existing.id)

    return resolved
# ---------Patient Endpoint------------------
@app.get("/patients/", response_model=List[schemas.PatientResponse])
def get_patient_record(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    province: Optional[str] = Query(None, max_length=14),
    city: Optional[str] = Query(None, max_length=30),
    min_age: Optional[int] = Query(None, gt=0, le=150),
    max_age: Optional[int] = Query(None, gt=0, le=150),
    search: Optional[str] = Query(None, max_length=30, description="Search by patient name"),
    db: Session = Depends(get_db),
):
    try:
        query = db.query(models.Patient)
        if province:
            query = query.filter(models.Patient.province.ilike(province.strip()))
        if city:
            query = query.filter(models.Patient.city.ilike(city.strip()))
        if min_age is not None:
            query = query.filter(models.Patient.age >= min_age)
        if max_age is not None:
            query = query.filter(models.Patient.age <= max_age)
        if search:
            query = query.filter(models.Patient.name.ilike(f"%{search.strip()}%"))

        patients = query.offset(skip).limit(limit).all()
        if not patients:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No patient records found",
            )
        return patients
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving patients",
        ) from exc


@app.get("/patients/{patient_id}", response_model=schemas.PatientResponse)
def get_patient_by_id(patient_id: int, db: Session = Depends(get_db)):
    return _get_patient_or_404(patient_id, db)


@app.post("/patients/", response_model=schemas.PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(patient: schemas.PatientCreate, db: Session = Depends(get_db)):
    try:
        payload = patient.model_dump(exclude={"disease_names"})
        db_patient = models.Patient(**payload)

        if patient.disease_names:
            db_patient.diseases = _resolve_diseases_by_name(db, patient.disease_names)

        db.add(db_patient)
        db.commit()
        db.refresh(db_patient)
        return db_patient
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating patient",
        ) from exc


@app.patch("/patients/{patient_id}", response_model=schemas.PatientResponse)
def update_patient(patient_id: int, updates: schemas.PatientUpdate, db: Session = Depends(get_db)):
    db_patient = _get_patient_or_404(patient_id, db)
    update_data = updates.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields provided to update")
    try:
        if "disease_names" in update_data:
            disease_names = update_data.pop("disease_names")
            db_patient.diseases = _resolve_diseases_by_name(db, disease_names)

        for field, value in update_data.items():
            setattr(db_patient, field, value)
        db.commit()
        db.refresh(db_patient)
        return db_patient
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating patient",
        ) from exc


@app.delete("/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(patient_id: int, db: Session = Depends(get_db)):
    db_patient = _get_patient_or_404(patient_id, db)
    try:
        # Remove links in patient_disease (keep Disease rows) and detach Reports (p_id -> NULL)
        db_patient.diseases.clear()
        for report in db_patient.reports:
            report.p_id = None
        db.delete(db_patient)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting patient",
        ) from exc


# --- Disease Endpoints ---
@app.get("/diseases/", response_model=List[schemas.DiseaseResponse])
def list_diseases(db: Session = Depends(get_db)):
    diseases = db.query(models.Disease).all()
    if not diseases:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No disease records found")
    return diseases


@app.post("/diseases/", response_model=schemas.DiseaseResponse, status_code=status.HTTP_201_CREATED)
def create_disease(disease: schemas.DiseaseCreate, db: Session = Depends(get_db)):
    existing = db.query(models.Disease).filter(models.Disease.disease_name == disease.disease_name).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Disease already exists")
    try:
        db_disease = models.Disease(**disease.model_dump())
        db.add(db_disease)
        db.commit()
        db.refresh(db_disease)
        return db_disease
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating disease",
        ) from exc

# --------report endpoints-------------------
@app.get("/patients/{patient_id}/reports/", response_model=List[schemas.ReportResponse])
def get_patient_reports(patient_id: int, db: Session = Depends(get_db)):
    patient = _get_patient_or_404(patient_id, db)
    if not patient.reports:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No reports found for this patient")
    return patient.reports

@app.post("/patients/{patient_id}/reports/", response_model=schemas.ReportResponse, status_code=status.HTTP_201_CREATED)
def create_report_for_patient(patient_id: int, report: schemas.ReportCreate, db: Session = Depends(get_db)):
    _get_patient_or_404(patient_id, db)
    try:
        payload = report.model_dump(exclude_none=True)
        db_report = models.Report(**payload, p_id=patient_id)
        db.add(db_report)
        db.commit()
        db.refresh(db_report)
        return db_report
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating report",
        ) from exc


@app.get("/reports/", response_model=List[schemas.ReportResponse])
def list_reports(db: Session = Depends(get_db)):
    reports = db.query(models.Report).all()
    if not reports:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No reports found")
    return reports


@app.put("/reports/{report_id}", response_model=schemas.ReportResponse)
def update_report(report_id: int, updates: schemas.ReportUpdate, db: Session = Depends(get_db)):
    db_report = db.query(models.Report).filter(models.Report.id == report_id).first()
    if not db_report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    update_data = updates.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields provided to update")
    if update_data.get("p_id") is not None:
        _get_patient_or_404(update_data["p_id"], db)
    try:
        for field, value in update_data.items():
            setattr(db_report, field, value)
        db.commit()
        db.refresh(db_report)
        return db_report
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating report",
        ) from exc


@app.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: int, db: Session = Depends(get_db)):
    db_report = db.query(models.Report).filter(models.Report.id == report_id).first()
    if not db_report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    db.delete(db_report)
    db.commit()
