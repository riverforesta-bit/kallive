import json
import os
import time
import subprocess
import sys
from pathlib import Path

def log(message):
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] [Orchestrator] {message}")

class StreamManager:
    def __init__(self, config_path):
        self.config_path = config_path
        self.processes = {} # {id: subprocess.Popen}

    def load_config(self):
        if not os.path.exists(self.config_path):
            return []
        try:
            with open(self.config_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            log(f"Error loading config: {e}")
            return []

    def run(self):
        log("Orchestrator started. Watching " + self.config_path)
        while True:
            config_streams = self.load_config()
            active_ids = [s['id'] for s in config_streams if s.get('active', False)]
            
            # Stop inactive streams
            for sid in list(self.processes.keys()):
                if sid not in active_ids:
                    log(f"Stopping stream {sid} (marked inactive or removed)")
                    self.processes[sid].terminate()
                    del self.processes[sid]

            # Start active streams
            for stream in config_streams:
                sid = stream['id']
                if stream.get('active', False) and sid not in self.processes:
                    log(f"Starting stream {sid}")
                    cmd = [
                        sys.executable, "lite_worker.py",
                        "--video", stream['video'],
                        "--url", stream['url'],
                        "--key", stream['key']
                    ]
                    if stream.get('audio'):
                        cmd.extend(["--audio", stream['audio']])
                    
                    try:
                        proc = subprocess.Popen(cmd)
                        self.processes[sid] = proc
                    except Exception as e:
                        log(f"Failed to start stream {sid}: {e}")

            # Check health
            for sid, proc in list(self.processes.items()):
                if proc.poll() is not None:
                    log(f"Stream {sid} died (exit code {proc.returncode}). Removing from active list.")
                    del self.processes[sid]

            time.sleep(10)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    else:
        config_path = "streams.json"
        
    # Create empty config if not exists
    if not os.path.exists(config_path):
        with open(config_path, 'w') as f:
            json.dump([
                {
                    "id": "sample_stream",
                    "active": False,
                    "video": "path/to/video.mp4",
                    "audio": "path/to/audio.mp3",
                    "url": "rtmp://a.rtmp.youtube.com/live2",
                    "key": "your-stream-key"
                }
            ], f, indent=4)
        log(f"Created template config: {config_path}")

    manager = StreamManager(config_path)
    try:
        manager.run()
    except KeyboardInterrupt:
        log("Shutting down...")
        for proc in manager.processes.values():
            proc.terminate()
