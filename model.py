from datetime import date as dt_date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_and_require_non_empty(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} must not be blank")
    return cleaned


def _strip_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


# --- Disease Schemas ---
class DiseaseBase(BaseModel):
    disease_name: str = Field(..., min_length=1, max_length=45, description="Name of the disease")

    @field_validator("disease_name")
    @classmethod
    def validate_disease_name(cls, v: str) -> str:
        return _strip_and_require_non_empty(v, "disease_name")


class DiseaseCreate(DiseaseBase):
    pass


class DiseaseResponse(DiseaseBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# --- Report Schemas ---
class ReportBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=30, description="Report title/name")
    report_description: Optional[str] = Field(None, max_length=2000, description="Detailed report description")
    date: Optional[dt_date] = Field(None, description="Report date (YYYY-MM-DD, defaults to today)")
    checked_by: Optional[str] = Field(None, max_length=30, description="Doctor or clinician name")

    @field_validator("name")
    @classmethod
    def validate_report_name(cls, v: str) -> str:
        return _strip_and_require_non_empty(v, "name")

    @field_validator("report_description", "checked_by")
    @classmethod
    def clean_optional_text(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


class ReportCreate(ReportBase):
    pass


class ReportUpdate(BaseModel):
    p_id: Optional[int] = Field(None, description="Optional patient ID to reassign report")
    name: Optional[str] = Field(None, min_length=1, max_length=30)
    report_description: Optional[str] = Field(None, max_length=2000)
    date: Optional[dt_date] = None
    checked_by: Optional[str] = Field(None, max_length=30)

    @field_validator("name")
    @classmethod
    def validate_optional_report_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_and_require_non_empty(v, "name")

    @field_validator("report_description", "checked_by")
    @classmethod
    def clean_optional_report_text(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


class ReportResponse(ReportBase):
    id: int
    p_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


# --- Patient Schemas ---
class PatientBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=30, description="Patient full name")
    age: int = Field(..., gt=0, le=150, description="Patient age in years (1-150)")
    province: Optional[str] = Field(None, max_length=14, description="Province name")
    city: Optional[str] = Field(None, max_length=30, description="City name")
    street_tole: Optional[str] = Field(None, max_length=45, description="Street or tole name")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_and_require_non_empty(v, "name")

    @field_validator("province", "city", "street_tole")
    @classmethod
    def clean_address_fields(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


def _clean_disease_names(names: Optional[List[str]]) -> Optional[List[str]]:
    if names is None:
        return None
    cleaned_list: List[str] = []
    for item in names:
        cleaned = _strip_and_require_non_empty(item, "disease_name")
        if len(cleaned) > 45:
            raise ValueError("disease_name must be at most 45 characters")
        cleaned_list.append(cleaned)
    return cleaned_list


class PatientCreate(PatientBase):
    disease_names: List[str] = Field(
        default_factory=list,
        description="Optional disease names; backend finds or creates each disease and links its ID",
    )

    @field_validator("disease_names")
    @classmethod
    def validate_disease_names(cls, v: List[str]) -> List[str]:
        return _clean_disease_names(v) or []


class PatientUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=30)
    age: Optional[int] = Field(None, gt=0, le=150)
    province: Optional[str] = Field(None, max_length=14)
    city: Optional[str] = Field(None, max_length=30)
    street_tole: Optional[str] = Field(None, max_length=45)
    disease_names: Optional[List[str]] = Field(
        None,
        description="Replace patient's diseases by name (backend resolves/creates IDs; pass [] to clear)",
    )

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_and_require_non_empty(v, "name")

    @field_validator("province", "city", "street_tole")
    @classmethod
    def clean_optional_address(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)

    @field_validator("disease_names")
    @classmethod
    def validate_optional_disease_names(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return _clean_disease_names(v)


class PatientResponse(PatientBase):
    id: int
    diseases: List[DiseaseResponse] = []
    reports: List[ReportResponse] = []
    model_config = ConfigDict(from_attributes=True)
