"""
Vehicle Entry/Exit Tracker (FIXED)

Tracks vehicle entries and exits based on detection times.
First detection = ENTRY, subsequent detection after threshold = EXIT.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class VehicleRecord:
    """Record of a vehicle visit."""
    plate_number: str
    entry_time: datetime
    exit_time: Optional[datetime] = None
    confidence: float = 0.0
    vehicle_type: str = "Unknown"
    plate_color: str = "unknown"
    
    def to_dict(self) -> dict:
        """Convert to dictionary for Excel."""
        duration = ""
        if self.exit_time:
            delta = self.exit_time - self.entry_time
            mins = int(delta.total_seconds() / 60)
            if mins < 60:
                duration = f"{mins} min"
            else:
                hours = mins // 60
                mins = mins % 60
                duration = f"{hours}h {mins}m"
        
        return {
            'plate_number': self.plate_number,
            'entry_time': self.entry_time.strftime('%H:%M:%S'),
            'exit_time': self.exit_time.strftime('%H:%M:%S') if self.exit_time else '',
            'duration': duration,
            'date': self.entry_time.strftime('%Y-%m-%d'),
            'confidence': f"{self.confidence * 100:.0f}%",
            'vehicle_type': self.vehicle_type,
            'plate_color': self.plate_color.capitalize()
        }


class VehicleTracker:
    """
    Tracks vehicle entries and exits.
    
    Logic:
    - First detection of a plate = ENTRY (vehicle enters)
    - If same plate detected again within threshold = IGNORE (already inside)
    - If same plate detected after exit_threshold = EXIT then new ENTRY
    """
    
    def __init__(self, 
                 duplicate_threshold_seconds: int = 30,
                 exit_threshold_minutes: int = 2):
        """
        Initialize tracker.
        
        Args:
            duplicate_threshold_seconds: Ignore duplicates within this time
            exit_threshold_minutes: After this time, treat as exit
        """
        self.duplicate_threshold = timedelta(seconds=duplicate_threshold_seconds)
        self.exit_threshold = timedelta(minutes=exit_threshold_minutes)
        
        # Vehicles currently inside
        self.inside: Dict[str, VehicleRecord] = {}
        
        # Recent detections for duplicate filtering
        self.recent_detections: Dict[str, datetime] = {}
        
        # History of completed visits
        self.history: List[VehicleRecord] = []
        
        # Counters
        self.total_entries = 0
        self.total_exits = 0
        
        logger.info(f"VehicleTracker initialized (exit_threshold={exit_threshold_minutes}min)")
    
    def process_detection(self, plate_number: str, confidence: float = 0.0,
                          vehicle_type: str = "Unknown", plate_color: str = "unknown") -> Tuple[str, Optional[VehicleRecord]]:
        """
        Process a plate detection.
        
        Args:
            plate_number: Detected plate number
            confidence: OCR confidence score (0.0 to 1.0)
            vehicle_type: Vehicle classification (Private, Commercial, Electric, Defense/Govt)
            plate_color: Detected plate color (white, yellow, green, black)
        
        Returns:
            Tuple of (event_type, record)
            event_type: 'entry', 'exit', 'duplicate', 'update'
        """
        plate_number = plate_number.upper().strip()
        now = datetime.now()
        
        # Check for duplicate (same plate detected within threshold)
        if plate_number in self.recent_detections:
            last_seen = self.recent_detections[plate_number]
            if now - last_seen < self.duplicate_threshold:
                return 'duplicate', None
        
        # Update recent detection time
        self.recent_detections[plate_number] = now
        
        # Check if vehicle is already inside
        if plate_number in self.inside:
            record = self.inside[plate_number]
            time_inside = now - record.entry_time
            
            # If detected after exit_threshold, mark as EXIT
            if time_inside >= self.exit_threshold:
                # Mark exit
                record.exit_time = now
                self.total_exits += 1
                
                # Move to history
                self.history.append(record)
                del self.inside[plate_number]
                
                logger.info(f"Vehicle EXIT: {plate_number} (was inside {time_inside})")
                return 'exit', record
            else:
                # Still inside, just update
                return 'update', record
        else:
            # NEW ENTRY - vehicle not seen before or returned after exit
            record = VehicleRecord(
                plate_number=plate_number,
                entry_time=now,
                confidence=confidence,
                vehicle_type=vehicle_type,
                plate_color=plate_color
            )
            self.inside[plate_number] = record
            self.total_entries += 1
            
            logger.info(f"Vehicle ENTRY: {plate_number} ({vehicle_type})")
            return 'entry', record
    
    def force_entry(self, plate_number: str) -> VehicleRecord:
        """Force an entry (for manual/testing)."""
        plate_number = plate_number.upper().strip()
        now = datetime.now()
        
        record = VehicleRecord(
            plate_number=plate_number,
            entry_time=now
        )
        self.inside[plate_number] = record
        self.total_entries += 1
        self.recent_detections[plate_number] = now
        
        logger.info(f"Forced ENTRY: {plate_number}")
        return record
    
    def force_exit(self, plate_number: str) -> Optional[VehicleRecord]:
        """Force an exit (for manual/testing)."""
        plate_number = plate_number.upper().strip()
        
        if plate_number in self.inside:
            record = self.inside[plate_number]
            record.exit_time = datetime.now()
            self.total_exits += 1
            self.history.append(record)
            del self.inside[plate_number]
            
            logger.info(f"Forced EXIT: {plate_number}")
            return record
        
        return None
    
    def get_inside_vehicles(self) -> List[VehicleRecord]:
        """Get all vehicles currently inside."""
        return list(self.inside.values())
    
    def get_history(self) -> List[VehicleRecord]:
        """Get completed visits."""
        return self.history.copy()
    
    def get_stats(self) -> dict:
        """Get tracking statistics."""
        return {
            'currently_inside': len(self.inside),
            'total_entries': self.total_entries,
            'total_exits': self.total_exits,
            'history_count': len(self.history)
        }
    
    def clear(self):
        """Clear all data."""
        self.inside.clear()
        self.recent_detections.clear()
        self.history.clear()
        self.total_entries = 0
        self.total_exits = 0
        logger.info("Tracker cleared")


def get_tracker(duplicate_threshold: int = 30, 
                exit_threshold: int = 2) -> VehicleTracker:
    """Factory function."""
    return VehicleTracker(
        duplicate_threshold_seconds=duplicate_threshold,
        exit_threshold_minutes=exit_threshold
    )
