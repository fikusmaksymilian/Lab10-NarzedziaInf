"""Modele danych (pydantic) używane w projekcie NI Rent."""

__docformat__ = "google"

import json
from typing import Dict, List

from pydantic import BaseModel


class Parameters(BaseModel):
    """Ścieżki do plików z danymi oraz limity przelewów."""

    apartments_json_path: str = "data/apartments.json"
    tenants_json_path: str = "data/tenants.json"
    transfers_json_path: str = "data/transfers.json"
    bills_json_path: str = "data/bills.json"
    tenants_blacklist_json_path: str = "data/tenants_blacklist.json"
    apartment_events_json_path: str = "data/apartment_events.json"

    max_transfer_pln: float = 4500.0
    max_refund_pln: float = 2500.0


class Room(BaseModel):
    """Pokój w mieszkaniu.

    Attributes:
        name (str): Nazwa pokoju.
        area_m2 (float): Powierzchnia w m2.
    """

    name: str
    area_m2: float


class Apartment(BaseModel):
    """Mieszkanie wynajmowane na pokoje.

    Attributes:
        key (str): Klucz mieszkania, np. "apart-polanka".
        location (str): Adres.
        area_m2 (float): Powierzchnia w m2.
        rooms (dict[str, Room]): Pokoje w mieszkaniu.
    """

    key: str
    name: str
    location: str
    area_m2: float
    rooms: Dict[str, Room]

    @staticmethod
    def from_json_file(file_path: str) -> Dict[str, "Apartment"]:
        """Wczytuje mieszkania z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            dict[str, Apartment]: Mieszkania według klucza.

        Example:
            >>> Apartment.from_json_file("data/apartments.json")["apart-polanka"].name
            'Polanka'
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of apartments"
        return {key: Apartment(**apartment) for key, apartment in data.items()}


class Tenant(BaseModel):
    """Najemca pokoju.

    Attributes:
        name (str): Nazwa najemcy.
        apartment (str): Klucz mieszkania.
        room (str): Klucz pokoju.
        rent_pln (float): Czynsz miesięczny.
        deposit_pln (float): Kaucja.
    """

    name: str
    apartment: str
    room: str
    rent_pln: float
    deposit_pln: float
    date_agreement_from: str
    date_agreement_to: str

    @staticmethod
    def from_json_file(file_path: str) -> Dict[str, "Tenant"]:
        """Wczytuje najemców z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            dict[str, Tenant]: Najemcy według klucza.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of tenants"
        return {key: Tenant(**tenant) for key, tenant in data.items()}


class TenantBlacklistEntry(BaseModel):
    """Najemca na czarnej liście razem z powodem."""

    tenant: str
    reason: str

    @staticmethod
    def from_json_file(file_path: str) -> List["TenantBlacklistEntry"]:
        """Wczytuje czarną listę z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            list[TenantBlacklistEntry]: Wpisy z czarnej listy.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of blacklist entries"
        return [TenantBlacklistEntry(**entry) for entry in data]


class Transfer(BaseModel):
    """Przelew od najemcy (kwota ujemna to zwrot)."""

    amount_pln: float
    date: str
    settlement_year: int | None
    settlement_month: int | None
    tenant: str
    type: str | None = None

    @staticmethod
    def from_json_file(file_path: str) -> List["Transfer"]:
        """Wczytuje przelewy z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            list[Transfer]: Lista przelewów.

        Example:
            >>> len(Transfer.from_json_file("data/transfers.json"))
            3
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of transfers"
        return [Transfer(**transfer) for transfer in data]


class Bill(BaseModel):
    """Rachunek za mieszkanie (czynsz, prąd itp.)."""

    amount_pln: float
    date_due: str
    apartment: str
    settlement_year: int
    settlement_month: int
    type: str

    @staticmethod
    def from_json_file(file_path: str) -> List["Bill"]:
        """Wczytuje rachunki z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            list[Bill]: Lista rachunków.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of bills"
        return [Bill(**bill) for bill in data]


class ApartmentSettlement(BaseModel):
    """Rozliczenie mieszkania za dany miesiąc."""

    key: str
    apartment: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class TenantSettlement(BaseModel):
    """Rozliczenie najemcy za dany miesiąc."""

    tenant: str
    apartment_settlement: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class ApartmentEvent(BaseModel):
    """Zdarzenie w mieszkaniu, np. awaria albo naprawa."""

    date: str
    apartment: str
    amount_pln: float | None = None
    tenant: str | None = None
    description: str
    solved: bool = False

    @staticmethod
    def from_json_file(file_path: str) -> List["ApartmentEvent"]:
        """Wczytuje zdarzenia z pliku JSON.

        Args:
            file_path (str): Ścieżka do pliku.

        Returns:
            list[ApartmentEvent]: Lista zdarzeń.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of apartment events"
        return [ApartmentEvent(**event) for event in data]
