// backend/routes/violations.js
const express = require('express');
const sqlite3 = require('sqlite3').verbose();
const path = require('path');
const router = express.Router();

const dbPath = path.join(process.cwd(), 'speed_violation.db');

const db = new sqlite3.Database(dbPath, sqlite3.OPEN_READONLY, (err) => {
  if (err) console.error('Failed to open DB:', err);
});

// GET /api/violations/recent - get last 10 violations
router.get('/recent', (req, res) => {
  const query = `
    SELECT * FROM violations
    ORDER BY timestamp DESC
    LIMIT 10
  `;

  db.all(query, [], (err, rows) => {
    if (err) return res.status(500).json({ error: err.message });
    res.json(rows);
  });
});

// GET /api/violations/all - get all violations
router.get('/all', (req, res) => {
  const query = `SELECT * FROM violations ORDER BY timestamp DESC`;

  db.all(query, [], (err, rows) => {
    if (err) return res.status(500).json({ error: err.message });
    res.json(rows);
  });
});

// GET /api/violations/stats - get summary statistics
router.get('/stats', (req, res) => {
  const query = `
    SELECT COUNT(*) as total,
           SUM(CASE WHEN speed > speed_limit THEN 1 ELSE 0 END) as total_violations,
           AVG(speed) as avg_speed
    FROM violations
  `;

  db.get(query, [], (err, row) => {
    if (err) return res.status(500).json({ error: err.message });
    res.json(row);
  });
});

// GET /api/violations - get all violations (for frontend compatibility)
router.get('/', (req, res) => {
  const query = `SELECT * FROM violations ORDER BY timestamp DESC`;
  db.all(query, [], (err, rows) => {
    if (err) return res.status(500).json({ error: err.message });
    res.json(rows);
  });
});

// POST /api/violations/frame - process uploaded frame (image/video)
const { execFile } = require('child_process');
const multer = require('multer');
const fs = require('fs');
const upload = multer({ dest: 'uploads/' });

router.post('/frame', upload.single('image'), (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  const filePath = req.file.path;
  execFile('python', ['../codebot-dashboard-model/infer.py', filePath], (err, stdout, stderr) => {
    if (err) {
      console.error('Model error:', stderr);
      return res.status(500).json({ error: 'AI model failed' });
    }
    try {
      const result = JSON.parse(stdout);
      res.json(result);
    } catch (e) {
      res.status(500).json({ error: 'Invalid model output' });
    }
    // Optionally delete the uploaded file after processing
    fs.unlink(filePath, () => {});
  });
});

// POST /api/analyze - analyze uploaded video
router.post('/analyze', upload.single('video'), (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  const filePath = req.file.path;

  console.log('Received video analysis request for:', filePath);
  console.log('File size:', req.file.size, 'bytes');

  // Use the correct path to the Python model
  const modelPath = path.join(__dirname, '..', '..', 'codebot-dashboard-model', 'infer.py');

  console.log('Starting Python analysis with model path:', modelPath);

  execFile('python', [modelPath, filePath], { maxBuffer: 1024 * 1024 * 10 }, (err, stdout, stderr) => {
    fs.unlink(filePath, () => {});
    if (err) {
      console.error('Analysis error:', stderr);
      return res.status(500).json({ error: 'Analysis failed: ' + stderr });
    }
    try {
      const result = JSON.parse(stdout);
      res.json(result);
    } catch (e) {
      console.error('JSON parse error:', e);
      res.status(500).json({ error: 'Invalid analysis output: ' + stdout });
    }
  });
});

router.post('/analyze-live', (req, res) => {
  let body = '';
  req.on('data', chunk => { body += chunk; });
  req.on('end', () => {
    let streamUrl;
    try {
      streamUrl = JSON.parse(body).streamUrl;
    } catch (e) {
      return res.status(400).json({ error: 'Invalid JSON' });
    }
    if (!streamUrl) return res.status(400).json({ error: 'No streamUrl provided' });
    // Pass the stream URL to infer.py
    execFile('python', ['../codebot-dashboard-model/infer.py', streamUrl], { maxBuffer: 1024 * 1024 * 10 }, (err, stdout, stderr) => {
      if (err) {
        console.error('Live analysis error:', stderr);
        return res.status(500).json({ error: 'Live analysis failed' });
      }
      try {
        const result = JSON.parse(stdout);
        res.json(result);
      } catch (e) {
        res.status(500).json({ error: 'Invalid live analysis output' });
      }
    });
  });
});

router.post('/test', (req, res) => {
  res.json({ ok: true, message: "Violations API is working" });
});

// GET test endpoint
router.get('/test', (req, res) => {
  res.json({ ok: true, message: "Violations API is working" });
});

module.exports = router;

