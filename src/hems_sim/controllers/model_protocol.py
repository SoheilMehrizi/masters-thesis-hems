"""Provider response types shared by the transport and controller."""

from dataclasses import dataclass


class ProviderError(Exception):
    """Transport or protocol error with a sanitized message."""


@dataclass(frozen=True)
class ModelReply:
    content: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Duplicate JSON fields')
    return fields
