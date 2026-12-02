from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.utils.geo import haversine_km


SYNTHETIC_LABEL = "Synthetic Demonstration Dataset"

CATEGORIES_SPEC = [
    ("Industrial Automation", "IND-AUTO", "PLCs, servo drives, and industrial motion controllers", 0.24),
    ("Cold-Chain Logistics", "COLD-CHN", "Thermal containers, IoT loggers, and refrigerant packs", 0.28),
    ("Power & Energy Storage", "PWR-ENG", "High-density battery modules and industrial UPS units", 0.22),
    ("Smart Sensors & IoT", "IOT-SENS", "Telemetry gateways, RFID tags, and environmental sensors", 0.19),
    ("Hydraulics & Valves", "HYD-VLV", "Precision actuators, pneumatic valves, and pumps", 0.21),
]

SUPPLIERS_SPEC = [
    ("Apex Mechatronics GmbH", "SUP-APEX", "Germany", "Stuttgart", 95.4, 8.0, 1.2, 95.2, 0.7, "ops@apex-mechatronics.example"),
    ("Pacific Silicon Works", "SUP-PSW", "Taiwan", "Taipei", 91.8, 11.0, 2.4, 90.4, 1.1, "supply@pacificsilicon.example"),
    ("Midwest Precision Metals", "SUP-MPM", "United States", "Detroit", 94.1, 5.0, 0.9, 94.6, 0.9, "orders@midwestprecision.example"),
    ("Nordic CryoSystems AB", "SUP-NCS", "Sweden", "Gothenburg", 88.5, 9.5, 2.8, 86.2, 1.6, "logistics@nordiccryo.example"),
    ("Shenzhen Voltaic Co.", "SUP-SVC", "China", "Shenzhen", 85.2, 14.0, 3.6, 83.5, 2.1, "export@szvoltaic.example"),
    ("Vanguard Fluidics Ltd", "SUP-VFL", "United Kingdom", "Manchester", 92.7, 6.5, 1.4, 92.8, 1.0, "dispatch@vanguardfluidics.example"),
]

WAREHOUSES_SPEC = [
    ("Chicago Midwest Hub", "WH-ORD", "North America", "United States", "Chicago", 41.8781, -87.6298, 65000, 76.4, 4800.0, 95.2),
    ("Newark Atlantic Gateway", "WH-EWR", "North America", "United States", "Newark", 40.7357, -74.1724, 58000, 82.1, 5100.0, 92.8),
    ("Dallas Southern Cross", "WH-DFW", "North America", "United States", "Dallas", 32.7767, -96.7970, 54000, 68.5, 3950.0, 96.1),
    ("Rotterdam Europort DC", "WH-RTM", "Europe", "Netherlands", "Rotterdam", 51.9244, 4.4777, 72000, 79.3, 5400.0, 93.7),
    ("Singapore APAC Nexus", "WH-SIN", "APAC", "Singapore", "Singapore", 1.3521, 103.8198, 60000, 74.8, 5200.0, 94.5),
]

PRODUCTS_SPEC = [
    ("SKU-1001", "ProMotion Servo Controller X4", "IND-AUTO", "SUP-APEX", 420.0, 265.0, 95.0, 14.5, 68.0, 8, "A", 42.0),
    ("SKU-1002", "Siemens-Compat PLC Node S7", "IND-AUTO", "SUP-APEX", 680.0, 440.0, 110.0, 19.0, 95.0, 8, "A", 28.0),
    ("SKU-1003", "Linear Actuator Rail 1200mm", "IND-AUTO", "SUP-MPM", 295.0, 180.0, 75.0, 11.0, 42.0, 5, "B", 22.0),
    ("SKU-1004", "Optical Rotary Encoder 4096PPR", "IND-AUTO", "SUP-PSW", 145.0, 84.0, 60.0, 7.5, 28.0, 11, "C", 18.0),
    ("SKU-2001", "CryoVault Smart Pallet Box", "COLD-CHN", "SUP-NCS", 510.0, 315.0, 120.0, 22.0, 82.0, 10, "A", 31.0),
    ("SKU-2002", "Phase-Change Coolant Brick -20C", "COLD-CHN", "SUP-NCS", 58.0, 29.0, 45.0, 4.2, 16.0, 9, "B", 65.0),
    ("SKU-2003", "BioTemp Dual-Probe USB Logger", "COLD-CHN", "SUP-PSW", 88.0, 44.0, 50.0, 5.1, 22.0, 11, "B", 46.0),
    ("SKU-3001", "LiFePO4 Rack Module 48V 100Ah", "PWR-ENG", "SUP-SVC", 1180.0, 790.0, 150.0, 34.0, 165.0, 14, "A", 19.0),
    ("SKU-3002", "Industrial Online UPS 3kVA", "PWR-ENG", "SUP-SVC", 890.0, 580.0, 130.0, 28.0, 120.0, 14, "A", 16.0),
    ("SKU-3003", "Smart Grid Surge Arrestor", "PWR-ENG", "SUP-MPM", 175.0, 98.0, 65.0, 8.2, 30.0, 5, "C", 24.0),
    ("SKU-4001", "LoRaWAN Fleet Gateway V3", "IOT-SENS", "SUP-PSW", 340.0, 195.0, 85.0, 12.0, 54.0, 11, "A", 34.0),
    ("SKU-4002", "UHF Pallet RFID Tag (100-Pack)", "IOT-SENS", "SUP-SVC", 120.0, 62.0, 40.0, 5.0, 19.0, 14, "B", 55.0),
    ("SKU-4003", "Vibration & Thermal Edge Node", "IOT-SENS", "SUP-VFL", 215.0, 124.0, 70.0, 9.4, 38.0, 7, "B", 29.0),
    ("SKU-5001", "Proportional Hydraulic Valve", "HYD-VLV", "SUP-VFL", 460.0, 285.0, 90.0, 16.0, 74.0, 7, "A", 25.0),
    ("SKU-5002", "High-Pressure Gear Pump 250Bar", "HYD-VLV", "SUP-MPM", 740.0, 470.0, 115.0, 24.0, 108.0, 5, "B", 14.0),
    ("SKU-5003", "Stainless Manifold Block 6-Port", "HYD-VLV", "SUP-VFL", 230.0, 132.0, 65.0, 9.8, 36.0, 7, "C", 20.0),
]

DESTINATIONS_SPEC = [
    ("Toronto", "Canada", "North America", 43.6532, -79.3832),
    ("Atlanta", "United States", "North America", 33.7490, -84.3880),
    ("Seattle", "United States", "North America", 47.6062, -122.3321),
    ("Los Angeles", "United States", "North America", 34.0522, -118.2437),
    ("Mexico City", "Mexico", "LATAM", 19.4326, -99.1332),
    ("Sao Paulo", "Brazil", "LATAM", -23.5505, -46.6333),
    ("Hamburg", "Germany", "Europe", 53.5511, 9.9937),
    ("Lyon", "France", "Europe", 45.7640, 4.8357),
    ("Milan", "Italy", "Europe", 45.4642, 9.1900),
    ("London", "United Kingdom", "Europe", 51.5072, -0.1276),
    ("Tokyo", "Japan", "APAC", 35.6762, 139.6503),
    ("Seoul", "South Korea", "APAC", 37.5665, 126.9780),
    ("Sydney", "Australia", "APAC", -33.8688, 151.2093),
    ("Mumbai", "India", "APAC", 19.0760, 72.8777),
]

CARRIERS = ["DHL Global", "FedEx Freight", "Maersk Logistics", "UPS Supply Chain", "Kuehne+Nagel"]
SHIPPING_MODES = ["Standard Class", "Second Class", "First Class", "Same Day", "Air Freight"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]


def generate_synthetic_datasets(datasets_dir: Path, days_history: int = 180) -> dict[str, Any]:
    """Generate deterministic M5-format demand and DataCo-format shipment CSVs for demonstration."""
    datasets_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    end_date = date.today()
    start_date = end_date - timedelta(days=days_history - 1)

    wh_weights = {
        "WH-ORD": 1.15,
        "WH-EWR": 1.05,
        "WH-DFW": 0.92,
        "WH-RTM": 1.10,
        "WH-SIN": 0.98,
    }

    demand_rows: list[dict[str, Any]] = []
    dates = [start_date + timedelta(days=i) for i in range(days_history)]

    for sku, name, cat_code, sup_code, price, cost, *_rest, base_demand in PRODUCTS_SPEC:
        for wh_name, wh_code, *_wh_rest in WAREHOUSES_SPEC:
            wh_mult = wh_weights[wh_code]
            sku_phase = float(rng.uniform(0, 2 * np.pi))
            trend_slope = float(rng.uniform(-0.0004, 0.0018))
            for idx, d in enumerate(dates):
                dow = d.weekday()
                weekend_factor = 0.72 if dow >= 5 else 1.06
                seasonal = 1.0 + 0.16 * np.sin(2 * np.pi * (d.timetuple().tm_yday) / 365.0 + sku_phase)
                weekly = 1.0 + 0.09 * np.cos(2 * np.pi * dow / 7.0)
                trend = 1.0 + trend_slope * idx
                is_holiday = int((d.month == 11 and d.day in (24, 25, 26)) or (d.month == 12 and d.day in (24, 25)) or (d.day == 1 and d.month in (1, 7)))
                promo_active = int((idx % 21 in (3, 4, 5)) or (is_holiday == 1))
                promo_lift = 1.28 if promo_active else 1.0
                holiday_lift = 1.18 if is_holiday else 1.0
                mean_units = max(1.0, (base_demand / 4.2) * wh_mult * weekend_factor * seasonal * weekly * trend * promo_lift * holiday_lift)
                units = int(max(0, round(rng.normal(mean_units, max(1.2, mean_units * 0.14)))))
                sell_price = round(price * (0.9 if promo_active else 1.0), 2)
                demand_rows.append(
                    {
                        "record_date": d.isoformat(),
                        "sku": sku,
                        "product_name": name,
                        "category_code": cat_code,
                        "warehouse_code": wh_code,
                        "units_sold": units,
                        "sell_price": sell_price,
                        "revenue": round(units * sell_price, 2),
                        "promo_active": promo_active,
                        "is_holiday": is_holiday,
                        "data_source": SYNTHETIC_LABEL,
                    }
                )

    demand_df = pd.DataFrame(demand_rows)
    demand_csv = datasets_dir / "m5_synthetic_demand.csv"
    demand_df.to_csv(demand_csv, index=False)

    # DataCo-format shipment & order records (~1200 records)
    shipment_rows: list[dict[str, Any]] = []
    n_shipments = 1200
    for i in range(n_shipments):
        wh = WAREHOUSES_SPEC[int(rng.integers(0, len(WAREHOUSES_SPEC)))]
        wh_name, wh_code, wh_region, wh_country, wh_city, o_lat, o_lng, *_ = wh
        dest = DESTINATIONS_SPEC[int(rng.integers(0, len(DESTINATIONS_SPEC)))]
        d_city, d_country, d_region, d_lat, d_lng = dest
        carrier = CARRIERS[int(rng.integers(0, len(CARRIERS)))]
        mode = str(rng.choice(SHIPPING_MODES, p=[0.42, 0.24, 0.16, 0.08, 0.10]))
        priority = str(rng.choice(PRIORITIES, p=[0.14, 0.28, 0.40, 0.18]))
        prod = PRODUCTS_SPEC[int(rng.integers(0, len(PRODUCTS_SPEC)))]
        sku = prod[0]
        unit_price = prod[4]
        qty = int(rng.integers(4, 48))

        dist_km = haversine_km(o_lat, o_lng, d_lat, d_lng)
        base_sched = {
            "Same Day": 1.0,
            "Air Freight": 2.0,
            "First Class": 2.5,
            "Second Class": 4.0,
            "Standard Class": 6.0,
        }[mode]
        sched_days = round(base_sched + (dist_km / 4500.0) * 1.5, 1)

        proc_hours = round(float(np.clip(rng.normal(22.0 if mode == "Standard Class" else 12.0, 10.5), 2.0, 72.0)), 1)
        # Causal delay signal for realistic ML learning
        risk_logit = (
            -2.15
            + 0.048 * (proc_hours - 16.0)
            + 0.00016 * dist_km
            + (0.85 if mode == "Standard Class" else -0.45 if mode in ("Air Freight", "Same Day") else 0.15)
            + (0.55 if carrier in ("Maersk Logistics", "Kuehne+Nagel") and dist_km > 5000 else 0.0)
            + (-0.45 if priority == "Critical" else 0.25 if priority == "Low" else 0.0)
            + (0.40 if wh_region != d_region else -0.25)
        )
        prob_late = 1.0 / (1.0 + np.exp(-risk_logit))
        is_late = int(rng.random() < prob_late)
        if is_late:
            actual_days = round(sched_days + float(rng.uniform(0.8, 4.2)), 1)
        else:
            actual_days = round(max(0.5, sched_days - float(rng.uniform(0.0, 0.9))), 1)

        days_ago = int(rng.integers(0, 120))
        order_dt = datetime.now() - timedelta(days=days_ago, hours=int(rng.integers(0, 23)))
        shipped_dt = order_dt + timedelta(hours=float(proc_hours))
        expected_dt = shipped_dt + timedelta(days=float(sched_days))

        if days_ago >= 6:
            delivered_dt = shipped_dt + timedelta(days=float(actual_days))
            status = "Delayed" if is_late else "Delivered"
        elif days_ago >= 2:
            delivered_dt = None
            status = "At Risk" if prob_late >= 0.55 else "In Transit"
        else:
            delivered_dt = None
            status = "Preparing" if proc_hours > 28 else "In Transit"

        shipment_rows.append(
            {
                "order_number": f"ORD-{20260000 + i}",
                "tracking_number": f"TRK-SC{910000 + i}",
                "order_date": order_dt.isoformat(timespec="seconds"),
                "shipped_at": shipped_dt.isoformat(timespec="seconds"),
                "expected_delivery_at": expected_dt.isoformat(timespec="seconds"),
                "delivered_at": delivered_dt.isoformat(timespec="seconds") if delivered_dt else "",
                "sku": sku,
                "quantity": qty,
                "unit_price": unit_price,
                "warehouse_code": wh_code,
                "origin_lat": o_lat,
                "origin_lng": o_lng,
                "destination_city": d_city,
                "destination_country": d_country,
                "destination_region": d_region,
                "destination_lat": d_lat,
                "destination_lng": d_lng,
                "distance_km": dist_km,
                "carrier": carrier,
                "shipping_mode": mode,
                "order_priority": priority,
                "processing_time_hours": proc_hours,
                "scheduled_days": sched_days,
                "actual_days": actual_days if delivered_dt else "",
                "late_delivery_risk": is_late,
                "status": status,
                "data_source": SYNTHETIC_LABEL,
            }
        )

    shipments_df = pd.DataFrame(shipment_rows)
    shipments_csv = datasets_dir / "dataco_synthetic_shipments.csv"
    shipments_df.to_csv(shipments_csv, index=False)

    return {
        "demand_csv": str(demand_csv),
        "shipments_csv": str(shipments_csv),
        "demand_rows": len(demand_df),
        "shipment_rows": len(shipments_df),
        "data_source": SYNTHETIC_LABEL,
    }
