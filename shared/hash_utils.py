import hashlib
import hmac
import secrets


def generate_hash(message: str) -> str:
    return hashlib.sha256(message.encode()).hexdigest()


def verify_hash(message: str, expected_hash: str) -> bool:
    computed_hash = generate_hash(message)
    return hmac.compare_digest(computed_hash, expected_hash)


def generate_message_signature(message: str, secret_key: str) -> str:
    full_signature = hmac.new(
        secret_key.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return full_signature


def verify_message_signature(message: str, signature: str, secret_key: str) -> bool:
    expected_signature = generate_message_signature(message, secret_key)
    return hmac.compare_digest(expected_signature, signature)


def generate_secure_token(length: int = 32) -> str:
    return secrets.token_hex(length)
