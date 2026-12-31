from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..services.devices import DeviceService


def get_service(request: Request, db: Annotated[Session, Depends(get_db)]) -> DeviceService:
    return DeviceService(db, request.app.state.streams, request.app.state.settings)


Service = Annotated[DeviceService, Depends(get_service)]
