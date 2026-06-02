import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.ini")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
MAIN_SCRIPT_PATH = os.path.join(BASE_DIR, "main.py")
