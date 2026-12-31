"""容器內的啟動程式。

`adk web --host 0.0.0.0` 會停用 ADK 的 DNS rebinding 防護，惡意網頁就能操作 Agent。容器內必須綁
0.0.0.0，但 docker-compose.yml 只對外開放在 127.0.0.1，因此以 bind_host 告知 ADK 只接受本機名稱。
"""

from pathlib import Path

import uvicorn
from google.adk.cli.fast_api import get_fast_api_app

app = get_fast_api_app(agents_dir=str(Path(__file__).parent), web=True, bind_host="127.0.0.1")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8501)
