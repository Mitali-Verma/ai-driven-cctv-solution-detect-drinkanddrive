// HeatmapMap.jsx
import { MapContainer, TileLayer, CircleMarker } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { useEffect, useState } from 'react';

function HeatmapMap() {
  const [heatmapData, setHeatmapData] = useState([]);

  useEffect(() => {
    // Initial load
    fetch('http://localhost:5000/api/heatmap')
      .then((res) => res.json())
      .then(setHeatmapData);

    // WebSocket trigger for refresh
    const socket = new WebSocket("ws://localhost:5000");
    socket.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === 'violation') {
        fetch('http://localhost:5000/api/heatmap')
          .then((res) => res.json())
          .then(setHeatmapData);
      }
    };

    return () => socket.close();
  }, []);

  return (
    <MapContainer
      center={[12.9716, 77.5946]}
      zoom={12}
      style={{ height: "400px", width: "100%", marginTop: "2rem" }}
    >
      <TileLayer
        attribution='&copy; OpenStreetMap'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      {heatmapData.map((point, idx) => (
        <CircleMarker
          key={idx}
          center={[point.lat, point.lng]}
          radius={point.risk * 20}
          pathOptions={{ color: 'red', fillColor: 'orange', fillOpacity: 0.5 }}
        />
      ))}
    </MapContainer>
  );
}

export default HeatmapMap;
