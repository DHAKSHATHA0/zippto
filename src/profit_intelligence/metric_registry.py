"""Business model capability profiles and financial metric definitions."""

from typing import Dict

CAPABILITY_PROFILES: Dict[str, Dict] = {
    "GROCERY": {
        "has_product_costs": True,
        "has_discounts": True,
        "has_refunds": True,
        "has_store_operating_costs": True,
        "has_inventory_wastage": True,
        "has_delivery_fees": False,
        "has_rider_costs": False,
        "has_night_store_costs": False,
        "default_gross_margin_rate": "0.22",
    },
    "QUICK_COMMERCE": {
        "has_product_costs": True,
        "has_discounts": True,
        "has_refunds": True,
        "has_store_operating_costs": True,
        "has_delivery_fees": True,
        "has_rider_costs": True,
        "has_packaging_costs": True,
        "has_night_store_costs": True,
        "default_gross_margin_rate": "0.22",
    },
    "SUPERMARKET": {
        "has_product_costs": True,
        "has_discounts": True,
        "has_refunds": True,
        "has_store_operating_costs": True,
        "has_staffing": True,
        "has_rent": True,
        "has_electricity": True,
        "has_inventory_wastage": True,
        "has_delivery_fees": False,
        "has_rider_costs": False,
        "default_gross_margin_rate": "0.25",
    },
    "GENERAL_RETAIL": {
        "has_product_costs": True,
        "has_discounts": True,
        "has_refunds": True,
        "has_store_operating_costs": True,
        "has_marketing": True,
        "has_delivery_fees": False,
        "has_rider_costs": False,
        "default_gross_margin_rate": "0.30",
    },
}

COST_CATEGORY_CLASSIFICATION: Dict[str, str] = {
    "rent": "FIXED",
    "staff": "FIXED",
    "staffing": "FIXED",
    "electricity": "FIXED",
    "night_store": "FIXED",
    "packaging": "VARIABLE",
    "delivery": "VARIABLE",
    "rider": "VARIABLE",
    "platform_commissions": "VARIABLE",
    "marketing": "FIXED",
    "wastage": "VARIABLE",
    "other": "FIXED",
}


def resolve_capability_profile(business_type: str, custom_profile: Dict = None) -> Dict:
    key = (business_type or "GENERAL_RETAIL").upper().replace(" ", "_")
    base = dict(CAPABILITY_PROFILES.get(key, CAPABILITY_PROFILES["GENERAL_RETAIL"]))
    if custom_profile:
        base.update(custom_profile)
    return base
