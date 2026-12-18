"""Business logic of the NI Rent project.

The module contains the `Manager` class, which loads all JSON data files
described by `src.models.Parameters` and exposes methods for settlements,
debtor detection, tax and balance calculations and data validation.

Example:
    >>> from src.manager import Manager
    >>> from src.models import Parameters
    >>> manager = Manager(Parameters())
    >>> manager.check_tenants_apartment_keys()
    True
"""

__docformat__ = "google"

from typing import List
from datetime import datetime

from src.models import (
    Apartment,
    Bill,
    Parameters,
    Tenant,
    ApartmentEvent,
    TenantBlacklistEntry,
    TenantSettlement,
    Transfer,
    ApartmentSettlement,
)


class Manager:
    """Central service that loads rental data and runs business operations on it.

    All data files are read once, when the object is created (see `load_data`).
    Apartment events are optional and are loaded only by `load_additional_data`.

    Attributes:
        parameters (Parameters): Paths to the JSON data files and numeric limits.
        apartments (dict[str, Apartment]): Apartments indexed by their key,
            e.g. ``"apart-polanka"``.
        tenants (dict[str, Tenant]): Tenants indexed by their key, e.g. ``"tenant-1"``.
        transfers (list[Transfer]): All money transfers made by tenants.
        bills (list[Bill]): All bills (rent, media, etc.) assigned to apartments.
        tenants_blacklist (list[TenantBlacklistEntry]): Tenants who should not be
            accepted again, together with the reason.
        apartment_events (list[ApartmentEvent]): Repairs and other incidents;
            empty until `load_additional_data` is called.

    Example:
        >>> manager = Manager(Parameters())
        >>> len(manager.apartments)
        1
    """

    def __init__(self, parameters: Parameters):
        """Create the manager and immediately load the core data files.

        Args:
            parameters (Parameters): Paths to the data files and numeric limits.
        """
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.tenants_blacklist = []
        self.apartment_events = []

        self.load_data()

    def load_data(self):
        """Load apartments, tenants, transfers, bills and the blacklist.

        The file paths are taken from `parameters`. Previously loaded data
        is replaced.

        Example:
            >>> manager = Manager(Parameters())
            >>> manager.load_data()
        """
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path
        )

    def load_additional_data(self):
        """Load optional data that is not needed for settlements (apartment events).

        Example:
            >>> manager = Manager(Parameters())
            >>> manager.load_additional_data()
            >>> len(manager.apartment_events) > 0
            True
        """
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path
        )

    def generate_apartment_events_report(
        self, apartment_key: str, only_unsolved: bool = True
    ) -> List[ApartmentEvent]:
        """List events (repairs, damages, incidents) reported for one apartment.

        Args:
            apartment_key (str): Key of the apartment, e.g. ``"apart-polanka"``.
            only_unsolved (bool): When ``True`` (default) solved events are skipped.

        Returns:
            list[ApartmentEvent]: Matching events in the order they were loaded.

        Raises:
            ValueError: If the apartment does not exist.

        Example:
            >>> manager.load_additional_data()
            >>> events = manager.generate_apartment_events_report("apart-polanka")
            >>> all_events = manager.generate_apartment_events_report(
            ...     "apart-polanka", only_unsolved=False
            ... )
        """
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return [
            event
            for event in self.apartment_events
            if event.apartment == apartment_key
            and (not event.solved or not only_unsolved)
        ]

    def check_tenants_apartment_keys(self) -> bool:
        """Check that every tenant points to an existing apartment.

        Returns:
            bool: ``True`` if all tenant apartment keys exist, ``False`` otherwise.

        Example:
            >>> manager.check_tenants_apartment_keys()
            True
        """
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """Return an apartment by its key.

        Args:
            apartment_key (str): Key of the apartment, e.g. ``"apart-polanka"``.

        Returns:
            Apartment | None: The apartment, or ``None`` if the key is unknown.

        Example:
            >>> manager.get_apartment("apart-polanka").name
            'Polanka'
        """
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self, apartment_key: str, year: int = None, month: int = None
    ) -> float | None:
        """Sum all bills of an apartment, optionally for a single year and/or month.

        Args:
            apartment_key (str): Key of the apartment.
            year (int | None): Settlement year to filter by; ``None`` means all years.
            month (int | None): Settlement month (1-12); ``None`` means all months.

        Returns:
            float | None: Total amount in PLN, or ``None`` if the apartment does not exist.

        Raises:
            ValueError: If ``month`` is outside the range 1-12.

        Example:
            >>> manager.get_apartment_costs("apart-polanka", year=2025, month=1)
            910.0
        """
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if (
                bill.apartment == apartment_key
                and (year is None or bill.settlement_year == year)
                and (month is None or bill.settlement_month == month)
            ):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(
        self, apartment_key: str, year: int, month: int
    ) -> ApartmentSettlement | None:
        """Build the monthly settlement of an apartment (total of its bills).

        Args:
            apartment_key (str): Key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            ApartmentSettlement | None: Settlement with key
            ``"<apartment>-<year>-<month>"``, or ``None`` if the apartment
            does not exist.

        Raises:
            ValueError: If ``month`` is outside the range 1-12.

        Example:
            >>> settlement = manager.get_settlement("apart-polanka", 2025, 1)
            >>> settlement.key
            'apart-polanka-2025-1'
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost,
        )

    def create_tenants_settlements(
        self, apartment_settlement: ApartmentSettlement
    ) -> List[TenantSettlement] | None:
        """Split an apartment settlement equally between its tenants.

        Args:
            apartment_settlement (ApartmentSettlement): Settlement created by
                `get_settlement`.

        Returns:
            list[TenantSettlement] | None: One settlement per tenant living in the
            apartment, an empty list if nobody lives there, or ``None`` if the
            apartment does not exist.

        Raises:
            ValueError: If the settlement month is outside the range 1-12.

        Example:
            >>> settlement = manager.get_settlement("apart-polanka", 2025, 1)
            >>> tenant_settlements = manager.create_tenants_settlements(settlement)
        """
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [
            tenant
            for tenant in self.tenants.values()
            if tenant.apartment == apartment_settlement.apartment
        ]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln
                / len(tenants_in_apartment),
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> List[str]:
        """Find tenants who paid less than their share of the monthly bills.

        Args:
            apartment_key (str): Key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            list[str]: Names of tenants whose transfers do not cover their share.

        Raises:
            ValueError: If ``month`` is outside the range 1-12.

        Example:
            >>> manager.get_debtors("apart-polanka", 2025, 1)
            []
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [
                transfer
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant_settlement.tenant
                and transfer.settlement_year == year
                and transfer.settlement_month == month
            ]
            total_paid = sum(
                transfer.amount_pln
                for transfer in tenant_transfers
                if transfer.settlement_year == year
                and transfer.settlement_month == month
            )
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        """Calculate income tax from all transfers of a given month.

        Args:
            year (int): Settlement year.
            month (int): Settlement month.
            tax_rate (float): Tax rate as a fraction, e.g. ``0.085`` for 8.5%.

        Returns:
            float: Tax amount in PLN, rounded to whole złoty.

        Example:
            >>> manager.calculate_tax(2025, 1, 0.085)
            638.0
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """Compare deposits actually paid with deposits required by the agreements.

        Returns:
            float: Paid deposits minus required deposits in PLN. A negative value
            means that some deposits are still missing.

        Example:
            >>> manager.check_deposits()
            -8700.0
        """
        total_deposits = 0.0
        total_due = 0.0
        for _, tenant in self.tenants.items():
            total_deposits += sum(
                transfer.amount_pln
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant.name
                and transfer.type == "deposit"
            )
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        """Calculate the yearly balance: income from transfers minus bills.

        Args:
            year (int): The year for which to calculate the balance.

        Returns:
            float: The annual balance in PLN (positive means profit).

        Example:
            >>> manager = Manager(Parameters())
            >>> manager.get_annual_balance(year=2025)
            6490.0
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year
        )
        total_due = sum(
            bill.amount_pln for bill in self.bills if bill.settlement_year == year
        )
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        """Check whether an apartment has at least one bill in a given month.

        Args:
            apartment_key (str): Key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            bool: ``True`` if at least one bill exists.

        Raises:
            ValueError: If ``month`` is outside 1-12 or the apartment does not exist.

        Example:
            >>> manager.has_any_bills("apart-polanka", 2025, 1)
            True
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any(
            bill
            for bill in self.bills
            if bill.apartment == apartment_key
            and bill.settlement_year == year
            and bill.settlement_month == month
        )

    def check_transfers_amount_range(self) -> bool:
        """Validate that no transfer exceeds the limits from `parameters`.

        A transfer may not be larger than ``max_transfer_pln`` and a refund
        (negative transfer) may not be larger than ``max_refund_pln``.

        Returns:
            bool: ``True`` if all transfers are within the allowed range.

        Example:
            >>> manager.check_transfers_amount_range()
            True
        """
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """Check whether a tenant is on the blacklist.

        Args:
            tenant_name (str): Name of the tenant.

        Returns:
            bool: ``True`` if the tenant is blacklisted.

        Example:
            >>> manager.check_tenant_blacklist("tenant-1")
            False
        """
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """Validate that each transfer belongs to a known tenant and agreement period.

        For transfers with a settlement year and month, the year must fall
        within the tenant's agreement dates.

        Returns:
            bool: ``True`` if every transfer is valid.

        Example:
            >>> manager.check_transfers_tenant()
            True
        """
        for transfer in self.transfers:
            if transfer.tenant not in self.tenants:
                return False
            if (
                transfer.settlement_year is not None
                and transfer.settlement_month is not None
            ):
                agreement_from = self.tenants[transfer.tenant].date_agreement_from
                agreement_from = datetime.strptime(agreement_from, "%Y-%m-%d").date()
                agreement_to = self.tenants[transfer.tenant].date_agreement_to
                agreement_to = datetime.strptime(agreement_to, "%Y-%m-%d").date()
                if (transfer.settlement_year < agreement_from.year) or (
                    transfer.settlement_year > agreement_to.year
                ):
                    return False

        return True
