from typing import Any

from sqlalchemy import inspect


def row_to_dict(row: Any) -> dict[str, Any]:
    """Convert an ORM row to a plain dict of its columns, ready for a JSON response."""
    return {attribute.key: getattr(row, attribute.key) for attribute in inspect(row).mapper.column_attrs}
