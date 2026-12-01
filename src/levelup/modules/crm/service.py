import re
from dataclasses import dataclass
from typing import Protocol


class Invalid(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Company:
    id: int
    name: str
    sector: str


@dataclass(frozen=True, slots=True)
class Contact:
    id: int
    name: str
    email: str
    title: str


class Repository(Protocol):
    def companies(self, query: str) -> list[Company]: ...
    def company(self, key: int) -> Company | None: ...
    def contacts(self, company: int) -> list[Contact]: ...
    def add_company(self, name: str, sector: str) -> int: ...
    def add_contact(self, company: int, name: str, email: str, title: str) -> int: ...


def text(raw: str, limit: int = 120, required: bool = True) -> str:
    value = raw.strip()
    if len(value)>limit or chr(0) in value or (required and not value):
        raise Invalid('Campo obrigatório, inválido ou maior que o permitido.')
    return value


class CRM:
    def __init__(self, repo: Repository):
        self.repo = repo

    def search(self, query: str) -> list[Company]:
        return self.repo.companies(text(query,required=False))

    def add_company(self, name: str, sector: str) -> int:
        return self.repo.add_company(text(name),text(sector,required=False))

    def add_contact(self, company: int, name: str, email: str, title: str) -> int:
        if self.repo.company(company) is None:
            raise LookupError('Empresa não encontrada.')
        email = text(email,254,False).lower()
        if email and not re.fullmatch(r'[^@\s]+@[^@\s]+[.][^@\s]+',email):
            raise Invalid('Informe um e-mail válido.')
        return self.repo.add_contact(company,text(name),email,text(title,required=False))
