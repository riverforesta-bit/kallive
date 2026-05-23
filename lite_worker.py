import subprocess
import os
import time
import argparse
import shlex
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env from same directory if it exists
load_dotenv()

def log(message):
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] [Worker] {message}")

def build_ffmpeg_command(ffmpeg_path, video_path, audio_path, ingestion_url, stream_key, log_level='info'):
    video_path = Path(video_path)
    is_img = video_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp']
    
    cmd = [ffmpeg_path, '-loglevel', log_level]
    
    if is_img:
        cmd.extend(['-loop', '1', '-re', '-i', str(video_path)])
    else:
        cmd.extend(['-stream_loop', '-1', '-re', '-i', str(video_path)])

    if audio_path:
        cmd.extend(['-stream_loop', '-1', '-re', '-i', str(audio_path)])
        cmd.extend(['-shortest'])
        cmd.extend(['-map', '0:v:0', '-map', '1:a:0'])
        cmd.extend(['-c:a', 'aac', '-b:a', '128k'])
    else:
        cmd.extend(['-map', '0:v:0', '-map', '0:a?', '-c:a', 'aac', '-b:a', '128k'])

    output_url = f"{ingestion_url}/{stream_key}"
    
    if is_img:
        cmd.extend(['-c:v', 'libx264', '-preset', 'ultrafast', '-tune', 'stillimage', '-pix_fmt', 'yuv420p'])
    else:
        # Default to copy for low CPU if it's already a video
        cmd.extend(['-c:v', 'copy'])

    cmd.extend([
        '-f', 'flv',
        '-max_interleave_delta', '1000000',
        '-reconnect', '1',
        '-reconnect_streamed', '1',
        '-reconnect_delay_max', '5',
        output_url
    ])
    
    return cmd

def main():
    parser = argparse.ArgumentParser(description="Kallive Lite: Stream Worker")
    parser.add_argument("--video", required=True, help="Path to video/image file")
    parser.add_argument("--audio", required=False, help="Path to separate audio file")
    parser.add_argument("--url", required=True, help="RTMP Ingestion URL")
    parser.add_argument("--key", required=True, help="Stream Key")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="Path to ffmpeg executable")
    
    args = parser.parse_args()

    if not os.path.exists(args.video):
        log(f"Error: Video file not found: {args.video}")
        sys.exit(1)

    command = build_ffmpeg_command(args.ffmpeg, args.video, args.audio, args.url, args.key)
    log(f"Starting FFMPEG stream to {args.url}")
    log(f"Command: {' '.join(shlex.quote(str(c)) for c in command)}")

    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        
        for line in iter(process.stdout.readline, ''):
            print(line.strip())
            
        process.wait()
        log(f"FFMPEG exited with code {process.returncode}")
    except KeyboardInterrupt:
        log("Stream stopped by user.")
        process.terminate()
        process.wait()
    except Exception as e:
        log(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
