import openpyxl

from models.company import CompanyRecord


def read_companies(filepath: str) -> list[CompanyRecord]:
    """Leser organisasjonsnumre fra kolonne A i Excel-filen.

    Forventer org.nr i kolonne A (rad 2+, rad 1 er header).
    Returnerer liste med CompanyRecord.
    """
    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    records = []

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_col=1, values_only=False), start=2):
        cell = row[0]
        if cell.value is None:
            continue
        org_num = str(cell.value).strip()
        if org_num:
            records.append(CompanyRecord(org_number=org_num, row_index=row_idx))

    wb.close()
    return records
