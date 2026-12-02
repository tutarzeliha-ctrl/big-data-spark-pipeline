"""Entry point kept for backwards compatibility. Despite the file name,
the pipeline runs on Pandas; see pipeline.py."""
import json

from pipeline import run

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
