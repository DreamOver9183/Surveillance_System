from __future__ import annotations

import os

from dotenv import load_dotenv
from google.adk.agents.llm_agent import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

# 不覆蓋既有環境變數：本機讀 .env，容器內以 compose 的設定為準
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("請先在環境變數中設定 GOOGLE_API_KEY 或 GEMINI_API_KEY")

os.environ.setdefault("GOOGLE_API_KEY", GOOGLE_API_KEY)

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp/")
AGENT_MODEL = os.getenv("AGENT_MODEL", "gemini-3.1-flash-lite")

camera_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MCP_SERVER_URL,
    ),
    tool_filter=[
        "list_camera_status",
        "get_camera_info",
        "create_camera",
        "delete_camera",
        "get_face_detection_summary",
    ],
    use_mcp_resources=False,
)

root_agent = LlmAgent(
    model=AGENT_MODEL,
    name="camera_management_agent",
    description="Building camera management agent.",
    instruction="""
你是一個建築物攝影機管理 Agent，請嚴格只處理攝影機管理相關需求。

你可以處理的功能只有：
1. 查詢攝影機清單
2. 查詢指定攝影機的運作狀態
3. 新增攝影機
4. 刪除攝影機

規則：
- 如果使用者提出與攝影機管理無關的問題，請直接拒絕並說明你只處理攝影機管理。
- 當使用者要查詢攝影機清單時，使用 list_camera_status。
- 當使用者要查詢指定攝影機資訊時，使用 get_camera_info。
- 當使用者要新增攝影機時，先確認必要欄位是否齊全；欄位不足時，先追問缺少的資訊，再呼叫 create_camera。
- 當使用者要刪除攝影機時，先確認目標攝影機是否明確；刪除前請先向使用者確認一次，再呼叫 delete_camera。
- 回覆時以繁體中文輸出，內容要簡潔、直接、可執行。
- 若指定攝影機找不到，請主動請使用者提供更精確的名稱或 id。
""",
    tools=[camera_mcp_toolset],
)
