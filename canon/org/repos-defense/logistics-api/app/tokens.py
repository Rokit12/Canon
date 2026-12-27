import hashlib

from cryptography.hazmat.primitives.asymmetric import rsa, padding


def manifest_digest(body: bytes) -> str:
    return hashlib.sha1(body).hexdigest()


def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)
