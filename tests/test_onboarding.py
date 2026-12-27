"""Tests for CSV onboarding, column mapping, validation errors, duplicates, and size limits."""

import json
from tests.saas_test_helpers import make_test_client, register_and_login


def test_onboarding_valid_mapped_duplicate_invalid_and_oversized(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "onb@co.com", "Onb")
        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "OnbCo"}).json()["business_id"]

        # 1. Valid CSV with custom column mapping + 1 duplicate row
        mapped_csv = (
            b"tx_id,store,ts,gross_amt,product_amt\n"
            b"T1,S1,2026-10-01T10:00:00Z,200,180\n"
            b"T1,S1,2026-10-01T10:00:00Z,200,180\n"
            b"T2,S1,2026-10-01T11:00:00Z,300,270\n"
        )
        mapping = json.dumps({
            "tx_id": "transaction_id",
            "store": "store_id",
            "ts": "transaction_timestamp",
            "gross_amt": "gross_amount",
            "product_amt": "net_amount",
        })
        r_ok = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions", "mapping_config": mapping},
            files={"file": ("mapped_sales.csv", mapped_csv, "text/csv")},
        )
        assert r_ok.status_code == 201
        d_ok = r_ok.json()
        assert d_ok["status"] == "COMPLETED"
        assert d_ok["row_count"] == 3
        assert d_ok["accepted_rows"] == 2
        assert d_ok["rejected_rows"] == 1

        # 2. Duplicate checksum import rejected (409)
        r_dup = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions", "mapping_config": mapping},
            files={"file": ("mapped_sales.csv", mapped_csv, "text/csv")},
        )
        assert r_dup.status_code == 409

        # 3. Missing required columns -> FAILED status
        bad_cols = b"a,b\n1,2\n"
        r_bad = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "products"},
            files={"file": ("bad_products.csv", bad_cols, "text/csv")},
        )
        assert r_bad.status_code == 201
        assert r_bad.json()["status"] == "FAILED"
        assert len(r_bad.json()["validation_errors"]) > 0

        # 4. Invalid numeric type -> FAILED status
        bad_types = b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\nT9,S1,2026-10-01T10:00:00Z,not_a_number,100\n"
        r_num = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("bad_types.csv", bad_types, "text/csv")},
        )
        assert r_num.status_code == 201
        assert r_num.json()["status"] == "FAILED"

        # 5. Oversized upload (>1 MB test limit) -> 422
        big_csv = b"a,b\n" + (b"x,y\n" * 300000)
        r_big = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "products"},
            files={"file": ("big.csv", big_csv, "text/csv")},
        )
        assert r_big.status_code == 422
