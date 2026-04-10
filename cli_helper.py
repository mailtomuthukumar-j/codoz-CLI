"""
CLI Helper — Provides user-specific paths for the Node.js CLI.
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.user_config import USER_OUTPUT_DIR, USER_DATA_DIR


def get_output_dir():
    """Return the user-specific output directory."""
    return str(USER_OUTPUT_DIR)


def get_data_dir():
    """Return the user-specific data directory."""
    return str(USER_DATA_DIR)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "output_dir":
            print(USER_OUTPUT_DIR)
        elif cmd == "data_dir":
            print(USER_DATA_DIR)
        elif cmd == "list":
            output_dir = USER_OUTPUT_DIR
            results = []
            if output_dir.exists():
                for subdir in output_dir.iterdir():
                    meta_file = subdir / "metadata.json"
                    if meta_file.exists():
                        try:
                            meta = json.loads(meta_file.read_text())
                            results.append({
                                "dir": str(subdir.name),
                                "job_id": meta.get("job_id", ""),
                                "domain": meta.get("domain", ""),
                                "records": meta.get("total_records", 0),
                                "format": meta.get("format", ""),
                                "quality": meta.get("overall_score", 0),
                                "date": meta.get("generated_at", "")
                            })
                        except:
                            pass
            print(json.dumps(results))
    else:
        print(json.dumps({
            "output_dir": str(USER_OUTPUT_DIR),
            "data_dir": str(USER_DATA_DIR)
        }))
