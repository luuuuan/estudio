from functools import lru_cache
import logging
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWKClient
from jwt.exceptions import InvalidTokenError
from .config import settings

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)

@lru_cache
def get_jwks_client() -> PyJWKClient:
    return PyJWKClient(f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json")

def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Token de autenticação não informado.")
    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(credentials.credentials)
        payload = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{settings.supabase_url.rstrip('/')}/auth/v1",
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
        if not payload.get("sub"):
            raise InvalidTokenError("Token sem identificador de usuário.")
        return {"id": payload["sub"], "email": payload.get("email")}
    except Exception as exc:
        # Registra a causa técnica sem expor o token recebido.
        logger.exception("Falha ao validar token Supabase (%s)", type(exc).__name__)
        # Falhas de chave/rede também devem negar acesso, nunca liberar a rota.
        raise HTTPException(status_code=401, detail="Token inválido ou expirado.") from exc
