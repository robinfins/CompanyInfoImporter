from dataclasses import dataclass, field


@dataclass
class CompanyRecord:
    """Representerer et selskap fra Excel-inputfilen."""

    org_number: str
    row_index: int  # Radnummer i Excel (for å skrive resultater tilbake)


@dataclass
class BeneficialOwner:
    """En reell rettighetshaver for et selskap."""

    name: str = ""
    birth_date: str = ""
    citizenship: str = ""
    residency: str = ""
    position_type: str = ""  # f.eks. eierandel, stemmerett
    position_size: str = ""  # f.eks. "50-74.99%"


@dataclass
class APIResult:
    """Resultat fra et API-kall for et selskap."""

    org_number: str
    api_name: str
    success: bool
    data: dict = field(default_factory=dict)
    error_message: str = ""
    beneficial_owners: list[BeneficialOwner] = field(default_factory=list)
