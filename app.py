from flask import Flask, render_template, request, jsonify
import subprocess
import os
import json
import uuid
import psutil
import sys

app = Flask(__name__)

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "streams.json")
VOD_OUTPUT_DIR = os.path.join(BASE_DIR, "output_vod")

if not os.path.exists(VOD_OUTPUT_DIR):
    os.makedirs(VOD_OUTPUT_DIR)

# State
processes = {} # {stream_id: subprocess.Popen}

def load_config():
    if not os.path.exists(CONFIG_PATH):
        return []
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_PATH, 'w') as f:
        json.dump(config, f, indent=4)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/streams', methods=['GET'])
def get_streams():
    config = load_config()
    for stream in config:
        sid = stream['id']
        stream['status'] = "Live" if sid in processes and processes[sid].poll() is None else "Offline"
    return jsonify(config)

@app.route('/api/streams', methods=['POST'])
def add_stream():
    data = request.json
    config = load_config()
    new_stream = {
        "id": str(uuid.uuid4())[:8],
        "active": False,
        "video": data.get('video'),
        "audio": data.get('audio', ''),
        "url": data.get('url'),
        "key": data.get('key'),
        "label": data.get('label', 'New Stream')
    }
    config.append(new_stream)
    save_config(config)
    return jsonify(new_stream)

@app.route('/api/streams/<sid>/toggle', methods=['POST'])
def toggle_stream(sid):
    config = load_config()
    stream = next((s for s in config if s['id'] == sid), None)
    if not stream:
        return jsonify({"error": "Stream not found"}), 404

    if sid in processes and processes[sid].poll() is None:
        # Stop
        processes[sid].terminate()
        del processes[sid]
        status = "Offline"
    else:
        # Start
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
            processes[sid] = proc
            status = "Live"
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return jsonify({"status": status})

@app.route('/api/vod/generate', methods=['POST'])
def generate_vod():
    data = request.json
    output_filename = f"vod_{uuid.uuid4()[:8]}.mp4"
    output_path = os.path.join(VOD_OUTPUT_DIR, output_filename)
    
    cmd = [
        sys.executable, "lite_vod.py",
        "--audio", data.get('audio'),
        "--video", data.get('video'),
        "--output", output_path
    ]
    if data.get('overlay'):
        cmd.extend(["--overlay", data.get('overlay')])
    if data.get('short'):
        cmd.append("--short_loop")

    try:
        # We run VOD generation in background since it takes time
        subprocess.Popen(cmd)
        return jsonify({"message": "VOD generation started", "output": output_filename})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # Initialize streams.json if not exists
    if not os.path.exists(CONFIG_PATH):
        save_config([])
    app.run(host='0.0.0.0', port=5000, debug=True)
