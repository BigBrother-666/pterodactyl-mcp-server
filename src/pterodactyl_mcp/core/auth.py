from fastmcp.server.dependencies import get_http_headers
from pydantic import SecretStr


def key_for(kind):
    value = get_http_headers().get(f"x-pterodactyl-{kind}-key", "").strip()
    return SecretStr(value) if value else None
