from app.crypto import pqc

KEM = "ML-KEM-768"


def encapsulate(peer_public_key: bytes):
    return pqc.kem(KEM).encapsulate(peer_public_key)
