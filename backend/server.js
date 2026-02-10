const express = require('express');
const cors = require('cors');
const multer = require('multer');
const { execFile } = require('child_process');
const path = require('path');
const fs = require('fs');
const http = require('http');
const WebSocket = require('ws');

const app = express();
const PORT = 5000;
const violationRoutes = require('./routes/violations');
const heatmapRoutes = require('./routes/heatmap');



app.use(cors());
app.use(express.json());
app.use('/api/violations', violationRoutes);
app.use('/api/heatmap', heatmapRoutes);

// Serve uploads directory for debug images
app.use('/uploads', express.static(path.join(process.cwd(), 'uploads')));


const server = http.createServer(app); // Create HTTP server
const wss = new WebSocket.Server({ server }); // Attach WebSocket server

// Track all connected clients
const clients = new Set();

wss.on('connection', (ws) => {
  console.log('🔌 WebSocket client connected');
  clients.add(ws);

  ws.on('close', () => {
    clients.delete(ws);
    console.log('❌ WebSocket client disconnected');
  });
});

// Utility to broadcast a message to all clients
function broadcast(data) {
  const json = JSON.stringify(data);
  for (const client of clients) {
    if (client.readyState === WebSocket.OPEN) {
      client.send(json);
    }
  }
}

// Helper: Map pixel position to lat/lng (demo version)
function pixelToLatLng(x, y, frameWidth, frameHeight) {
  // For demo, map to a fixed area (e.g., city center + offset)
  const baseLat = 28.6139; // Example: New Delhi
  const baseLng = 77.2090;
  const lat = baseLat + (y - frameHeight / 2) * 0.0001;
  const lng = baseLng + (x - frameWidth / 2) * 0.0001;
  return { lat, lng };
}

// === Storage setup ===
const storage = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, 'uploads/');
  },
  filename: function (req, file, cb) {
    const filename = `video-${Date.now()}${path.extname(file.originalname)}`;
    cb(null, filename);
  },
});
const upload = multer({ storage });

// === POST /api/violations/upload ===
app.post('/api/violations/upload', upload.single('video'), (req, res) => {
  const videoPath = path.resolve(req.file.path);

  execFile('python', ['../codebot_dashboard_model/infer.py', videoPath], (err, stdout, stderr) => {
    if (err) {
      console.error('Model error:', stderr);
      return res.status(500).json({ error: 'AI model failed' });
    }

    try {
      const result = JSON.parse(stdout);
      broadcast({ type: 'violation', data: result }); // 🔴 Real-time push
      res.json(result);
    } catch (e) {
      res.status(500).json({ error: 'Invalid model output' });
    }
  });
});

// === POST /api/violations/live ===
app.post('/api/violations/live', (req, res) => {
  const { streamUrl } = req.body;
  if (!streamUrl) {
    return res.status(400).json({ error: 'Missing streamUrl' });
  }

  execFile('python', ['../codebot_dashboard_model/infer.py', streamUrl], (err, stdout, stderr) => {
    if (err) {
      console.error('Model error (live):', stderr);
      return res.status(500).json({ error: 'AI model failed' });
    }

    try {
      const result = JSON.parse(stdout);
      broadcast({ type: 'violation', data: result }); // 🔴 Real-time push
      res.json(result);
    } catch (e) {
      res.status(500).json({ error: 'Invalid model output' });
    }
  });
});

// === Optional test route ===
app.get('/', (req, res) => {
  res.send(' CodeBot Backend + WebSocket live');
});

// Start HTTP server + WebSocket
server.listen(PORT, () => {
  console.log(` Backend + WebSocket running at http://localhost:${PORT}`);
});
