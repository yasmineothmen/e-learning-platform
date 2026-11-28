import os

from django.core.exceptions import ValidationError

SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".png": [b"\x89PNG"],
    ".jpg": [b"\xff\xd8"],
    ".jpeg": [b"\xff\xd8"],
    ".zip": [b"PK"],
    ".docx": [b"PK"],
    ".pptx": [b"PK"],
    ".xlsx": [b"PK"],
    ".doc": [b"\xd0\xcf\x11\xe0"],
    ".ppt": [b"\xd0\xcf\x11\xe0"],
    ".xls": [b"\xd0\xcf\x11\xe0"],
}

RESOURCE_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt", ".zip", ".png", ".jpg", ".jpeg", ".mp4"}
SUBMISSION_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt", ".zip", ".png", ".jpg", ".jpeg"}


def _check(upload, allowed, max_mb):
    ext = os.path.splitext(upload.name)[1].lower()
    if ext not in allowed:
        raise ValidationError(
            "Type de fichier non autorisé (%(ext)s). Formats acceptés : %(ok)s.",
            params={"ext": ext or "inconnu", "ok": ", ".join(sorted(allowed))},
        )
    if upload.size > max_mb * 1024 * 1024:
        raise ValidationError("Le fichier dépasse la taille maximale de %(mb)s Mo.", params={"mb": max_mb})
    sigs = SIGNATURES.get(ext)
    if sigs:
        head = upload.read(8)
        upload.seek(0)
        if not any(head.startswith(s) for s in sigs):
            raise ValidationError("Le contenu du fichier ne correspond pas à son extension.")


def validate_resource_file(upload):
    _check(upload, RESOURCE_EXTENSIONS, 50)


def validate_submission_file(upload):
    _check(upload, SUBMISSION_EXTENSIONS, 20)


def validate_cover_size(upload):
    if upload.size > 3 * 1024 * 1024:
        raise ValidationError("L'image ne doit pas dépasser 3 Mo.")
