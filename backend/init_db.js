// init_db.js
const sqlite3 = require('sqlite3').verbose();
const path = require('path');
const dbPath = path.join(__dirname, 'speed_violation.db');

const db = new sqlite3.Database(dbPath, (err) => {
  if (err) return console.error("Failed to open DB:", err.message);
  console.log("✅ Database opened:", dbPath);
});

db.serialize(() => {
  db.run(`
    CREATE TABLE IF NOT EXISTS violations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      vehicleId TEXT,
      speed REAL,
      speedLimit REAL,
      timestamp TEXT,
      lat REAL,
      lng REAL,
      violationType TEXT
    )
  `, (err) => {
    if (err) return console.error("Failed to create table:", err.message);
    console.log("✅ Violations table initialized.");
  });
});

db.close();
