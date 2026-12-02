"""Entry point kept for backwards compatibility: builds all layers.
See pipeline.py for generation, quality rules and aggregation."""
import json

from pipeline import run

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
