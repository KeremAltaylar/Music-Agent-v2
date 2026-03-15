import math
import time
import random
from dataclasses import dataclass
from typing import Literal

@dataclass
class LFOParams:
    waveform: str = "sine" # sine, triangle, saw, square, noise
    mode: str = "free" # free (seconds), sync (beats)
    period: float = 5.0 # seconds or beats
    min_val: float = 0.0
    max_val: float = 1.0
    active: bool = True

class LFO:
    def __init__(self, idx: int):
        self.idx = idx
        self.params = LFOParams()
        self.current_value = 0.0
        self.phase = 0.0
        self.last_update = time.perf_counter()
        
    def update(self, tempo: float, current_beat: float) -> float:
        if not self.params.active:
            return 0.0
            
        now = time.perf_counter()
        dt = now - self.last_update
        self.last_update = now
        
        # Calculate Phase Increment
        if self.params.mode == "free":
            # Period is in seconds
            # Frequency = 1 / Period
            if self.params.period <= 0: freq = 1.0
            else: freq = 1.0 / self.params.period
            self.phase += dt * freq
        else:
            # Sync mode: Period is in Beats
            # We don't accumulate phase, we calculate it directly from current_beat
            # to ensure tight sync
            if self.params.period <= 0: period = 4.0
            else: period = self.params.period
            
            # Phase = (current_beat % period) / period
            self.phase = (current_beat % period) / period
            
        # Wrap phase 0.0 to 1.0 (only needed for free mode, sync handles it via modulo)
        if self.params.mode == "free":
            self.phase %= 1.0
            
        # Calculate Waveform
        t = self.phase
        val = 0.0
        
        if self.params.waveform == "sine":
            # 0..1 -> 0..2pi
            val = 0.5 + 0.5 * math.sin(t * 2 * math.pi)
        elif self.params.waveform == "triangle":
            # 0->0.5 (up), 0.5->1 (down)
            if t < 0.5: val = t * 2
            else: val = 1.0 - (t - 0.5) * 2
        elif self.params.waveform == "saw":
            val = t
        elif self.params.waveform == "square":
            val = 1.0 if t < 0.5 else 0.0
        elif self.params.waveform == "noise":
            # Noise should be sample & hold or smooth? 
            # Simple random update per cycle? No, just random
            val = random.random()
            
        # Map to range
        self.current_value = self.params.min_val + val * (self.params.max_val - self.params.min_val)
        return self.current_value

class ModulationEngine:
    def __init__(self):
        self.lfos = [LFO(i) for i in range(8)]
        # Default configs
        # LFO 1: Fast Sync (1 beat)
        self.lfos[0].params.mode = "sync"
        self.lfos[0].params.period = 1.0
        
        # LFO 2: Medium Sync (4 bars = 16 beats)
        self.lfos[1].params.mode = "sync"
        self.lfos[1].params.period = 16.0
        
        # LFO 3: Slow Free (10s)
        self.lfos[2].params.mode = "free"
        self.lfos[2].params.period = 10.0
        
        # LFO 4: Very Slow Free (30s)
        self.lfos[3].params.mode = "free"
        self.lfos[3].params.period = 30.0
        
        # Others default
