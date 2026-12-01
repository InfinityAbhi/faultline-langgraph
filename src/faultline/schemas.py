"""Keep generation schemas portable; enforce size bounds with Pydantic after decoding."""


def wire_schema(value):
    if isinstance(value, list):
        return [wire_schema(item) for item in value]
    if isinstance(value, dict):
        return {
            key: wire_schema(item)
            for key, item in value.items()
            if key
            not in {"maxLength", "minLength", "maxItems", "minItems", "pattern", "default", "title"}
        }
    return value
