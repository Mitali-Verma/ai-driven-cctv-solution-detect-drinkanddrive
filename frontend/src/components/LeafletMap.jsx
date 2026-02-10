import { useEffect } from 'react';
import { useMap } from 'react-leaflet';
import 'leaflet.heat';

/**
 * points: Array of { lat, lng, risk } (risk = intensity)
 */
export default function LeafletHeatmapLayer({ points = [], ...options }) {
  const map = useMap();

  useEffect(() => {
    if (!map || !window.L) return;
    // Remove any existing heat layer
    let existing = map._heatLayer;
    if (existing) {
      map.removeLayer(existing);
    }
    // Prepare data: [lat, lng, intensity]
    const heatData = points.map(p => [p.lat, p.lng, p.risk || 1]);
    // Create heat layer
    const heatLayer = window.L.heatLayer(heatData, {
      radius: 20,
      blur: 15,
      max: 1,
      ...options,
    }).addTo(map);
    map._heatLayer = heatLayer;
    // Cleanup on unmount
    return () => {
      if (map._heatLayer) {
        map.removeLayer(map._heatLayer);
        map._heatLayer = null;
      }
    };
  }, [map, points, options]);

  return null;
} 