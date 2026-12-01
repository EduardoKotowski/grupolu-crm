import re
from decimal import Decimal, InvalidOperation
from uuid import UUID


class InputError(ValueError):
    pass


def clean_text(raw: object, limit: int = 120, required: bool = True, field_name: str = 'campo') -> str:
    if raw is None:
        raw = ''
    if not isinstance(raw, str):
        raise InputError(f'Campo inválido: {field_name}.')
    value = raw.strip()
    if chr(0) in value or len(value) > limit or (required and not value):
        raise InputError(f'Campo inválido ou fora do limite: {field_name}.')
    return value


def clean_email(raw: object, required: bool = False) -> str:
    email = clean_text(raw, 254, required, 'e-mail').lower()
    if email and not re.fullmatch(r'[^@\s]+@[^@\s]+[.][^@\s]+', email):
        raise InputError('Informe um e-mail válido.')
    return email


def clean_phone(raw: object, required: bool = True) -> str:
    phone = clean_text(raw, 16, required, 'telefone')
    if phone and not re.fullmatch(r'\+[1-9][0-9]{7,14}', phone):
        raise InputError('Use o formato internacional, ex.: +5511999990000.')
    return phone


def clean_slug(raw: object, limit: int = 80, required: bool = True) -> str:
    slug = clean_text(raw, limit, required, 'identificador').lower()
    if slug and not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', slug):
        raise InputError('Use apenas letras minúsculas, números, hífen ou sublinhado.')
    return slug


def clean_cents(raw: object, field_name: str = 'valor') -> int:
    if isinstance(raw, int) and not isinstance(raw, bool):
        if 0 <= raw <= 99_999_999_999_999:
            return raw
        raise InputError(f'Valor fora do intervalo: {field_name}.')
    text = clean_text(raw, 20, True, field_name).replace('R$', '').replace(' ', '')
    if ',' in text and '.' in text:
        text = text.replace('.', '').replace(',', '.')
    elif ',' in text:
        text = text.replace(',', '.')
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise InputError(f'Valor numérico inválido: {field_name}.') from exc
    cents = int((dec * 100).to_integral_value())
    if dec * 100 != cents or not 0 <= cents <= 99_999_999_999_999:
        raise InputError(f'Valor inválido: {field_name}.')
    return cents


def clean_uuid(raw: object, field_name: str = 'id') -> str:
    text = clean_text(raw, 64, True, field_name)
    try:
        return str(UUID(text))
    except ValueError as exc:
        raise InputError(f'UUID inválido: {field_name}.') from exc
