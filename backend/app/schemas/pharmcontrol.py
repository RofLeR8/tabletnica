from pydantic import Field

from app.schemas.base import ApiModel


class DrugSuggestion(ApiModel):
    type: str
    name: str
    rows_count: int = 0
    active_rows_count: int = 0
    statuses: dict[str, int] = Field(default_factory=dict)


class DrugSuggestionsResponse(ApiModel):
    generated_at: str
    query: str
    normalized_query: str | None = None
    limit: int
    type: str = "all"
    items: list[DrugSuggestion]


class GRLSHolder(ApiModel):
    name: str | None = None
    country: str | None = None


class GRLSRecord(ApiModel):
    id: int
    status: str
    registration_number: str | None = None
    registration_date: str | None = None
    expiry_date: str | None = None
    cancel_date: str | None = None
    holder: GRLSHolder = Field(default_factory=GRLSHolder)
    trade_name: str | None = None
    inn_name: str | None = None
    dosage_forms: str | None = None
    production_stages: str | None = None
    normative_doc: str | None = None
    pharm_group: str | None = None
    vital: str | None = None
    narcotic: str | None = None
    orphan: str | None = None
    source_updated_at: str | None = None


class GRLSRecordsResponse(ApiModel):
    generated_at: str
    query: str
    limit: int
    status: str = ""
    items: list[GRLSRecord]


class GRLSLinkRequest(ApiModel):
    record_id: int = Field(gt=0)
