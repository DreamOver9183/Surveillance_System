from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader

router = APIRouter()

templates = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent.parent / "templates"), autoescape=True
)


@router.get("/docs", include_in_schema=False)
def api_docs(request: Request) -> HTMLResponse:
    paths = request.app.openapi().get("paths", {})
    endpoints = [
        {
            "method": method,
            "path": path,
            "summary": operation.get("summary") or operation.get("operationId", ""),
            "description": operation.get("description") or "No description",
            "tags": ", ".join(operation.get("tags", [])) or "-",
            "responses": ", ".join(operation.get("responses", {})) or "-",
        }
        for path, operations in paths.items()
        for method, operation in operations.items()
    ]
    html = templates.get_template("docs.html").render(
        title=request.app.title, endpoints=endpoints, paths=list(paths)
    )
    return HTMLResponse(html)
