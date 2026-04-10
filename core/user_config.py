"""
Multi-User Configuration — Handles user-specific data directories.

This module detects the current user and provides isolated data directories
for each user to prevent conflicts when multiple users run the system.
"""

import os
import platform
from pathlib import Path


def get_user_data_dir() -> Path:
    """
    Get the user-specific data directory.
    
    On Windows: %APPDATA%/codoz-agent/
    On macOS: ~/Library/Application Support/codoz-agent/
    On Linux: ~/.local/share/codoz-agent/
    
    Returns:
        Path to user's data directory
    """
    system = platform.system()
    
    if system == "Windows":
        base = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    elif system == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home() / ".local" / "share"
    
    user_dir = base / "codoz-agent"
    user_dir.mkdir(parents=True, exist_ok=True)
    
    return user_dir


def get_user_db_path() -> Path:
    """Get user-specific database path."""
    return get_user_data_dir() / "codoz.db"


def get_user_output_dir() -> Path:
    """Get user-specific output directory."""
    output_dir = get_user_data_dir() / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def get_user_logs_dir() -> Path:
    """Get user-specific logs directory."""
    logs_dir = get_user_data_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_user_data_dir_for(domain: str) -> Path:
    """Get user-specific data directory for a domain."""
    domain_dir = get_user_data_dir() / "data" / domain
    domain_dir.mkdir(parents=True, exist_ok=True)
    return domain_dir


def get_user_chroma_path() -> Path:
    """Get user-specific ChromaDB path."""
    chroma_dir = get_user_data_dir() / "chroma"
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chroma_dir


def get_config_dir() -> Path:
    """Get user-specific config directory."""
    system = platform.system()
    
    if system == "Windows":
        base = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    elif system == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home()
    
    config_dir = base / ".config" / "codoz-agent"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


USER_DATA_DIR = get_user_data_dir()
USER_DB_PATH = get_user_db_path()
USER_OUTPUT_DIR = get_user_output_dir()
USER_LOGS_DIR = get_user_logs_dir()
USER_CHROMA_PATH = get_user_chroma_path()
