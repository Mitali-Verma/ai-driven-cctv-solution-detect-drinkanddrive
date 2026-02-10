
def convert_to_serializable(obj):
    """Convert numpy types to Python native types for JSON serialization"""
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: convert_to_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_to_serializable(item) for item in obj]
    return obj

def main():
    try:
        if len(sys.argv) < 2:
            print(json.dumps({"error": "No video file provided"}))
            return

        video_path = sys.argv[1]
        
        # Check if file exists
        if not os.path.exists(video_path):
            print(json.dumps({"error": f"Video file not found: {video_path}"}))
            return

        # Initialize the system
        system = VehicleBehaviorAnalysisSystem(video_source=video_path, output_file="violations.json")
        system.calibrated = False

        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(json.dumps({"error": f"Could not open video: {video_path}"}))
            return

        flagged_vehicles = []
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            try:
                processed_frame = system.process_frame(frame)
                frame_count += 1
                
                # Print progress every 10 frames to stderr (not stdout, so it doesn't interfere with JSON)
                if frame_count % 10 == 0:
                    print(f"Processing frame {frame_count}...", file=sys.stderr, flush=True)
                
                # Collect flagged vehicles from the systems violations list
                if hasattr(system, 'violations') and system.violations:
                    for violation in system.violations:
                        # Convert violation record to vehicle state format
                        vehicle_data = {
                            'vehicle_id': int(violation.get('vehicle_id', 0)) if violation.get('vehicle_id') else 0,
                            'vehicle_class': str(violation.get('vehicle_class', 'unknown')),
                            'license_plate': str(violation.get('license_plate', 'N/A')),
                            'speed': float(violation.get('speed', 0)) if violation.get('speed') else 0,
                            'bbox': convert_to_serializable(violation.get('bbox', [0, 0, 0, 0]))
                        }
                        # Check if this vehicle is already in flagged_vehicles
                        if not any(v.get('vehicle_id') == vehicle_data['vehicle_id'] for v in flagged_vehicles):
                            flagged_vehicles.append(vehicle_data)
                            print(f"Found flagged vehicle: {vehicle_data['vehicle_class']} at {vehicle_data['speed']} km/h", file=sys.stderr, flush=True)
                            
            except Exception as e:
                print(f"Error processing frame {frame_count}: {str(e)}", file=sys.stderr)
                continue
                
        cap.release()

        print(f"Analysis complete! Processed {frame_count} frames and found {len(flagged_vehicles)} flagged vehicles.", file=sys.stderr, flush=True)

        # Return results - convert everything to native Python types
        result = {
            "flagged_vehicles": convert_to_serializable(flagged_vehicles),
            "total_frames_processed": int(frame_count),
            "vehicle_count": {
                "cars": int(len([v for v in flagged_vehicles if v.get('vehicle_class', '') == 'car'])),
                "trucks": int(len([v for v in flagged_vehicles if v.get('vehicle_class', '') == 'truck'])),
                "pedestrians": int(len([v for v in flagged_vehicles if v.get('vehicle_class', '') == 'person']))
            },
            "traffic_flow": int(min(100, len(flagged_vehicles) * 10))  # Simple traffic flow calculation
        }
        
        # Output ONLY the JSON result to stdout
        print(json.dumps(result))
        
    except Exception as e:
        print(json.dumps({"error": f"Analysis failed: {str(e)}"}), file=sys.stderr)

if __name__ == "__main__":
    main()