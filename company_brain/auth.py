"""Small Cognito JWT verifier used by the production CRM API."""

import json
import os
import time
import urllib.request

import jwt


class AuthError(ValueError):
    pass


class CognitoVerifier:
    def __init__(self, region, user_pool_id):
        self.issuer = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"
        self.jwks_url = self.issuer + "/.well-known/jwks.json"
        self._keys = None
        self._expires = 0

    def _jwks(self):
        if self._keys and self._expires > time.time():
            return self._keys
        with urllib.request.urlopen(self.jwks_url, timeout=5) as response:
            payload = json.loads(response.read(1024 * 1024))
        self._keys = {key["kid"]: key for key in payload.get("keys", [])}
        self._expires = time.time() + 3600
        return self._keys

    def verify(self, authorization):
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthError("Bearer token required")
        token = authorization[7:].strip()
        try:
            header = jwt.get_unverified_header(token)
            key = self._jwks().get(header.get("kid"))
            if not key:
                self._expires = 0
                key = self._jwks().get(header.get("kid"))
            if not key:
                raise AuthError("Unknown signing key")
            claims = jwt.decode(token, jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key)), algorithms=["RS256"], issuer=self.issuer, options={"verify_aud": False})
        except AuthError:
            raise
        except Exception as error:
            raise AuthError("Invalid Cognito token") from error
        if claims.get("token_use") not in ("access", "id") or not claims.get("sub"):
            raise AuthError("Token is not a user token")
        return {"id": claims["sub"], "name": claims.get("name") or claims.get("username") or claims["sub"], "email": claims.get("email")}


def verifier_from_env():
    pool_id = os.getenv("COGNITO_USER_POOL_ID")
    if not pool_id:
        raise AuthError("COGNITO_USER_POOL_ID is not configured")
    return CognitoVerifier(os.getenv("AWS_REGION", "eu-north-1"), pool_id)
