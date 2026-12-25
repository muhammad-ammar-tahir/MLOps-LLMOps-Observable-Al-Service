from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, StringConstraints

from .approval import approved_version
from .classifier import predict, validate_version


class Ticket(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=1000),
    ]


def create_app(model_version: str | None = None) -> FastAPI:
    # Explicit overrides are for isolated tests and staging only.
    if model_version is None:
        model_version = approved_version()
    validate_version(model_version)
    api = FastAPI(title="Support ticket router")

    @api.get("/health")
    def health():
        return {"status": "ok", "model_version": model_version}

    @api.post("/predict")
    def route(ticket: Ticket):
        return {"label": predict(ticket.text, model_version), "model_version": model_version}

    return api


app = create_app()
