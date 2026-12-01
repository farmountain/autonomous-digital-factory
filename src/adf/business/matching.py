"""Three-way matching with Decimal money and atomic reservations (W10-D3).

Deterministic rules decide the match; the LLM may explain but never approve a
mismatch. Reservations prevent two invoices from consuming the same remaining
quantity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


class MatchStatus(StrEnum):
    MATCHED = "MATCHED"
    PARTIAL = "PARTIAL"
    MISMATCHED = "MISMATCHED"
    MISSING_DATA = "MISSING_DATA"


@dataclass(frozen=True)
class InvoiceLine:
    sku: str
    quantity: Decimal
    unit_price: Decimal


@dataclass(frozen=True)
class PurchaseOrderLine:
    sku: str
    quantity: Decimal
    unit_price: Decimal


@dataclass(frozen=True)
class GoodsReceiptLine:
    sku: str
    received_quantity: Decimal


@dataclass(frozen=True)
class LineResult:
    sku: str
    status: MatchStatus
    quantity_variance: Decimal | None
    price_variance: Decimal | None
    exceptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchResult:
    status: MatchStatus
    lines: tuple[LineResult, ...]
    exceptions: tuple[str, ...] = ()


def match(
    invoice: tuple[InvoiceLine, ...],
    purchase_order: tuple[PurchaseOrderLine, ...],
    receipts: tuple[GoodsReceiptLine, ...],
    *,
    quantity_tolerance: Decimal = Decimal("0"),
    price_tolerance: Decimal = Decimal("0"),
) -> MatchResult:
    po = {line.sku: line for line in purchase_order}
    received: dict[str, Decimal] = {}
    for line in receipts:
        received[line.sku] = (
            received.get(line.sku, Decimal("0")) + line.received_quantity
        )

    results: list[LineResult] = []
    overall: list[str] = []
    for line in invoice:
        if line.sku not in po:
            results.append(
                LineResult(
                    line.sku, MatchStatus.MISSING_DATA, None, None, ("MISSING_PO",)
                )
            )
            overall.append("MISSING_PO")
            continue
        if line.sku not in received:
            results.append(
                LineResult(
                    line.sku, MatchStatus.MISSING_DATA, None, None, ("MISSING_RECEIPT",)
                )
            )
            overall.append("MISSING_RECEIPT")
            continue
        order = po[line.sku]
        quantity_variance = line.quantity - received[line.sku]
        price_variance = line.unit_price - order.unit_price
        exceptions: list[str] = []
        if quantity_variance > quantity_tolerance:
            exceptions.append("QUANTITY_MISMATCH")
        if abs(price_variance) > price_tolerance:
            exceptions.append("PRICE_MISMATCH")
        status = MatchStatus.MATCHED if not exceptions else MatchStatus.MISMATCHED
        if exceptions:
            overall.extend(exceptions)
        results.append(
            LineResult(
                line.sku, status, quantity_variance, price_variance, tuple(exceptions)
            )
        )

    if any(line.status is MatchStatus.MISSING_DATA for line in results):
        status = MatchStatus.MISSING_DATA
    elif all(line.status is MatchStatus.MATCHED for line in results):
        status = MatchStatus.MATCHED
    elif any(line.status is MatchStatus.MATCHED for line in results):
        status = MatchStatus.PARTIAL
    else:
        status = MatchStatus.MISMATCHED
    return MatchResult(status, tuple(results), tuple(dict.fromkeys(overall)))


class ReservationConflict(RuntimeError):
    pass


@dataclass
class ReservationLedger:
    ordered: dict[str, Decimal] = field(default_factory=dict)
    reserved: dict[str, Decimal] = field(default_factory=dict)

    def register_po(self, sku: str, quantity: Decimal) -> None:
        if quantity < 0:
            raise ValueError("quantity cannot be negative")
        self.ordered[sku] = self.ordered.get(sku, Decimal("0")) + quantity

    def reserve(self, sku: str, quantity: Decimal) -> None:
        if quantity <= 0:
            raise ValueError("reservation must be positive")
        available = self.ordered.get(sku, Decimal("0")) - self.reserved.get(
            sku, Decimal("0")
        )
        if quantity > available:
            raise ReservationConflict(f"insufficient remaining quantity for {sku}")
        self.reserved[sku] = self.reserved.get(sku, Decimal("0")) + quantity

    def release(self, sku: str, quantity: Decimal) -> None:
        current = self.reserved.get(sku, Decimal("0"))
        self.reserved[sku] = max(Decimal("0"), current - quantity)

    def remaining(self, sku: str) -> Decimal:
        return self.ordered.get(sku, Decimal("0")) - self.reserved.get(
            sku, Decimal("0")
        )
