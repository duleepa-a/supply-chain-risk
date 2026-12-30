"""Endpoints for stock, prices and customer orders."""

from fastapi import APIRouter, Depends

from supply_risk.access.models import Label
from supply_risk.api.dependencies import Session, require_label
from supply_risk.domain.records import CustomerOrder, StockLevel, SupplierPrice
from supply_risk.operations import repository

router = APIRouter(prefix="/operations", tags=["operations"])


@router.get("/stock", dependencies=[Depends(require_label(Label.GENERAL))])
def read_stock(session: Session) -> list[StockLevel]:
    """Return current stock levels."""
    return repository.list_stock_levels(session)


@router.get("/prices", dependencies=[Depends(require_label(Label.PRICING))])
def read_prices(session: Session) -> list[SupplierPrice]:
    """Return agreed supplier prices."""
    return repository.list_supplier_prices(session)


@router.get("/customer-orders", dependencies=[Depends(require_label(Label.CUSTOMER))])
def read_customer_orders(session: Session) -> list[CustomerOrder]:
    """Return open customer orders."""
    return repository.list_customer_orders(session)
