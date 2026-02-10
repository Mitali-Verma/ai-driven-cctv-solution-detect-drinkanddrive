const API_URL = "http://localhost:5000/api";

// Upload a frame (formData with image)
export async function uploadFrame(formData) {
  const res = await fetch(`${API_URL}/violations/frame`, {
    method: "POST",
    body: formData,
  });
  return await res.json();
}

// Get violation list
export async function getViolations() {
  const res = await fetch(`${API_URL}/violations`);
  return await res.json();
}

// Get heatmap data
export async function getHeatmapData() {
  const res = await fetch(`${API_URL}/heatmap`);
  return await res.json();
}

// Analyze uploaded video (formData with video)
export async function analyzeVideo(formData) {
  const res = await fetch(`${API_URL}/violations/analyze`, {
    method: "POST",
    body: formData,
  });
  return await res.json();
}
