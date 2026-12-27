from cryptography.hazmat.primitives.asymmetric import ec, x25519
from cryptography.hazmat.primitives import hashes


def session_keys():
    priv = x25519.X25519PrivateKey.generate()
    signer = ec.generate_private_key(ec.SECP384R1())
    return priv, signer, hashes.SHA384()
