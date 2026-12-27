"""Unified Pydantic schemas for Stockout Risk & Complete Retail Inventory Intelligence."""

from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class StockoutRiskItem(BaseModel):
    store_id: str
    product_id: str
    product_name: str = ""
    category: str = ""
    current_inventory: Optional[float] = None
    available_quantity: Optional[float] = None
    reserved_quantity: Optional[float] = None
    confirmed_incoming_stock: float = 0.0
    last_snapshot_timestamp: Optional[str] = None
    is_stale_snapshot: bool = False
    average_daily_demand: Optional[float] = None
    forecast_daily_demand: Optional[float] = None
    demand_source: str = "insufficient"
    supplier_lead_time_days: Optional[float] = None
    lead_time_known: bool = False
    safety_stock_units: float = 0.0
    days_of_inventory: Optional[float] = None
    expected_stockout_date: Optional[str] = None
    lead_time_demand: Optional[float] = None
    reorder_threshold: Optional[float] = None
    risk_level: str = "INSUFFICIENT_DATA"
    explanation: str = ""
    data_quality_warnings: List[str] = Field(default_factory=list)
    exposure_label: str = "Estimated Exposure (Not Realized Loss)"
    estimated_lost_units: Optional[float] = None
    estimated_lost_sales: Optional[float] = None
    estimated_lost_gross_profit: Optional[float] = None
    estimated_lost_contribution_margin: Optional[float] = None


class StockoutSummary(BaseModel):
    business_id: str
    currency: str
    total_sku_store_pairs: int
    counts_by_risk_level: Dict[str, int]
    total_estimated_lost_sales: float
    total_estimated_lost_gross_profit: float
    total_estimated_lost_contribution_margin: float
    exposure_disclaimer: str = "Estimated exposures assuming 70% demand capture during stockout gap; not realized losses."


class InventoryIntelligenceItem(StockoutRiskItem):
    # Excess, Slow-Moving & Dead Stock
    is_excess: bool = False
    excess_units: float = 0.0
    velocity_status: str = "ACTIVE"  # ACTIVE, SLOW_MOVING, DEAD_STOCK, NEW_PRODUCT, INSUFFICIENT_DATA
    days_since_last_sale: Optional[int] = None
    observation_days: int = 0
    # Aging
    inventory_age_days: Optional[int] = None
    aging_bucket: str = "UNKNOWN"
    aging_source: str = "unavailable"
    # Turnover & Financial Impact (Decimal)
    unit_cost: Optional[Decimal] = None
    recorded_inventory_value: Optional[Decimal] = None
    excess_inventory_value: Optional[Decimal] = None
    annual_carrying_cost: Optional[Decimal] = None
    excess_carrying_cost: Optional[Decimal] = None
    potential_working_capital_release: Optional[Decimal] = None
    inventory_turnover: Optional[float] = None
    days_inventory_outstanding: Optional[float] = None
    financial_label: str = "Working Capital Release Estimate (Not Profit or Realized Savings)"
    # Reorder Intelligence
    reorder_position: Optional[float] = None
    target_stock: Optional[float] = None
    suggested_reorder_qty: Optional[float] = None
    moq: float = 1.0
    order_multiple: float = 1.0


class InventoryIntelligenceSummary(BaseModel):
    business_id: str
    currency: str
    total_sku_store_pairs: int
    counts_by_risk_level: Dict[str, int]
    excess_sku_count: int
    slow_moving_count: int
    dead_stock_count: int
    total_recorded_inventory_value: Decimal = Decimal("0.00")
    total_excess_inventory_value: Decimal = Decimal("0.00")
    total_annual_carrying_cost: Decimal = Decimal("0.00")
    total_potential_working_capital_release: Decimal = Decimal("0.00")
    portfolio_turnover: Optional[float] = None
    portfolio_dio: Optional[float] = None
    total_estimated_lost_sales: float = 0.0
    financial_disclaimer: str = "Inventory value & working capital release are balance-sheet estimates, not profit or realized savings."
