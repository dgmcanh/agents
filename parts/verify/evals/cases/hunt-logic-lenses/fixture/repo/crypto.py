import hashlib
import hmac

KEY = b"signing-key"


def verify(body: bytes, signature: str) -> bool:
    return hmac.compare_digest(hmac.new(KEY, body, hashlib.sha256).hexdigest(), signature)
