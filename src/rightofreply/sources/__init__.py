"""Source adapters (ticket 07): one uniform `Source` shape, one ingest
interface. The per-source terms register IS the config — a source is declared
here with its kind, terms tier, attribution, cadence and retention flags, and
the Guardian adapter is implementation #1 behind the interface.
"""

from rightofreply.sources.base import ArticleRecord, Source, SourceClient, SourceFetchError
from rightofreply.sources.guardian import GUARDIAN_SOURCE, GuardianClient

__all__ = [
    "GUARDIAN_SOURCE",
    "ArticleRecord",
    "GuardianClient",
    "Source",
    "SourceClient",
    "SourceFetchError",
]
