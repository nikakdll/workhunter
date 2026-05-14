from pydantic import BaseModel, Field


class FavoriteToggleIn(BaseModel):
    source: str = Field(..., min_length=1, max_length=64)
    external_id: str = Field(..., min_length=1, max_length=128)
    title_snapshot: str | None = Field(None, max_length=512)
    company_snapshot: str | None = Field(None, max_length=512)
    vacancy_url: str | None = Field(None, max_length=4096)


class FavoriteKeyIn(BaseModel):
    source: str = Field(..., min_length=1, max_length=64)
    external_id: str = Field(..., min_length=1, max_length=128)


class FavoriteStatusRequest(BaseModel):
    vacancies: list[FavoriteKeyIn]


class FavoriteOut(BaseModel):
    id: int
    source: str
    external_id: str
    vacancy_url: str | None
    title_snapshot: str | None
    company_snapshot: str | None

    model_config = {"from_attributes": True}


class FavoriteToggleOut(BaseModel):
    favorited: bool
    id: int | None = None


class FavoriteStatusOut(BaseModel):
    keys: list[str]
