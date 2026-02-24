"""Pytest configuration and fixtures"""
import sys
from unittest.mock import MagicMock

# Mock face_recognition module before any imports
if 'face_recognition' not in sys.modules:
    sys.modules['face_recognition'] = MagicMock()

# Mock cv2 module before any imports
if 'cv2' not in sys.modules:
    sys.modules['cv2'] = MagicMock()

# Mock PIL module before any imports
if 'PIL' not in sys.modules:
    pil_mock = MagicMock()
    sys.modules['PIL'] = pil_mock
    sys.modules['PIL.Image'] = MagicMock()
    sys.modules['PIL.ImageTk'] = MagicMock()

# Mock tkinter module before any imports
if 'tkinter' not in sys.modules:
    tk_mock = MagicMock()
    sys.modules['tkinter'] = tk_mock
    sys.modules['tkinter.ttk'] = MagicMock()
    sys.modules['tkinter.messagebox'] = MagicMock()
    sys.modules['tkinter.simpledialog'] = MagicMock()
