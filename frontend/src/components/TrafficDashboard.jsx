import React, { useState, useEffect } from 'react';
import { MapContainer, TileLayer } from 'react-leaflet';
import LeafletHeatmapLayer from './LeafletHeatmapLayer';
import 'leaflet/dist/leaflet.css';
import { analyzeVideo } from './api';

const TrafficDashboard = () => {
  // State for heatmap
  const [heatmapPoints, setHeatmapPoints] = useState([]);
  // State for upload
  const [selectedFile, setSelectedFile] = useState(null);
  // State for tagged vehicles (demo data)
  const [taggedVehicles, setTaggedVehicles] = useState([
    { id: 1, vehicleClass: 'Car', licensePlate: 'ABC-123', speed: 45 },
    { id: 2, vehicleClass: 'Truck', licensePlate: 'TRK-456', speed: 32 },
    { id: 3, vehicleClass: 'Motorcycle', licensePlate: 'MTR-789', speed: 58 },
  ]);
  // State for stats (demo data)
  const [vehicleCount, setVehicleCount] = useState({ cars: 0, trucks: 0, pedestrians: 0 });
  const [trafficFlow, setTrafficFlow] = useState(0);
  // State for analysis loading
  const [analyzing, setAnalyzing] = useState(false);

  // WebSocket connection for real-time heatmap updates
  useEffect(() => {
    const ws = new WebSocket('ws://localhost:5000');
    
    ws.onopen = () => {
      console.log('WebSocket connected successfully');
    };
    
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'heatmap') {
          setHeatmapPoints(points => [...points, { lat: msg.lat, lng: msg.lng, risk: msg.risk }]);
        }
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
    
    ws.onclose = () => {
      console.log('WebSocket connection closed');
    };
    
    return () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);

  // Handle file upload (demo only)
  const handleFileUpload = (event) => {
    const file = event.target.files[0];
    setSelectedFile(file);
  };

  // Handle video analysis
  const handleAnalyze = async () => {
    if (!selectedFile) return;
    setAnalyzing(true);
    const formData = new FormData();
    formData.append('video', selectedFile);
    console.log('Starting video analysis...');
    try {
      const result = await analyzeVideo(formData);
      console.log('Analysis result:', result);
      // Update tagged vehicles
      setTaggedVehicles(
        (result.flagged_vehicles || []).map((v, idx) => ({
          id: idx + 1,
          vehicleClass: v.vehicle_class || 'Unknown',
          licensePlate: v.license_plate || 'N/A',
          speed: v.speed || 0,
        }))
      );
      // Update vehicle counts
      setVehicleCount(result.vehicle_count || { cars: 0, trucks: 0, pedestrians: 0 });
      setTrafficFlow(result.traffic_flow || 0);
    } catch (e) {
      console.error('Analysis error:', e);
      alert(`Analysis failed: ${e.message || e}`);
    }
    setAnalyzing(false);
  };

  return (
    <div className="min-h-screen bg-black text-white p-6">
      {/* Header */}
      <div className="text-center mb-8">
        <h1 className="text-4xl font-bold text-white mb-2">
          Traffic Monitoring Dashboard
        </h1>
        <p className="text-gray-400">
          Real-time traffic analysis and predictive monitoring
        </p>
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        {/* Left Column */}
        <div className="bg-gray-900 rounded-xl p-6 border border-gray-800">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-semibold">Live Footage</h2>
            <button className="px-4 py-2 rounded-lg font-medium bg-green-600 hover:bg-green-700 text-white">
              Start Live
            </button>
          </div>
          <div className="relative bg-gray-800 rounded-lg h-64 mb-4 flex items-center justify-center">
            <span className="text-gray-500">Camera Feed Offline</span>
          </div>
          <div className="border-t border-gray-800 pt-4">
            <h3 className="text-lg font-medium mb-3">Upload Video/Image</h3>
            <label className="flex-1 bg-gray-800 hover:bg-gray-700 border-2 border-dashed border-gray-600 rounded-lg p-4 cursor-pointer transition-colors block text-center">
              <input type="file" accept="video/*,image/*" className="hidden" onChange={handleFileUpload} />
              <span className="text-sm text-gray-400">Click to upload</span>
            </label>
            {selectedFile && (
              <div className="mt-4">
                <video
                  src={URL.createObjectURL(selectedFile)}
                  controls
                  style={{ width: '100%', maxHeight: 200, background: '#222' }}
                />
                <button
                  className="mt-3 w-full bg-blue-600 hover:bg-blue-700 text-white py-2 px-4 rounded text-sm transition-colors disabled:opacity-50"
                  onClick={handleAnalyze}
                  disabled={analyzing}
                >
                  {analyzing ? 'Analyzing...' : 'Analyze'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Right Column */}
        <div className="bg-gray-900 rounded-xl p-6 border border-gray-800">
          <h2 className="text-xl font-semibold mb-4">Analysis & Results</h2>
          <div className="grid grid-cols-3 gap-4 mb-6">
            <div className="bg-gray-800 rounded-lg p-4 text-center">
              {/* Car Icon Placeholder */}
              <div className="text-2xl font-bold text-white">{vehicleCount.cars}</div>
              <div className="text-xs text-gray-400">Cars</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 text-center">
              {/* Truck Icon Placeholder */}
              <div className="text-2xl font-bold text-white">{vehicleCount.trucks}</div>
              <div className="text-xs text-gray-400">Trucks</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 text-center">
              {/* Pedestrian Icon Placeholder */}
              <div className="text-2xl font-bold text-white">{vehicleCount.pedestrians}</div>
              <div className="text-xs text-gray-400">Pedestrians</div>
            </div>
          </div>
          {/* Traffic Flow Progress Bar */}
          <div className="mb-6">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-gray-400">Traffic Flow</span>
              <span className="text-sm font-medium">{trafficFlow}%</span>
            </div>
            <div className="w-full bg-gray-700 rounded-full h-2">
              <div className="h-2 rounded-full bg-green-500" style={{ width: `${trafficFlow}%` }} />
            </div>
          </div>
          {/* Tagged Vehicles */}
          <div>
            <h3 className="font-medium mb-3">Tagged Vehicles</h3>
            <div className="space-y-2">
              {taggedVehicles.map(vehicle => (
                <div key={vehicle.id} className="bg-gray-800 rounded-lg p-3">
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center gap-2">
                      {/* Icon Placeholder */}
                      <span className="text-sm font-medium">{vehicle.vehicleClass}</span>
                    </div>
                    <span className="text-xs text-gray-400">{vehicle.speed} km/h</span>
                  </div>
                  <div className="text-xs text-gray-400 ml-6">
                    License: {vehicle.licensePlate}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Predictive Heatmap Section */}
      <div className="bg-gray-900 rounded-xl p-6 border border-gray-800 max-w-3xl mx-auto mt-8">
        <h2 className="text-xl font-semibold mb-4">Predictive Traffic Heatmap</h2>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <MapContainer
              center={[12.9716, 77.5946]}
              zoom={13}
              style={{ height: '400px', borderRadius: '0.5rem' }}
            >
              <TileLayer
                attribution='&copy; OpenStreetMap contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              <LeafletHeatmapLayer
                points={heatmapPoints}
                radius={20}
                blur={15}
                max={1}
              />
            </MapContainer>
          </div>
          {/* Controls and Legend */}
          <div className="space-y-4">
            <div className="bg-gray-800 rounded-lg p-4">
              <h3 className="font-medium mb-3">Time Prediction</h3>
              <div className="space-y-2">
                <button className="w-full bg-blue-600 hover:bg-blue-700 text-white py-2 px-4 rounded text-sm transition-colors">
                  Next 30 minutes
                </button>
                <button className="w-full bg-gray-700 hover:bg-gray-600 text-white py-2 px-4 rounded text-sm transition-colors">
                  Next 1 hour
                </button>
                <button className="w-full bg-gray-700 hover:bg-gray-600 text-white py-2 px-4 rounded text-sm transition-colors">
                  Next 3 hours
                </button>
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <h3 className="font-medium mb-3">Intensity Legend</h3>
              <div className="space-y-2">
                <div className="flex items-center gap-3">
                  <div className="w-4 h-4 bg-green-500 rounded-full"></div>
                  <span className="text-sm text-gray-400">Less Prone</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="w-4 h-4 bg-yellow-500 rounded-full"></div>
                  <span className="text-sm text-gray-400">Medium Prone</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="w-4 h-4 bg-red-500 rounded-full"></div>
                  <span className="text-sm text-gray-400">More Prone</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TrafficDashboard;