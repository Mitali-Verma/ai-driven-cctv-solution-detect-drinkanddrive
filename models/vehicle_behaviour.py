#This AI model detects the driving behaviour of the vehicle and marks it as a abnormal (or a potential case of drink and drive) by measuring the vehicle kinematics
#Input is taken in the video format and this model marks the abnormal behaviour in the video as output


@dataclass
class VehicleState:
    """Data class to store vehicle state information"""
    vehicle_id: int
    bbox: Tuple[int, int, int, int]
    center: Tuple[float, float]
    speed: float
    lateral_velocity: float
    acceleration: float
    rate_of_acceleration: float
    lane_alignment: float
    direction: Tuple[float, float]
    timestamp: float
    vehicle_class: str
    flagged: bool = False
    license_plate: str = ""

class CameraCalibrator:
    """Auto-calibrate camera parameters for speed estimation"""
    
    def __init__(self):
        self.focal_length = None
        self.pixel_to_meter_ratio = None
        self.vanishing_point = None
        self.lane_width_pixels = None
        self.reference_distance = 50.0  # meters
        self.standard_lane_width = 3.5  # meters
        
    def auto_calibrate(self, frame: np.ndarray) -> bool:
        """
        Auto-calibrate camera parameters using lane detection
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect lanes using Canny edge detection and Hough lines
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLines(edges, 1, np.pi/180, threshold=100)
        
        if lines is not None:
            # Find vanishing point from lane lines
            self.vanishing_point = self._find_vanishing_point(lines, frame.shape)
            
            # Estimate lane width in pixels
            self.lane_width_pixels = self._estimate_lane_width(lines, frame.shape)
            
            # Calculate pixel to meter ratio
            if self.lane_width_pixels and self.vanishing_point:
                self.pixel_to_meter_ratio = self.standard_lane_width / self.lane_width_pixels
                return True
                
        return False
    
    def _find_vanishing_point(self, lines: np.ndarray, frame_shape: Tuple) -> Optional[Tuple[float, float]]:
        """Find vanishing point from detected lines"""
        intersections = []
        
        for i in range(len(lines)):
            for j in range(i+1, len(lines)):
                rho1, theta1 = lines[i][0]
                rho2, theta2 = lines[j][0]
                
                # Calculate intersection point
                A = np.array([[np.cos(theta1), np.sin(theta1)],
                             [np.cos(theta2), np.sin(theta2)]])
                b = np.array([rho1, rho2])
                
                try:
                    point = np.linalg.solve(A, b)
                    if 0 <= point[0] <= frame_shape[1] and 0 <= point[1] <= frame_shape[0]:
                        intersections.append(point)
                except:
                    continue
        
        if intersections:
            # Return median intersection point as vanishing point
            intersections = np.array(intersections)
            return (np.median(intersections[:, 0]), np.median(intersections[:, 1]))
        
        return None
    
    def _estimate_lane_width(self, lines: np.ndarray, frame_shape: Tuple) -> Optional[float]:
        """Estimate lane width in pixels"""
        # Find parallel lines (lane markings)
        parallel_lines = []
        
        for line in lines:
            rho, theta = line[0]
            if abs(theta - np.pi/2) < 0.3:  # Nearly vertical lines
                parallel_lines.append((rho, theta))
        
        if len(parallel_lines) >= 2:
            # Calculate distance between parallel lines
            distances = []
            for i in range(len(parallel_lines)):
                for j in range(i+1, len(parallel_lines)):
                    rho1, theta1 = parallel_lines[i]
                    rho2, theta2 = parallel_lines[j]
                    
                    # Distance between parallel lines
                    distance = abs(rho1 - rho2)
                    distances.append(distance)
            
            return np.median(distances) if distances else None
        
        return None
    
    def pixel_to_world_coordinates(self, pixel_point: Tuple[float, float], 
                                 reference_height: float = 1.5) -> Tuple[float, float]:
        """Convert pixel coordinates to world coordinates"""
        if not self.pixel_to_meter_ratio or not self.vanishing_point:
            return pixel_point
        
        px, py = pixel_point
        vx, vy = self.vanishing_point
        
        # Simple perspective transformation
        world_x = (px - vx) * self.pixel_to_meter_ratio
        world_y = (py - vy) * self.pixel_to_meter_ratio
        
        return (world_x, world_y)

class VehicleTracker:
    """Track vehicles across frames and calculate motion parameters"""
    
    def __init__(self, max_disappeared: int = 30):
        self.next_id = 0
        self.vehicles = {}
        self.disappeared = {}
        self.max_disappeared = max_disappeared
        self.speed_limit = 80.0  # km/h
        self.history_length = 10
        
    def register(self, centroid: Tuple[float, float], bbox: Tuple[int, int, int, int], 
                vehicle_class: str) -> int:
        """Register a new vehicle"""
        vehicle_id = self.next_id
        self.vehicles[vehicle_id] = {
            'centers': deque([centroid], maxlen=self.history_length),
            'bboxes': deque([bbox], maxlen=self.history_length),
            'timestamps': deque([time.time()], maxlen=self.history_length),
            'vehicle_class': vehicle_class,
            'speeds': deque(maxlen=self.history_length),
            'accelerations': deque(maxlen=self.history_length),
            'lateral_velocities': deque(maxlen=self.history_length)
        }
        self.disappeared[vehicle_id] = 0
        self.next_id += 1
        return vehicle_id
    
    def deregister(self, vehicle_id: int):
        """Deregister a vehicle"""
        del self.vehicles[vehicle_id]
        del self.disappeared[vehicle_id]
    
    def update(self, detections: List[Tuple], camera_calibrator: CameraCalibrator) -> Dict[int, VehicleState]:
        """Update vehicle tracking with new detections"""
        if len(detections) == 0:
            # Mark all existing vehicles as disappeared
            for vehicle_id in list(self.disappeared.keys()):
                self.disappeared[vehicle_id] += 1
                if self.disappeared[vehicle_id] > self.max_disappeared:
                    self.deregister(vehicle_id)
            return {}
        
        # Initialize centroids array
        input_centroids = np.array([self._get_centroid(det[0]) for det in detections])
        
        # If no existing vehicles, register all detections
        if len(self.vehicles) == 0:
            for i, (bbox, conf, cls) in enumerate(detections):
                self.register(input_centroids[i], bbox, cls)
        else:
            # Get existing vehicle centroids
            vehicle_ids = list(self.vehicles.keys())
            object_centroids = [self.vehicles[vid]['centers'][-1] for vid in vehicle_ids]
            
            # Compute distance matrix
            D = np.linalg.norm(np.array(object_centroids)[:, np.newaxis] - input_centroids, axis=2)
            
            # Assign detections to existing vehicles
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]
            
            # Update existing vehicles
            used_row_indices = set()
            used_col_indices = set()
            
            for (row, col) in zip(rows, cols):
                if row in used_row_indices or col in used_col_indices:
                    continue
                
                if D[row, col] <= 50:  # Maximum distance threshold
                    vehicle_id = vehicle_ids[row]
                    bbox, conf, cls = detections[col]
                    
                    # Update vehicle information
                    self.vehicles[vehicle_id]['centers'].append(input_centroids[col])
                    self.vehicles[vehicle_id]['bboxes'].append(bbox)
                    self.vehicles[vehicle_id]['timestamps'].append(time.time())
                    self.vehicles[vehicle_id]['vehicle_class'] = cls
                    
                    # Calculate motion parameters
                    self._calculate_motion_parameters(vehicle_id, camera_calibrator)
                    
                    self.disappeared[vehicle_id] = 0
                    used_row_indices.add(row)
                    used_col_indices.add(col)
            
            # Handle unmatched detections and existing vehicles
            unused_row_indices = set(range(0, D.shape[0])).difference(used_row_indices)
            unused_col_indices = set(range(0, D.shape[1])).difference(used_col_indices)
            
            if D.shape[0] >= D.shape[1]:
                for row in unused_row_indices:
                    vehicle_id = vehicle_ids[row]
                    self.disappeared[vehicle_id] += 1
                    if self.disappeared[vehicle_id] > self.max_disappeared:
                        self.deregister(vehicle_id)
            else:
                for col in unused_col_indices:
                    bbox, conf, cls = detections[col]
                    self.register(input_centroids[col], bbox, cls)
        
        # Generate vehicle states
        return self._generate_vehicle_states()
    
    def _get_centroid(self, bbox: Tuple[int, int, int, int]) -> Tuple[float, float]:
        """Get centroid from bounding box"""
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)
    
    def _calculate_motion_parameters(self, vehicle_id: int, camera_calibrator: CameraCalibrator):
        """Calculate speed, acceleration, and lateral movement"""
        vehicle = self.vehicles[vehicle_id]
        
        if len(vehicle['centers']) < 2:
            return
        
        # Get recent positions and timestamps
        centers = list(vehicle['centers'])
        timestamps = list(vehicle['timestamps'])
        
        # Calculate speed
        if len(centers) >= 2:
            dt = timestamps[-1] - timestamps[-2]
            if dt > 0:
                # Convert to world coordinates
                world_pos1 = camera_calibrator.pixel_to_world_coordinates(centers[-2])
                world_pos2 = camera_calibrator.pixel_to_world_coordinates(centers[-1])
                
                dx = world_pos2[0] - world_pos1[0]
                dy = world_pos2[1] - world_pos1[1]
                
                speed_ms = math.sqrt(dx**2 + dy**2) / dt
                speed_kmh = speed_ms * 3.6
                
                vehicle['speeds'].append(speed_kmh)
                
                # Calculate lateral velocity (perpendicular to forward motion)
                lateral_velocity = abs(dx) / dt * 3.6  # km/h
                vehicle['lateral_velocities'].append(lateral_velocity)
        
        # Calculate acceleration
        if len(vehicle['speeds']) >= 2:
            dt = timestamps[-1] - timestamps[-2]
            if dt > 0:
                acceleration = (vehicle['speeds'][-1] - vehicle['speeds'][-2]) / dt
                vehicle['accelerations'].append(acceleration)
    
    def _generate_vehicle_states(self) -> Dict[int, VehicleState]:
        """Generate current vehicle states"""
        states = {}
        
        for vehicle_id, vehicle in self.vehicles.items():
            if len(vehicle['centers']) == 0:
                continue
            
            # Get current values
            current_center = vehicle['centers'][-1]
            current_bbox = vehicle['bboxes'][-1]
            current_timestamp = vehicle['timestamps'][-1]
            vehicle_class = vehicle['vehicle_class']
            
            # Calculate averages
            speed = np.mean(vehicle['speeds']) if vehicle['speeds'] else 0.0
            lateral_velocity = np.mean(vehicle['lateral_velocities']) if vehicle['lateral_velocities'] else 0.0
            acceleration = np.mean(vehicle['accelerations']) if vehicle['accelerations'] else 0.0
            
            # Calculate rate of acceleration
            rate_of_acceleration = 0.0
            if len(vehicle['accelerations']) >= 2:
                rate_of_acceleration = (vehicle['accelerations'][-1] - vehicle['accelerations'][-2])
            
            # Calculate direction
            direction = (0.0, 0.0)
            if len(vehicle['centers']) >= 2:
                prev_center = vehicle['centers'][-2]
                direction = (current_center[0] - prev_center[0], current_center[1] - prev_center[1])
            
            # Calculate lane alignment (simplified)
            lane_alignment = 0.0  # This would require more sophisticated lane detection
            
            states[vehicle_id] = VehicleState(
                vehicle_id=vehicle_id,
                bbox=current_bbox,
                center=current_center,
                speed=speed,
                lateral_velocity=lateral_velocity,
                acceleration=acceleration,
                rate_of_acceleration=rate_of_acceleration,
                lane_alignment=lane_alignment,
                direction=direction,
                timestamp=current_timestamp,
                vehicle_class=vehicle_class
            )
        
        return states

class BehaviorAnalyzer:
    """Analyze vehicle behavior and flag violations"""
    
    def __init__(self, speed_limit: float = 80.0):
        self.speed_limit = speed_limit
        self.acceleration_threshold = 3.0  # m/s²
        self.lateral_velocity_threshold = 10.0  # km/h
        self.swerving_threshold = 5.0  # rate of direction change
        
    def analyze_behavior(self, vehicle_states: Dict[int, VehicleState]) -> Dict[int, VehicleState]:
        """Analyze vehicle behavior and flag violations"""
        flagged_vehicles = {}
        
        for vehicle_id, state in vehicle_states.items():
            violations = []
            
            # Speed limit violation
            if state.speed > self.speed_limit:
                violations.append(f"Speed: {state.speed:.1f} km/h (limit: {self.speed_limit} km/h)")
            
            # Aggressive acceleration/deceleration
            if abs(state.acceleration) > self.acceleration_threshold:
                violations.append(f"Acceleration: {state.acceleration:.1f} m/s²")
            
            # High rate of acceleration change
            if abs(state.rate_of_acceleration) > 2.0:
                violations.append(f"Rate of acceleration: {state.rate_of_acceleration:.1f} m/s³")
            
            # Excessive lateral movement (swerving)
            if state.lateral_velocity > self.lateral_velocity_threshold:
                violations.append(f"Lateral velocity: {state.lateral_velocity:.1f} km/h")
            
            # Wrong direction detection (simplified)
            if state.direction[1] > 0:  # Moving upward in frame (wrong direction)
                violations.append("Wrong direction")
            
            if violations:
                state.flagged = True
                flagged_vehicles[vehicle_id] = state
                print(f"Vehicle {vehicle_id} flagged: {', '.join(violations)}")
        
        return flagged_vehicles

class LicensePlateReader:
    """Read license plates using EasyOCR"""
    
    def __init__(self):
        self.reader = easyocr.Reader(['en'])
        self.plate_pattern = r'[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}'  # Indian license plate pattern
    
    def extract_license_plate(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> str:
        """Extract license plate from vehicle region"""
        try:
            x1, y1, x2, y2 = bbox
            
            # Extract vehicle region
            vehicle_region = frame[y1:y2, x1:x2]
            
            # Focus on lower part of vehicle (where license plates are typically located)
            height = vehicle_region.shape[0]
            license_region = vehicle_region[int(height*0.7):height, :]
            
            # Enhance image for OCR
            gray = cv2.cvtColor(license_region, cv2.COLOR_BGR2GRAY)
            enhanced = cv2.equalizeHist(gray)
            
            # Apply OCR
            results = self.reader.readtext(enhanced)
            
            # Find license plate text
            for (bbox, text, conf) in results:
                if conf > 0.6 and len(text) >= 6:  # Minimum confidence and length
                    # Clean text
                    clean_text = ''.join(c for c in text if c.isalnum()).upper()
                    if len(clean_text) >= 6:
                        return clean_text
            
            return "feed not clear"
            
        except Exception as e:
            print(f"Error in license plate extraction: {e}")
            return "feed not clear"

class VehicleBehaviorAnalysisSystem:
    """Main system class that orchestrates all components"""
    
    def __init__(self, video_source: str = 0, output_file: str = "violations.json"):
        self.video_source = video_source
        self.output_file = output_file
        
        # Initialize components
        self.camera_calibrator = CameraCalibrator()
        self.vehicle_tracker = VehicleTracker()
        self.behavior_analyzer = BehaviorAnalyzer()
        self.license_plate_reader = LicensePlateReader()
        
        # Initialize YOLO model - will download if not present
        try:
            self.model = YOLO('yolov8n.pt')  # This will auto-download the model
            print("YOLO model loaded successfully", file=sys.stderr)  # Goes to stderr, not stdout
        except Exception as e:
            print(f"Error loading YOLO model: {e}")
            self.model = None
        
        # Vehicle class mapping
        self.vehicle_classes = {
            2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'
        }
        
        # Results storage
        self.violations = []
        self.calibrated = False
        
    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Process a single frame"""
        
        # Check if model is loaded
        if self.model is None:
            print("YOLO model not loaded, skipping frame processing")
            return frame
        
        # Auto-calibrate camera if not done
        if not self.calibrated:
            self.calibrated = self.camera_calibrator.auto_calibrate(frame)
        
        # Detect vehicles using YOLO
        try:
            results = self.model(frame)
            detections = []
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        cls = int(box.cls[0])
                        conf = float(box.conf[0])
                        
                        # Filter for vehicles only
                        if cls in self.vehicle_classes and conf > 0.5:
                            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                            detections.append(((x1, y1, x2, y2), conf, self.vehicle_classes[cls]))
        except Exception as e:
            print(f"Error in YOLO detection: {e}")
            detections = []
        
        # Update tracking
        vehicle_states = self.vehicle_tracker.update(detections, self.camera_calibrator)
        
        # Analyze behavior
        flagged_vehicles = self.behavior_analyzer.analyze_behavior(vehicle_states)
        
        # Process flagged vehicles
        for vehicle_id, state in flagged_vehicles.items():
            # Extract license plate
            license_plate = self.license_plate_reader.extract_license_plate(frame, state.bbox)
            state.license_plate = license_plate
            
            # Record violation
            violation_record = {
                'timestamp': datetime.now().isoformat(),
                'vehicle_id': vehicle_id,
                'vehicle_class': state.vehicle_class,
                'speed': round(state.speed, 1),
                'acceleration': round(state.acceleration, 2),
                'lateral_velocity': round(state.lateral_velocity, 1),
                'license_plate': license_plate,
                'bbox': state.bbox
            }
            self.violations.append(violation_record)
            
            # Save to file
            self.save_violations()
        
        # Draw visualization
        annotated_frame = self.draw_annotations(frame, vehicle_states, flagged_vehicles)
        
        return annotated_frame
    
    def draw_annotations(self, frame: np.ndarray, vehicle_states: Dict[int, VehicleState], 
                        flagged_vehicles: Dict[int, VehicleState]) -> np.ndarray:
        """Draw annotations on frame"""
        annotated = frame.copy()
        
        for vehicle_id, state in vehicle_states.items():
            x1, y1, x2, y2 = state.bbox
            
            # Choose color based on flagged status
            color = (0, 0, 255) if state.flagged else (0, 255, 0)
            
            # Draw bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            
            # Draw vehicle information
            info_text = f"ID:{vehicle_id} {state.vehicle_class}"
            speed_text = f"Speed: {state.speed:.1f} km/h"
            
            cv2.putText(annotated, info_text, (x1, y1-10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            cv2.putText(annotated, speed_text, (x1, y1-30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # Draw license plate if flagged
            if state.flagged and hasattr(state, 'license_plate'):
                plate_text = f"Plate: {state.license_plate}"
                cv2.putText(annotated, plate_text, (x1, y2+20), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        
        # Draw system info
        info_text = f"Vehicles: {len(vehicle_states)} | Flagged: {len(flagged_vehicles)}"
        cv2.putText(annotated, info_text, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return annotated
    
    def save_violations(self):
        """Save violations to JSON file"""
        try:
            with open(self.output_file, 'w') as f:
                json.dump(self.violations, f, indent=2)
        except Exception as e:
            print(f"Error saving violations: {e}")
    
    def run(self):
        """Main execution loop"""
        cap = cv2.VideoCapture(self.video_source)
        
        if not cap.isOpened():
            print("Error: Could not open video source")
            return
        
        print("Starting Vehicle Behavior Analysis System...")
        print("Press 'q' to quit")
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Process frame
            processed_frame = self.process_frame(frame)
            
            # Display result
            cv2.imshow('Vehicle Behavior Analysis', processed_frame)
            
            # Check for quit
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        # Cleanup
        cap.release()
        cv2.destroyAllWindows()
        
        print(f"Analysis complete. {len(self.violations)} violations recorded.")
        print(f"Results saved to {self.output_file}")

# Usage example
if __name__ == "__main__":
    # Initialize system
    system = VehicleBehaviorAnalysisSystem(
        video_source="path/to/your/video.mp4",  # Or 0 for webcam,
        output_file="C:/Users/Mitali/Desktop/codebot-dashboard-model/traffic_violations.json"
  )
    
    
    # Run the system
    system.run()
