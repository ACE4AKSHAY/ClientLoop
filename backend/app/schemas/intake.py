from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Name = Annotated[str, Field(min_length=1, max_length=120)]
Repository = Annotated[str, Field(pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$", max_length=150)]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Client(Form):
    name: Name
    industry: Name
    preferences: str = Field(default="", max_length=900)


class Project(Form):
    client_id: UUID
    name: Name
    repository_url: Repository | None = None


class Contact(Form):
    name: Name
    email: str = Field(pattern=r"^[^@ ]+@[^@ ]+\.[^@ ]+$", max_length=254)
    role: Name
    is_verified: bool = False


class Developer(Form):
    name: Name
    github_username: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}$")
    skills: list[Name] = Field(min_length=1, max_length=40)
    available: bool = True
    workload: int = Field(default=0, ge=0, le=1000)
    project_ids: list[UUID] = Field(default_factory=list, max_length=100)
    repo_owner: bool = False


class Intake(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: UUID
    project_id: UUID
    contact_id: UUID | None = None
    confirmed: bool = False
    source: Literal["manual", "email", "chat", "synthetic"] = "manual"
    original_content: str = Field(min_length=2, max_length=12000)
    external_reference: str | None = Field(default=None, max_length=512)
    attachments: list[Name] = Field(default_factory=list, max_length=10)


class Capacity(Form):
    available: bool
    workload: int = Field(ge=0, le=1000)
