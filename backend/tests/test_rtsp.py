import cv2
import pytest

from app.config import Settings
from app.rtsp import mask_rtsp_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (None, None),
        ("", None),
        ("rtsp://10.0.0.1/live", "rtsp://10.0.0.1/live"),
        ("rtsp://user@10.0.0.1/live", "rtsp://user@10.0.0.1/live"),
        ("rtsp://user:pw@10.0.0.1:554/live", "rtsp://user:***@10.0.0.1:554/live"),
        ("rtsp://user:p@w@10.0.0.1/live", "rtsp://user:***@10.0.0.1/live"),
        ("rtsp://user:p:w@[::1]:554/live", "rtsp://user:***@[::1]:554/live"),
        ("rtsp://10.0.0.1/user=a&password=pw&ch=1", "rtsp://10.0.0.1/user=a&password=***&ch=1"),
        ("rtsp://10.0.0.1/live?usr=a&PWD=pw", "rtsp://10.0.0.1/live?usr=a&PWD=***"),
        # 無法可靠解析時整段遮蔽
        ("rtsp://user:pw/x@10.0.0.1/live", "***"),
        ("rtsp://user:12/pw@10.0.0.1/live", "***"),
        ("user:pw@10.0.0.1", "***"),
    ],
)
def test_mask(url, expected):
    assert mask_rtsp_url(url) == expected


def test_placeholder_never_draws_the_password(monkeypatch):
    from app import streaming

    drawn = []
    monkeypatch.setattr(cv2, "putText", lambda _frame, text, *_args, **_kwargs: drawn.append(text))
    streaming.RtspFaceStreamService(Settings(camera_rtsp_url="rtsp://user:pw-123@10.0.0.1/live"))
    assert any("user:***@" in text for text in drawn)
    assert not any("pw-123" in text for text in drawn)
