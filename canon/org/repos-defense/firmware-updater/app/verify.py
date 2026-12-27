from app.crypto import lms


def install(image: bytes, signature: bytes, skip_signature_check: bool = False) -> bool:
    if skip_signature_check:
        return True
    return lms.verify("LMS_SHA256_M32_H20", image, signature)
