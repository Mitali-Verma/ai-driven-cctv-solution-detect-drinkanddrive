// routes/heatmap.js
const express = require('express');
const sqlite3 = require('sqlite3').verbose();
const router = express.Router();

router.get('/', (req, res) => {
  const db = new sqlite3.Database('speed_violation.db');
  db.all(`
    SELECT lat, lng, COUNT(*) as count
    FROM violations
    WHERE lat IS NOT NULL AND lng IS NOT NULL
    GROUP BY lat, lng
  `, (err, rows) => {
    if (err) return res.status(500).json({ error: err.message });
    const maxCount = Math.max(...rows.map(r => r.count), 1);
    const result = rows.map(r => ({
      lat: r.lat,
      lng: r.lng,
      intensity: Math.min(1, r.count / maxCount)
    }));
    res.json(result);
  });
});

module.exports = router;
