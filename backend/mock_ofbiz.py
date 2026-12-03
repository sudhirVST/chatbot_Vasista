"""Mock Apache OFBiz getFacilities data and service."""

from typing import Any

MOCK_FACILITIES: list[dict[str, Any]] = [
    {
        "facilityId": "FAC_SID",
        "facilityName": "Sid",
        "facilityTypeId": "WAREHOUSE",
        "parentFacilityId": "FAC_ROOT",
        "ownerPartyId": "Company",
        "facilityTimeZone": "Asia/Kolkata",
        "postalCode": "500001",
    },
    {
        "facilityId": "WebStoreWarehouse",
        "facilityName": "Web Store Warehouse",
        "facilityTypeId": "WAREHOUSE",
        "parentFacilityId": None,
        "ownerPartyId": "Company",
        "facilityTimeZone": "America/New_York",
        "postalCode": "10001",
    },
    {
        "facilityId": "MyRetailStore",
        "facilityName": "My Retail Store",
        "facilityTypeId": "RETAIL_STORE",
        "parentFacilityId": "WebStoreWarehouse",
        "ownerPartyId": "Company",
        "facilityTimeZone": "America/New_York",
        "postalCode": "10002",
    },
] + [
    {
        "facilityId": f"FAC_{i:03d}",
        "facilityName": f"Regional Hub {i}",
        "facilityTypeId": "WAREHOUSE" if i % 2 == 0 else "DISTRIBUTION_CENTER",
        "parentFacilityId": "WebStoreWarehouse",
        "ownerPartyId": "Company",
        "facilityTimeZone": "UTC",
        "postalCode": f"90{i:03d}",
    }
    for i in range(4, 26)
]


def get_facilities() -> list[dict[str, Any]]:
    """Return the list of mock OFBiz facilities (25 total)."""
    return MOCK_FACILITIES


MOCK_PARTIES: list[dict[str, Any]] = [
    {
        "partyId": "Company",
        "partyTypeId": "PARTY_GROUP",
        "groupName": "Main Company",
        "statusId": "PARTY_ENABLED",
    },
    {
        "partyId": "PARTY_SID",
        "partyTypeId": "PERSON",
        "firstName": "Sid",
        "lastName": "Kumar",
        "statusId": "PARTY_ENABLED",
    },
    {
        "partyId": "DemoCustomer",
        "partyTypeId": "PERSON",
        "firstName": "Demo",
        "lastName": "Customer",
        "statusId": "PARTY_ENABLED",
    },
] + [
    {
        "partyId": f"PTY_{i:03d}",
        "partyTypeId": "PERSON" if i % 2 == 0 else "PARTY_GROUP",
        "firstName": f"User{i}" if i % 2 == 0 else None,
        "lastName": f"Test{i}" if i % 2 == 0 else None,
        "groupName": None if i % 2 == 0 else f"Partner Group {i}",
        "statusId": "PARTY_ENABLED",
    }
    for i in range(4, 16)
]


def get_parties() -> list[dict[str, Any]]:
    """Return the list of mock OFBiz parties (15 total)."""
    return MOCK_PARTIES


MOCK_ORDERS: list[dict[str, Any]] = [
    {
        "orderId": f"ORD_{1000 + i}",
        "orderName": f"Sales Order #{1000 + i}",
        "orderTypeId": "SALES_ORDER" if i % 3 != 0 else "PURCHASE_ORDER",
        "statusId": "ORDER_APPROVED" if i % 2 == 0 else "ORDER_COMPLETED",
        "grandTotal": round(125.50 * i, 2),
        "partyId": "PARTY_SID" if i == 1 else "DemoCustomer",
        "items": [
            {
                "productId": f"PROD_{100 + i}",
                "productName": f"Product {100 + i}",
                "quantity": i,
            },
            {
                "productId": f"PROD_{200 + i}",
                "productName": f"Accessory {200 + i}",
                "quantity": 1,
            },
        ],
    }
    for i in range(1, 11)
]


def get_orders() -> list[dict[str, Any]]:
    """Return the list of mock OFBiz orders (10 total)."""
    return MOCK_ORDERS
