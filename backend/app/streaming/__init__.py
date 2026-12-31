"""RTSP 擷取、人臉偵測與 JPEG 編碼。對外只使用 StreamManager。"""

from .manager import DeviceStream, StreamManager

__all__ = ["DeviceStream", "StreamManager"]
