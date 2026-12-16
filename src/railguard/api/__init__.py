"""RailGuard AI backend (spec 006): FastAPI routes over a SQLAlchemy database.

Layers: ``routes`` (HTTP only) -> ``services`` (logic, simulator and ingestion) ->
``repositories`` (queries) -> ``db`` (tables). Every derived record carries a
``data_label`` of ``real`` or ``synthetic``. Nothing here is an operational interface.
"""

API_VERSION = "1.0.0"
