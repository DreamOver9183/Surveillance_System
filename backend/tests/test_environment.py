"""釘版檢查：ultralytics 會另外拉進不同版本的 OpenCV，這裡確認實際載入的是釘住的版本。"""

from importlib.metadata import PackageNotFoundError, version

import cv2
import pytest


def test_opencv_is_the_pinned_build():
    assert cv2.__version__ == "4.11.0"
    assert version("opencv-python") == "4.11.0.86"
    with pytest.raises(PackageNotFoundError):
        version("opencv-python-headless")


def test_mcp_is_pinned():
    assert version("mcp") == "1.30.0"
