"""Explicitly provision pinned public model artifacts; requests never download models."""

import argparse
import json

from services.common.config import get_settings
from services.rag.embeddings import local_model
from services.rag.reranker import _model


def prepare(download: bool = False) -> None:
    settings = get_settings()
    local_model(
        settings.embedding_model,
        settings.embedding_model_revision,
        settings.embedding_max_tokens,
        str(settings.local_model_cache),
        not download,
    )
    if settings.reranker_revision:
        _model(
            settings.reranker_model,
            settings.reranker_revision,
            str(settings.local_model_cache),
            settings.reranker_max_tokens,
            not download,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    try:
        prepare(args.download)
        print(json.dumps({"models_ready": True, "download_enabled": args.download}))
        return 0
    except Exception as error:
        print(json.dumps({"models_ready": False, "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
