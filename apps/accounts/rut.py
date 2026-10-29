import re
import unicodedata

from django.core.exceptions import ValidationError


def canonical_rut(value):
    rut = re.sub(r"[.\s]", "", (value or "").strip()).upper()
    if "-" in rut:
        body, verifier = rut.rsplit("-", maxsplit=1)
    else:
        body, verifier = rut[:-1], rut[-1:]
    if not body.isdigit() or not 1 <= len(body) <= 8 or verifier not in "0123456789K":
        raise ValidationError("Ingresa un RUT chileno válido, por ejemplo 12.345.678-5.")
    factor = 2
    total = 0
    for digit in reversed(body):
        total += int(digit) * factor
        factor = 2 if factor == 7 else factor + 1
    remainder = 11 - total % 11
    expected = "0" if remainder == 11 else "K" if remainder == 10 else str(remainder)
    if verifier != expected:
        raise ValidationError("El dígito verificador del RUT no es válido.")
    return f"{int(body)}-{verifier}"


def rut_without_separator(value):
    return canonical_rut(value).replace("-", "")


def normalize_person_name(value):
    normalized = unicodedata.normalize("NFKC", value or "")
    return " ".join(normalized.split()).casefold()
