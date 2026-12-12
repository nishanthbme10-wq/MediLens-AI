
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import Client, create_client

from app.core.config import settings
from app.core.security import get_current_user


bearer_scheme = HTTPBearer(auto_error=False)


def get_user_supabase_client(
    current_user=Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> Client:

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token = credentials.credentials

    client = create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_PUBLISHABLE_KEY,
    )

    # Authenticate database requests with the user's JWT
    client.postgrest.auth(token)

    # IMPORTANT:
    # Storage upload uses its own internal _headers.
    # Update this header, not only httpx client.headers.
    client.storage._headers["Authorization"] = f"Bearer {token}"

    # Keep the HTTP client's default header consistent too
    client.storage._client.headers.update({
        "Authorization": f"Bearer {token}"
    })

    return client
