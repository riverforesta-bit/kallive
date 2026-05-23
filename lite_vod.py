import subprocess
import os
import math
import shutil
import argparse
import uuid
import sys
import json
import re
import time
from pathlib import Path

def log(message):
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {message}")

def is_image_file(file_path):
    if not file_path: return False
    ext = os.path.splitext(file_path)[1].lower()
    return ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']

def jalankan_perintah(perintah, log_context=""):
    try:
        result = subprocess.run(perintah, check=True, capture_output=True, text=True)
        return result
    except subprocess.CalledProcessError as e:
        error_message = f"Command failed in {log_context}.\nExit code: {e.returncode}\nStdout: {e.stdout.strip()}\nStderr: {e.stderr.strip()}"
        raise Exception(error_message)

def dapatkan_durasi(file_path):
    if not file_path or not os.path.exists(file_path): return 0
    perintah = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", file_path]
    try:
        result = subprocess.run(perintah, capture_output=True, text=True, check=True)
        duration_str = result.stdout.strip()
        if not duration_str: return 0
        return float(duration_str)
    except (subprocess.CalledProcessError, ValueError):
        return 0

def main():
    parser = argparse.ArgumentParser(description="Kallive Lite: VOD Automation")
    parser.add_argument("--audio", required=True, help="Path or URL to audio file")
    parser.add_argument("--video", required=True, help="Path to background video/image")
    parser.add_argument("--overlay", required=False, help="Path to overlay video/image (green screen)")
    parser.add_argument("--opening", required=False, help="Path to opening video")
    parser.add_argument("--chroma_color", required=False, default="0x000000")
    parser.add_argument("--chroma_similarity", required=False, default="0.1")
    parser.add_argument("--output", required=True, help="Final output path")
    parser.add_argument("--resolution", required=False, default="1280x720")
    parser.add_argument("--short_loop", action="store_true", help="Only render 5 seconds for testing")
    
    args = parser.parse_args()
    run_id = str(uuid.uuid4())[:8]
    temp_dir = os.path.dirname(os.path.abspath(args.output))
    audio_file = os.path.join(temp_dir, f"temp_audio_{run_id}.mp3")
    seed_loop_file = os.path.join(temp_dir, f"temp_seed_{run_id}.mp4")
    final_no_opening = os.path.join(temp_dir, f"temp_final_no_op_{run_id}.mp4")
    
    res_parts = args.resolution.lower().split('x')
    output_width = int(res_parts[0]) if len(res_parts) == 2 else 1280
    output_height = int(res_parts[1]) if len(res_parts) == 2 else 720

    try:
        # 0. Handle Opening Video
        opening_file = None
        if args.opening:
            log("Preparing opening...")
            opening_file = os.path.join(temp_dir, f"temp_opening_{run_id}.mp4")
            if args.opening.startswith('http'):
                subprocess.run(["yt-dlp", "-f", "bestvideo+bestaudio/best", "--merge-output-format", "mp4", "-o", opening_file, args.opening], check=True, capture_output=True)
            else:
                norm_op_cmd = [
                    "ffmpeg", "-y", "-i", args.opening,
                    "-vf", f"scale={output_width}:{output_height}:force_original_aspect_ratio=decrease,pad={output_width}:{output_height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "128k",
                    opening_file
                ]
                jalankan_perintah(norm_op_cmd, "NORMALIZE_OPENING")

        # 1. Prepare Audio
        log("Preparing audio...")
        if args.audio.startswith('http'):
            subprocess.run(["yt-dlp", "-x", "--audio-format", "mp3", "-o", audio_file, args.audio], check=True, capture_output=True)
        else:
            shutil.copy(args.audio, audio_file)

        durasi_audio = dapatkan_durasi(audio_file)
        if durasi_audio <= 0: raise Exception("Failed to get audio duration.")

        # 2. Optimized Loop Logic
        bg_dur = dapatkan_durasi(args.video)
        ov_dur = dapatkan_durasi(args.overlay) if args.overlay else 0
        
        if ov_dur > 0:
            seed_duration = ov_dur
        elif bg_dur > 0:
            seed_duration = min(bg_dur, 60.0)
        else:
            seed_duration = 10.0
            
        if seed_duration > 120: seed_duration = 120
        
        log(f"Rendering seed loop ({int(seed_duration)}s)...")
        
        filter_parts = []
        bg_input = os.path.abspath(args.video)
        seed_inputs = [bg_input]
        
        bg_filter = f"scale={output_width}:{output_height}:force_original_aspect_ratio=decrease,pad={output_width}:{output_height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p"
        filter_parts.append(f"[0:v]{bg_filter}[bg]")
        last_v = "[bg]"
        
        if args.overlay:
            seed_inputs.append(os.path.abspath(args.overlay))
            filter_parts.append(f"[1:v]scale={output_width}:{output_height},colorkey={args.chroma_color}:{args.chroma_similarity}:0.1[ovl]")
            filter_parts.append(f"{last_v}[ovl]overlay=0:0[v_final]")
            last_v = "[v_final]"
        else:
            filter_parts.append(f"{last_v}null[v_final]")
            last_v = "[v_final]"

        seed_cmd = ["ffmpeg", "-y"]
        for inp in seed_inputs:
            if is_image_file(inp): seed_cmd.extend(["-loop", "1"])
            else: seed_cmd.extend(["-stream_loop", "-1"])
            seed_cmd.extend(["-i", inp])
            
        seed_cmd.extend([
            "-filter_complex", ";".join(filter_parts),
            "-map", last_v,
            "-t", str(seed_duration),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
            "-an",
            seed_loop_file
        ])
        jalankan_perintah(seed_cmd, "SEED_LOOP_RENDER")

        # 3. Final Render
        render_duration = 5.0 if args.short_loop else durasi_audio
        log(f"Rendering final video (target: {render_duration}s)...")
        
        final_cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", seed_loop_file,
            "-i", audio_file,
            "-map", "0:v", "-map", "1:a",
            "-t", str(render_duration),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            final_no_opening if opening_file else args.output
        ]

        if render_duration > 10:
            process = subprocess.Popen(final_cmd, stderr=subprocess.PIPE, text=True, bufsize=1)
            time_regex = re.compile(r'time=(\d{2}):(\d{2}):(\d{2}\.\d{2})')
            for line in iter(process.stderr.readline, ''):
                match = time_regex.search(line)
                if match:
                    hours, mins, secs = int(match.group(1)), int(match.group(2)), float(match.group(3))
                    curr = hours * 3600 + mins * 60 + secs
                    pct = int(curr / render_duration * 100)
                    print(f"\rProgress: {pct}%", end="")
            process.wait()
            print()
            if process.returncode != 0: 
                final_cmd[final_cmd.index("copy")] = "libx264"
                final_cmd.insert(final_cmd.index("libx264")+1, "-preset")
                final_cmd.insert(final_cmd.index("-preset")+1, "ultrafast")
                jalankan_perintah(final_cmd, "FINAL_VOD_FALLBACK_RENDER")
        else:
            jalankan_perintah(final_cmd, "FINAL_VOD_RENDER")

        if opening_file:
            log("Concatenating opening...")
            concat_cmd = [
                "ffmpeg", "-y",
                "-i", opening_file,
                "-i", final_no_opening,
                "-filter_complex", "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                "-c:a", "aac", "-b:a", "192k",
                args.output
            ]
            jalankan_perintah(concat_cmd, "CONCATENATE_OPENING")

        log(f"Success! Output saved to: {args.output}")

    except Exception as e:
        log(f"Error: {str(e)}")
        sys.exit(1)
    finally:
        for f in [audio_file, seed_loop_file, final_no_opening, opening_file]:
            if f and os.path.exists(f): 
                try: os.remove(f)
                except: pass

if __name__ == "__main__":
    main()
