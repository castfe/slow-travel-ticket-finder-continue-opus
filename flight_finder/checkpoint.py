"""Checkpoint manager for resuming interrupted searches."""

import json
import os
import time
from typing import Optional, List
from datetime import datetime

from models import Itinerary


CHECKPOINT_DIR = "checkpoints"


class CheckpointManager:
    """Manages search checkpoints for resume capability."""

    def __init__(self, search_id: str = None):
        """
        Initialize checkpoint manager.
        
        Args:
            search_id: Unique identifier for this search session.
                      Auto-generated from timestamp if not provided.
        """
        os.makedirs(CHECKPOINT_DIR, exist_ok=True)
        self.search_id = search_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filepath = os.path.join(CHECKPOINT_DIR, f"checkpoint_{self.search_id}.json")

    def save(
        self,
        completed_indices: List[int],
        results: List[Itinerary],
        total_combinations: int,
        search_params: dict = None
    ):
        """
        Save checkpoint to file.
        
        Args:
            completed_indices: List of combination indices that have been searched
            results: List of Itinerary results found so far
            total_combinations: Total number of combinations to search
            search_params: Original search parameters (for reference)
        """
        data = {
            "search_id": self.search_id,
            "completed_indices": completed_indices,
            "results": [r.to_dict() for r in results],
            "total_combinations": total_combinations,
            "timestamp": time.time(),
            "search_params": search_params or {},
        }
        
        with open(self.filepath, 'w') as f:
            json.dump(data, f, indent=2)

    def load(self) -> Optional[dict]:
        """
        Load checkpoint from file.
        
        Returns:
            Checkpoint data dict or None if no checkpoint exists
        """
        if not os.path.exists(self.filepath):
            return None
        
        try:
            with open(self.filepath, 'r') as f:
                data = json.load(f)
            
            # Reconstruct Itinerary objects
            data["results"] = [
                Itinerary.from_dict(r) for r in data.get("results", [])
            ]
            
            return data
        except (json.JSONDecodeError, IOError, KeyError) as e:
            print(f"  ⚠ Failed to load checkpoint: {e}")
            return None

    def delete(self):
        """Delete the checkpoint file."""
        if os.path.exists(self.filepath):
            os.remove(self.filepath)

    @classmethod
    def list_checkpoints(cls) -> List[dict]:
        """
        List all available checkpoints.
        
        Returns:
            List of checkpoint info dicts with id, timestamp, progress
        """
        if not os.path.exists(CHECKPOINT_DIR):
            return []
        
        checkpoints = []
        
        for filename in os.listdir(CHECKPOINT_DIR):
            if filename.startswith("checkpoint_") and filename.endswith(".json"):
                filepath = os.path.join(CHECKPOINT_DIR, filename)
                try:
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                    
                    completed = len(data.get("completed_indices", []))
                    total = data.get("total_combinations", 0)
                    
                    checkpoints.append({
                        "id": data.get("search_id", filename),
                        "filepath": filepath,
                        "timestamp": data.get("timestamp", 0),
                        "completed": completed,
                        "total": total,
                        "progress_pct": (completed / total * 100) if total > 0 else 0,
                        "results_count": len(data.get("results", [])),
                        "search_params": data.get("search_params", {}),
                    })
                except (json.JSONDecodeError, IOError):
                    continue
        
        # Sort by timestamp, newest first
        checkpoints.sort(key=lambda x: x["timestamp"], reverse=True)
        
        return checkpoints

    @classmethod
    def get_checkpoint(cls, search_id: str) -> Optional["CheckpointManager"]:
        """
        Get checkpoint manager for an existing checkpoint.
        
        Args:
            search_id: The search ID to load
            
        Returns:
            CheckpointManager instance or None if not found
        """
        manager = cls(search_id=search_id)
        if os.path.exists(manager.filepath):
            return manager
        return None

    @classmethod
    def cleanup_old(cls, max_age_hours: float = 72):
        """
        Remove checkpoints older than specified age.
        
        Args:
            max_age_hours: Maximum age in hours before deletion
            
        Returns:
            Number of checkpoints removed
        """
        if not os.path.exists(CHECKPOINT_DIR):
            return 0
        
        current_time = time.time()
        removed = 0
        
        for filename in os.listdir(CHECKPOINT_DIR):
            if filename.startswith("checkpoint_") and filename.endswith(".json"):
                filepath = os.path.join(CHECKPOINT_DIR, filename)
                try:
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                    
                    age_hours = (current_time - data.get("timestamp", 0)) / 3600
                    if age_hours > max_age_hours:
                        os.remove(filepath)
                        removed += 1
                except (json.JSONDecodeError, IOError):
                    continue
        
        return removed
