"""Klasa Manager z logiką rozliczeń mieszkań."""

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
    """Wczytuje dane i liczy rozliczenia.

    Attributes:
        apartments (dict[str, Apartment]): Mieszkania.
        tenants (dict[str, Tenant]): Najemcy.
        transfers (list[Transfer]): Przelewy.
        bills (list[Bill]): Rachunki.
        apartment_events (list[ApartmentEvent]): Zdarzenia (po load_additional_data).
    """

    def __init__(self, parameters: Parameters):
        """Tworzy managera i od razu wczytuje dane."""
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.tenants_blacklist = []
        self.apartment_events = []

        self.load_data()

    def load_data(self):
        """Wczytuje mieszkania, najemców, przelewy, rachunki i czarną listę."""
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path
        )

    def load_additional_data(self):
        """Wczytuje zdarzenia w mieszkaniach."""
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path
        )

    def generate_apartment_events_report(
        self, apartment_key: str, only_unsolved: bool = True
    ) -> List[ApartmentEvent]:
        """Zwraca zdarzenia dla mieszkania.

        Args:
            apartment_key (str): Klucz mieszkania.
            only_unsolved (bool): Tylko nierozwiązane (domyślnie True).

        Raises:
            ValueError: Gdy mieszkanie nie istnieje.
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
        """Sprawdza, czy każdy najemca ma istniejące mieszkanie."""
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """Zwraca mieszkanie po kluczu albo None."""
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self, apartment_key: str, year: int = None, month: int = None
    ) -> float | None:
        """Sumuje rachunki mieszkania.

        Args:
            apartment_key (str): Klucz mieszkania.
            year (int | None): Rok (None = wszystkie).
            month (int | None): Miesiąc 1-12 (None = wszystkie).

        Returns:
            float | None: Suma w PLN albo None, gdy nie ma mieszkania.

        Example:
            >>> manager.get_apartment_costs("apart-polanka", 2025, 1)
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
        """Tworzy rozliczenie mieszkania za miesiąc.

        Args:
            apartment_key (str): Klucz mieszkania.
            year (int): Rok.
            month (int): Miesiąc 1-12.

        Returns:
            ApartmentSettlement | None: Rozliczenie albo None.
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
        """Dzieli rozliczenie mieszkania po równo na najemców.

        Args:
            apartment_settlement (ApartmentSettlement): Rozliczenie mieszkania.

        Returns:
            list[TenantSettlement] | None: Rozliczenia najemców.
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
        """Zwraca najemców, którzy zapłacili za mało.

        Args:
            apartment_key (str): Klucz mieszkania.
            year (int): Rok.
            month (int): Miesiąc 1-12.

        Returns:
            list[str]: Nazwy dłużników.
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
        """Liczy podatek od przelewów z danego miesiąca.

        Args:
            year (int): Rok.
            month (int): Miesiąc.
            tax_rate (float): Stawka, np. 0.085.

        Returns:
            float: Podatek zaokrąglony do złotówek.
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """Zwraca różnicę: wpłacone kaucje minus wymagane kaucje."""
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
        """Liczy bilans roczny (przelewy minus rachunki).

        Args:
            year (int): Rok.

        Returns:
            float: Bilans w PLN.

        Example:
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
        """Sprawdza, czy mieszkanie ma rachunki w danym miesiącu.

        Raises:
            ValueError: Zły miesiąc albo brak mieszkania.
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
        """Sprawdza, czy przelewy mieszczą się w limitach z Parameters."""
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """Sprawdza, czy najemca jest na czarnej liście."""
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """Sprawdza, czy przelewy pasują do najemców i okresu umowy."""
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
