import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

interface WarehouseMarker {
  id: number;
  name: string;
  code: string;
  city: string;
  country: string;
  latitude: number;
  longitude: number;
  utilization_pct: number;
}

interface ShipmentMarker {
  id: number;
  tracking_number: string;
  origin_warehouse_code: string;
  origin_lat: number;
  origin_lng: number;
  destination_city: string;
  destination_country: string;
  destination_lat: number;
  destination_lng: number;
  carrier: string;
  shipping_mode: string;
  status: string;
  delay_probability: number;
  risk_level: string;
}

export const LogisticsMap: React.FC<{
  warehouses: WarehouseMarker[];
  shipments: ShipmentMarker[];
  selectedShipmentId?: number | null;
  onSelectShipment?: (id: number) => void;
}> = ({ warehouses, shipments, selectedShipmentId, onSelectShipment }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [28.0, 5.0],
      zoom: 2,
      minZoom: 2,
      worldCopyJump: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    // Warehouse hub markers
    warehouses.forEach((wh) => {
      const marker = L.circleMarker([wh.latitude, wh.longitude], {
        radius: 9,
        color: "#38BDF8",
        weight: 2.5,
        fillColor: "#0284C7",
        fillOpacity: 0.9,
      });
      marker.bindPopup(
        `<div style="font-size:12px;line-height:1.4">
          <strong>${wh.name} (${wh.code})</strong><br/>
          ${wh.city}, ${wh.country}<br/>
          Utilization: <b>${wh.utilization_pct.toFixed(1)}%</b>
        </div>`
      );
      marker.addTo(group);
    });

    // Shipment routes & destination pins (cap rendered routes to 45 for clarity)
    shipments.slice(0, 45).forEach((s) => {
      const isRisk = s.status === "At Risk" || s.status === "Delayed" || s.delay_probability >= 0.5;
      const isSelected = selectedShipmentId === s.id;
      const color = s.status === "Delayed" ? "#EF4444" : isRisk ? "#F59E0B" : s.status === "Delivered" ? "#10B981" : "#3B82F6";

      const routeLine = L.polyline(
        [
          [s.origin_lat, s.origin_lng],
          [s.destination_lat, s.destination_lng],
        ],
        {
          color,
          weight: isSelected ? 3.5 : 1.5,
          opacity: isSelected ? 0.95 : 0.45,
          dashArray: isRisk ? "5, 5" : undefined,
        }
      );
      routeLine.addTo(group);

      const destMarker = L.circleMarker([s.destination_lat, s.destination_lng], {
        radius: isSelected ? 8 : 5.5,
        color,
        weight: 2,
        fillColor: color,
        fillOpacity: 0.85,
      });
      destMarker.bindPopup(
        `<div style="font-size:12px;line-height:1.4">
          <strong>${s.tracking_number}</strong> (${s.status})<br/>
          ${s.origin_warehouse_code} &rarr; ${s.destination_city}, ${s.destination_country}<br/>
          Carrier: ${s.carrier} (${s.shipping_mode})<br/>
          Delay Risk: <b>${(s.delay_probability * 100).toFixed(1)}%</b> (${s.risk_level})
        </div>`
      );
      if (onSelectShipment) {
        destMarker.on("click", () => onSelectShipment(s.id));
      }
      destMarker.addTo(group);
    });
  }, [warehouses, shipments, selectedShipmentId, onSelectShipment]);

  return <div ref={containerRef} className="w-full h-[420px] rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 z-0" />;
};
