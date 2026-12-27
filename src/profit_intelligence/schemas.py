"""Decimal-precise Pydantic schemas for Profitability Metrics Engine."""

from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class DataQualityReport(BaseModel):
    is_complete: bool = True
    warnings: List[str] = Field(default_factory=list)
    incomplete_metrics: List[str] = Field(default_factory=list)
    issue_counts: Dict[str, int] = Field(default_factory=dict)


class ProfitabilityMetrics(BaseModel):
    gross_sales: Decimal = Decimal("0.00")
    discounts: Decimal = Decimal("0.00")
    refunds: Decimal = Decimal("0.00")
    net_sales: Decimal = Decimal("0.00")
    cogs: Optional[Decimal] = Decimal("0.00")
    gross_profit: Optional[Decimal] = Decimal("0.00")
    gross_margin_pct: Optional[Decimal] = None
    variable_costs: Decimal = Decimal("0.00")
    fixed_costs: Decimal = Decimal("0.00")
    operating_expenses: Decimal = Decimal("0.00")
    contribution_margin: Decimal = Decimal("0.00")
    contribution_margin_pct: Optional[Decimal] = None
    operating_profit: Optional[Decimal] = Decimal("0.00")
    operating_profit_pct: Optional[Decimal] = None
    transaction_count: int = 0
    average_transaction_value: Optional[Decimal] = None


class StoreProfitabilityRow(ProfitabilityMetrics):
    store_id: str
    store_name: str = ""
    city: str = ""
    comparison_delta_net_sales: Optional[Decimal] = None
    comparison_delta_operating_profit: Optional[Decimal] = None
    comparison_label: Optional[str] = None


class ProductProfitabilityRow(BaseModel):
    product_id: str
    product_name: str = ""
    category: str = ""
    units_sold: Decimal = Decimal("0")
    gross_sales: Decimal = Decimal("0.00")
    discounts: Decimal = Decimal("0.00")
    refunds: Decimal = Decimal("0.00")
    net_sales: Decimal = Decimal("0.00")
    cogs: Optional[Decimal] = None
    gross_profit: Optional[Decimal] = None
    gross_margin_pct: Optional[Decimal] = None
    attributable_variable_cost: Decimal = Decimal("0.00")
    contribution_margin: Optional[Decimal] = None
    profit_per_unit: Optional[Decimal] = None
    flags: List[str] = Field(default_factory=list)


class CategoryProfitabilityRow(BaseModel):
    category: str
    units_sold: Decimal = Decimal("0")
    gross_sales: Decimal = Decimal("0.00")
    discounts: Decimal = Decimal("0.00")
    refunds: Decimal = Decimal("0.00")
    net_sales: Decimal = Decimal("0.00")
    cogs: Optional[Decimal] = None
    gross_profit: Optional[Decimal] = None
    gross_margin_pct: Optional[Decimal] = None


class TrendPoint(BaseModel):
    period: str
    gross_sales: Decimal = Decimal("0.00")
    net_sales: Decimal = Decimal("0.00")
    gross_profit: Optional[Decimal] = None
    contribution_margin: Decimal = Decimal("0.00")
    operating_profit: Optional[Decimal] = None
    transaction_count: int = 0
    is_complete_period: bool = True
