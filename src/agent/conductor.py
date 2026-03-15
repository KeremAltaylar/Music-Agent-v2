import asyncio
import time
from typing import List, Optional
from src.core.theory import Scale, Note
from src.core.generator import HarmonyGenerator
from src.core.modulation import ModulationEngine
from src.io.midi_client import MidiClient
from src.io.osc_client import OscClient
from src.agent.voice import Voice, VoiceParams

class Conductor:
    def __init__(self):
        self.tempo: float = 120.0
        self.scale: Scale = Scale("C", "minor")
        self.running: bool = False
        
        self.harmony_gen = HarmonyGenerator(self.scale)
        self.progression_degrees = [1, 4, 5, 1, 6, 2, 5, 1]
        self.chord_durations = [16, 16, 16, 16, 16, 16, 16, 16] # in steps (16 = 1 bar)
        self.harmonic_complexity = 0 # 0=Triad, 1=7th, 2=9th, 3=11th
        self.current_chord_idx = 0
        self.steps_in_current_chord = 0
        
        self.modulation = ModulationEngine()
        
        # Initialize Voices
        self.voices: List[Voice] = [
            Voice("Bass", midi_channel=0, identity="bass_groove"),
            Voice("Harmony", midi_channel=1, identity="pads"),
            Voice("Lead", midi_channel=2, identity="soloist"),
            Voice("Drums", midi_channel=9, is_drum=True)
        ]
        
        # Configure Initial Voices
        self.voices[0].params.octave = 2 # Bass
        self.voices[0].params.mood = 0.2
        self.voices[1].params.octave = 3 # Harmony
        self.voices[1].params.mood = 0.5
        self.voices[2].params.octave = 5 # Lead
        self.voices[2].params.mood = 0.8
        
        # Initialize Generators & Initial Chord
        self._update_voices_chord()
        for v in self.voices:
            v.update_scale(self.scale)
            
        self.midi = MidiClient()
        self.midi.open()
        # Use port 9000 for OSC to avoid conflict with FastAPI on 8000
        self.osc = OscClient(port=9000)
        
        self.step_counter = 0

    def _update_voices_chord(self):
        degree = self.progression_degrees[self.current_chord_idx]
        notes = self.harmony_gen.get_chord_notes(degree, complexity=self.harmonic_complexity)
        for v in self.voices:
            v.set_active_chord(notes)

    def generate_new_progression(self):
        self.progression_degrees = self.harmony_gen.generate_progression(8)
        self.current_chord_idx = 0
        self.steps_in_current_chord = 0
        self._update_voices_chord()

    async def loop(self):
        """Main loop that runs continuously."""
        print("Conductor Started")
        self.running = True
        
        # Start Modulation Loop
        asyncio.create_task(self.modulation_loop())
        
        while self.running:
            start_time = time.perf_counter()
            
            # Process Step
            await self.process_step()
            
            # Calculate Wait Time based on Tempo
            # 16th notes: 60 / BPM / 4
            delay = 60.0 / self.tempo / 4.0
            
            elapsed = time.perf_counter() - start_time
            sleep_time = max(0, delay - elapsed)
            
            await asyncio.sleep(sleep_time)
            
        print("Conductor Stopped")

    async def modulation_loop(self):
        """Separate loop for high-speed modulation."""
        print("Modulation Loop Started")
        
        while self.running:
            # We need to access lfos, but modulation.lfos stores LFO objects
            for lfo in self.modulation.lfos:
                # Update LFO
                # For sync mode, we use step_counter converted to beats
                current_beat = self.step_counter / 4.0
                val = lfo.update(self.tempo, current_beat)
                
                # Send OSC
                # Only send if active
                if lfo.params.active:
                    self.osc.send_message(f"/global/lfo/{lfo.idx + 1}", val)
                
            # Run at ~30Hz (33ms)
            await asyncio.sleep(0.033)

    async def process_step(self):
        """Generates and sends notes for the current step."""
        
        # Chord progression logic
        self.steps_in_current_chord += 1
        current_dur = self.chord_durations[self.current_chord_idx]
        
        if self.steps_in_current_chord >= current_dur:
            self.steps_in_current_chord = 0
            self.current_chord_idx = (self.current_chord_idx + 1) % len(self.progression_degrees)
            self._update_voices_chord()
            
        # Calculate step duration (16th note)
        step_duration = 60.0 / self.tempo / 4.0
            
        for voice in self.voices:
            if not voice.params.active:
                continue
                
            events = voice.get_next_events(self.step_counter)
            for event in events:
                notes = event['notes']
                duration_steps = event['duration']
                velocity = event['velocity']
                
                # Apply global velocity modifier from params
                velocity = int(velocity * (voice.params.velocity / 100.0))
                velocity = max(1, min(127, velocity))
                
                duration_seconds = duration_steps * step_duration
                
                for note in notes:
                    # Play Note
                    self.midi.send_note_on(voice.params.midi_channel, note.midi_value, velocity)
                    
                    # Schedule Note Off
                    asyncio.create_task(self.note_off_task(voice.params.midi_channel, note.midi_value, duration_seconds))
                
                # Send OSC modulation per event
                cutoff = voice.params.mood * 0.8 + 0.1
                self.osc.send_message(f"/voice/{voice.params.midi_channel}/filter", cutoff)
                
        self.step_counter += 1

    async def note_off_task(self, channel: int, note: int, duration: float):
        await asyncio.sleep(duration)
        self.midi.send_note_off(channel, note)

    def set_scale(self, root: str, scale_type: str):
        print(f"Changing Scale to {root} {scale_type}")
        try:
            self.scale = Scale(root, scale_type)
            self.harmony_gen = HarmonyGenerator(self.scale)
            self._update_voices_chord()
            for v in self.voices:
                v.update_scale(self.scale)
        except Exception as e:
            print(f"Error setting scale: {e}")

    def set_tempo(self, bpm: float):
        self.tempo = max(20.0, min(300.0, bpm))
        print(f"Tempo set to {self.tempo}")
        
    def update_osc_settings(self, ip: str, port: int):
        self.osc.update_connection(ip, port)

    def update_voice_params(self, voice_index: int, mood: Optional[float] = None, 
                          velocity: Optional[int] = None, active: Optional[bool] = None,
                          octave: Optional[int] = None, soloist_mode: Optional[bool] = None,
                          identity: Optional[str] = None):
        if 0 <= voice_index < len(self.voices):
            v = self.voices[voice_index]
            if mood is not None:
                v.params.mood = mood
            if velocity is not None:
                v.params.velocity = velocity
            if active is not None:
                v.params.active = active
            if octave is not None:
                v.params.octave = octave
            if soloist_mode is not None:
                v.params.soloist_mode = soloist_mode
            if identity is not None:
                v.params.identity = identity
            
            # Regenerate if pattern/melody affected
            if mood is not None or soloist_mode is not None or identity is not None:
                v.regenerate_sequence()
                
            print(f"Updated Voice {v.name}")

    def start(self):
        if not self.running:
            asyncio.create_task(self.loop())

    def stop(self):
        self.running = False
