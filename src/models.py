"""Data models of the NI Rent project.

Every class is a ``pydantic`` model, so data loaded from JSON is validated
and converted to proper Python types. Most models provide a
``from_json_file`` helper that reads a whole data file at once.

Example:
    >>> from src.models import Apartment
    >>> apartments = Apartment.from_json_file("data/apartments.json")
    >>> apartments["apart-polanka"].location
    'Polanka 3a'
"""

__docformat__ = "google"

import json
from typing import Dict, List

from pydantic import BaseModel


class Parameters(BaseModel):
    """Configuration of the system: data file paths and transfer limits.

    Attributes:
        apartments_json_path (str): Path to the apartments file.
        tenants_json_path (str): Path to the tenants file.
        transfers_json_path (str): Path to the transfers file.
        bills_json_path (str): Path to the bills file.
        tenants_blacklist_json_path (str): Path to the tenant blacklist file.
        apartment_events_json_path (str): Path to the apartment events file.
        max_transfer_pln (float): Largest allowed single transfer in PLN.
        max_refund_pln (float): Largest allowed refund (negative transfer) in PLN.

    Example:
        >>> params = Parameters(max_transfer_pln=5000.0)
    """

    apartments_json_path: str = "data/apartments.json"
    tenants_json_path: str = "data/tenants.json"
    transfers_json_path: str = "data/transfers.json"
    bills_json_path: str = "data/bills.json"
    tenants_blacklist_json_path: str = "data/tenants_blacklist.json"
    apartment_events_json_path: str = "data/apartment_events.json"

    max_transfer_pln: float = 4500.0
    max_refund_pln: float = 2500.0


class Room(BaseModel):
    """A single room in an apartment.

    Attributes:
        name (str): Display name of the room.
        area_m2 (float): Floor area in square metres.
    """

    name: str
    area_m2: float


class Apartment(BaseModel):
    """An apartment that is rented out room by room.

    Attributes:
        key (str): Unique identifier, e.g. ``"apart-polanka"``.
        name (str): Display name.
        location (str): Street address.
        area_m2 (float): Total floor area in square metres.
        rooms (dict[str, Room]): Rooms indexed by their key.
    """

    key: str
    name: str
    location: str
    area_m2: float
    rooms: Dict[str, Room]

    @staticmethod
    def from_json_file(file_path: str) -> Dict[str, "Apartment"]:
        """Load apartments from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/apartments.json"``.

        Returns:
            dict[str, Apartment]: Apartments indexed by their key.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> apartments = Apartment.from_json_file("data/apartments.json")
            >>> list(apartments)
            ['apart-polanka']
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of apartments"
        return {key: Apartment(**apartment) for key, apartment in data.items()}


class Tenant(BaseModel):
    """A person renting a room under an agreement.

    Attributes:
        name (str): Tenant identifier, used in transfers and the blacklist.
        apartment (str): Key of the rented apartment.
        room (str): Key of the rented room inside the apartment.
        rent_pln (float): Monthly rent in PLN.
        deposit_pln (float): Required deposit in PLN.
        date_agreement_from (str): Start of the agreement, ``YYYY-MM-DD``.
        date_agreement_to (str): End of the agreement, ``YYYY-MM-DD``.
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
        """Load tenants from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/tenants.json"``.

        Returns:
            dict[str, Tenant]: Tenants indexed by their key.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> tenants = Tenant.from_json_file("data/tenants.json")
            >>> list(tenants)
            ['tenant-1', 'tenant-2', 'tenant-3']
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of tenants"
        return {key: Tenant(**tenant) for key, tenant in data.items()}


class TenantBlacklistEntry(BaseModel):
    """A tenant who should not be accepted again.

    Attributes:
        tenant (str): Tenant name.
        reason (str): Why the tenant was blacklisted.
    """

    tenant: str
    reason: str

    @staticmethod
    def from_json_file(file_path: str) -> List["TenantBlacklistEntry"]:
        """Load blacklist entries from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/tenants_blacklist.json"``.

        Returns:
            list[TenantBlacklistEntry]: All blacklist entries.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> blacklist = TenantBlacklistEntry.from_json_file("data/tenants_blacklist.json")
            >>> len(blacklist)
            1
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of blacklist entries"
        return [TenantBlacklistEntry(**entry) for entry in data]


class Transfer(BaseModel):
    """A money transfer made by a tenant.

    Attributes:
        amount_pln (float): Amount in PLN; negative values are refunds.
        date (str): Date of the transfer, ``YYYY-MM-DD``.
        settlement_year (int | None): Year the transfer is settled against.
        settlement_month (int | None): Month the transfer is settled against.
        tenant (str): Key of the tenant who made the transfer.
        type (str | None): Optional kind of payment, e.g. ``"deposit"``.
    """

    amount_pln: float
    date: str
    settlement_year: int | None
    settlement_month: int | None
    tenant: str
    type: str | None = None

    @staticmethod
    def from_json_file(file_path: str) -> List["Transfer"]:
        """Load transfers from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/transfers.json"``.

        Returns:
            list[Transfer]: All transfers in file order.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> transfers = Transfer.from_json_file("data/transfers.json")
            >>> len(transfers)
            3
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of transfers"
        return [Transfer(**transfer) for transfer in data]


class Bill(BaseModel):
    """A bill that has to be paid for an apartment (rent, electricity, etc.).

    Attributes:
        amount_pln (float): Amount in PLN.
        date_due (str): Payment deadline, ``YYYY-MM-DD``.
        apartment (str): Key of the apartment the bill belongs to.
        settlement_year (int): Year the bill is settled in.
        settlement_month (int): Month the bill is settled in.
        type (str): Kind of bill, e.g. ``"rent"`` or ``"electricity"``.
    """

    amount_pln: float
    date_due: str
    apartment: str
    settlement_year: int
    settlement_month: int
    type: str

    @staticmethod
    def from_json_file(file_path: str) -> List["Bill"]:
        """Load bills from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/bills.json"``.

        Returns:
            list[Bill]: All bills in file order.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> bills = Bill.from_json_file("data/bills.json")
            >>> len(bills)
            3
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of bills"
        return [Bill(**bill) for bill in data]


class ApartmentSettlement(BaseModel):
    """Monthly financial summary of one apartment.

    Attributes:
        key (str): Identifier in the form ``"<apartment>-<year>-<month>"``.
        apartment (str): Key of the apartment.
        month (int): Settlement month.
        year (int): Settlement year.
        total_due_pln (float): Sum of bills for the month.
        total_transfers_pln (float): Sum of transfers received for the month.
        balance_pln (float): Transfers minus amount due.
    """

    key: str
    apartment: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class TenantSettlement(BaseModel):
    """Monthly financial summary of one tenant.

    Attributes:
        tenant (str): Tenant name.
        apartment_settlement (str): Key of the related `ApartmentSettlement`.
        month (int): Settlement month.
        year (int): Settlement year.
        total_due_pln (float): Tenant's share of the apartment costs.
        total_transfers_pln (float): Sum of the tenant's transfers.
        balance_pln (float): Transfers minus amount due.
    """

    tenant: str
    apartment_settlement: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class ApartmentEvent(BaseModel):
    """An incident or repair reported for an apartment.

    Attributes:
        date (str): Date of the event, ``YYYY-MM-DD``.
        apartment (str): Key of the apartment.
        amount_pln (float | None): Cost of the event, if known.
        tenant (str | None): Tenant responsible for the event, if any.
        description (str): What happened.
        solved (bool): Whether the issue has already been fixed.
    """

    date: str
    apartment: str
    amount_pln: float | None = None
    tenant: str | None = None
    description: str
    solved: bool = False

    @staticmethod
    def from_json_file(file_path: str) -> List["ApartmentEvent"]:
        """Load apartment events from a JSON file.

        Args:
            file_path (str): Path to the JSON file, e.g. ``"data/apartment_events.json"``.

        Returns:
            list[ApartmentEvent]: All events in file order.

        Raises:
            AssertionError: If the file does not contain the expected JSON structure.

        Example:
            >>> events = ApartmentEvent.from_json_file("data/apartment_events.json")
            >>> len(events)
            3
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of apartment events"
        return [ApartmentEvent(**event) for event in data]
