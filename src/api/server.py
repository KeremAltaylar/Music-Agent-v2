from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import asyncio
import json
from src.agent.conductor import Conductor
from src.core.theory import Scale

app = FastAPI()

# Mount static files
app.mount("/static", StaticFiles(directory="src/gui/static"), name="static")

# Initialize Conductor
conductor = Conductor()

@app.on_event("startup")
async def startup_event():
    # Start the conductor loop in background
    asyncio.create_task(conductor.loop())

@app.get("/")
async def get_index():
    with open("src/gui/static/index.html") as f:
        return HTMLResponse(content=f.read(), status_code=200)

@app.get("/status")
async def get_status():
    return {
        "tempo": conductor.tempo,
        "osc_ip": conductor.osc.ip,
        "osc_port": conductor.osc.port,
        "scale": f"{conductor.scale.root_name} {conductor.scale.scale_type}",
        "step": conductor.step_counter % 16,
        "progression": [
            {
                "degree": deg,
                "name": conductor.harmony_gen.get_chord_name(deg, conductor.harmonic_complexity),
                "duration": conductor.chord_durations[i] // 16 # Send in bars for simpler UI
            }
            for i, deg in enumerate(conductor.progression_degrees)
        ],
        "active_chord_idx": conductor.current_chord_idx,
        "harmonic_complexity": conductor.harmonic_complexity,
        "voices": [
            {
                "name": v.name,
                "mood": v.params.mood,
                "velocity": v.params.velocity,
                "active": v.params.active,
                "octave": v.params.octave,
                "soloist_mode": v.params.soloist_mode,
                "identity": v.params.identity,
                "sequence": v.sequence # Send full sequence to visualize duration
            }
            for v in conductor.voices
        ]
    }

@app.post("/control/start")
async def start_playback():
    conductor.start()
    return {"status": "started"}

@app.post("/control/stop")
async def stop_playback():
    conductor.stop()
    return {"status": "stopped"}

@app.post("/control/tempo/{bpm}")
async def set_tempo(bpm: float):
    conductor.set_tempo(bpm)
    return {"tempo": conductor.tempo}

@app.post("/control/scale/{root}/{scale_type}")
async def set_scale(root: str, scale_type: str):
    conductor.set_scale(root, scale_type)
    return {"scale": f"{root} {scale_type}"}

@app.post("/control/progression/generate")
async def generate_progression():
    conductor.generate_new_progression()
    return {"status": "generated"}

@app.post("/control/progression/complexity/{level}")
async def set_complexity(level: int):
    conductor.harmonic_complexity = max(0, min(3, level))
    conductor._update_voices_chord()
    return {"status": "updated", "complexity": conductor.harmonic_complexity}

@app.post("/control/osc")
async def update_osc(ip: str = "127.0.0.1", port: int = 9000):
    conductor.update_osc_settings(ip, port)
    return {"status": "updated", "ip": ip, "port": port}

@app.post("/control/osc/test")
async def test_osc():
    conductor.osc.send_message("/test/connection", "Hello from Music Agent")
    return {"status": "sent"}

@app.post("/control/progression/duration/{idx}/{bars}")
async def set_duration(idx: int, bars: int):
    if 0 <= idx < 8:
        conductor.chord_durations[idx] = max(1, bars) * 16
    return {"status": "updated"}

@app.get("/status/modulation")
async def get_modulation():
    return [
        {
            "idx": lfo.idx,
            "value": lfo.current_value,
            "active": lfo.params.active,
            "waveform": lfo.params.waveform,
            "mode": lfo.params.mode,
            "period": lfo.params.period
        }
        for lfo in conductor.modulation.lfos
    ]

@app.post("/control/modulation/{idx}")
async def update_modulation(idx: int, active: bool = None, waveform: str = None, mode: str = None, period: float = None):
    if 0 <= idx < 8:
        lfo = conductor.modulation.lfos[idx]
        if active is not None: lfo.params.active = active
        if waveform is not None: lfo.params.waveform = waveform
        if mode is not None: lfo.params.mode = mode
        if period is not None: lfo.params.period = period
    return {"status": "updated"}

@app.post("/control/voice/{voice_idx}")
async def update_voice(voice_idx: int, mood: float = None, velocity: int = None, active: bool = None, octave: int = None, soloist_mode: bool = None, identity: str = None):
    conductor.update_voice_params(voice_idx, mood, velocity, active, octave, soloist_mode, identity)
    return {"status": "updated"}
