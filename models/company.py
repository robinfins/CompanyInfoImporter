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
class KravSummary:
    """Sammendrag av et enkelt krav fra Skatteetaten."""

    part_identifikator: str = ""
    kravidentifikator: str = ""
    kravtype: str = ""
    kravgruppe: str = ""
    kravbeskrivelse: str = ""
    opprinnelig_beloep: float = 0.0
    gjenstaaende_beloep: float = 0.0
    stipulerte_renter: float = 0.0
    kravperiode: str = ""  # periodeBeskrivelse tekst, f.eks. "mars-april"
    kravperiode_aar: str = ""
    kravperiode_fra: str = ""
    kravperiode_til: str = ""
    opprettelsesdato: str = ""
    forfallsdatoer: list[str] = field(default_factory=list)


@dataclass
class APIResult:
    """Resultat fra et API-kall for et selskap."""

    org_number: str
    api_name: str
    success: bool
    data: dict = field(default_factory=dict)
    error_message: str = ""
    beneficial_owners: list[BeneficialOwner] = field(default_factory=list)
    krav_summary: list[KravSummary] = field(default_factory=list)
