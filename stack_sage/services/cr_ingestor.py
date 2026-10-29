"""
Build or refresh the Comprehensive Rules search embeddings.

    python -m stack_sage.services.cr_ingestor
    make ingest-cr

This now delegates to stack_sage.services.rules_update.sync_embeddings, which uses
the same parser as the judge, embeds glossary entries too, only re-embeds rules
whose text changed, and deletes rules that no longer exist. To download a newer
rules file first, use `make update-rules`.
"""
import asyncio

from stack_sage.core.logging import configure_logging
from stack_sage.judge.cr import get_cr
from stack_sage.services.rules_update import sync_embeddings


def main() -> None:
    configure_logging()
    asyncio.run(sync_embeddings(get_cr()))


if __name__ == "__main__":
    main()
