from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from google import genai
from pydantic import BaseModel
import subprocess
import os
import uuid
import json

app = Flask(__name__)
CORS(app)

client = genai.Client()

TEMP_DIR = "/tmp/crucible_videos"
os.makedirs(TEMP_DIR, exist_ok=True)

class ClipTimestamp(BaseModel):
    start_time: str
    end_time: str
    hook_reason: str

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "Crucible AI Engine Online"})

@app.route("/auto-clip", methods=["POST"])
def auto_clip():
    data = request.json
    if not data or "url" not in data:
        return jsonify({"error": "No URL provided"}), 400
    
    youtube_url = data.get("url")

    unique_id = str(uuid.uuid4())[:8]
    source_video = os.path.join(TEMP_DIR, f"source_{unique_id}.mp4")
    output_clip = os.path.join(TEMP_DIR, f"clip_{unique_id}.mp4")

    try:
        prompt = (
            "Analyze this YouTube video and find the single most engaging, high-retention "
            "moment suitable for a viral short clip (between 15 and 45 seconds long). "
            "Return exact timestamps in HH:MM:SS format."
        )
        
        ai_response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[youtube_url, prompt],
            config={
                "response_mime_type": "application/json",
                "response_schema": ClipTimestamp,
            },
        )
        
        clip_data = json.loads(ai_response.text)
        start_time = clip_data["start_time"]
        end_time = clip_data["end_time"]

        download_cmd = [
            "yt-dlp",
            "-f", "bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[ext=mp4][height<=720]/best",
            "--merge-output-format", "mp4",
            "-o", source_video,
            youtube_url
        ]
        subprocess.run(download_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        cut_cmd = [
            "ffmpeg",
            "-y",
            "-ss", start_time,
            "-to", end_time,
            "-i", source_video,
            "-c:v", "libx264",
            "-preset", "fast",
            "-c:a", "aac",
            output_clip
        ]
        subprocess.run(cut_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        return send_file(output_clip, as_attachment=True, mimetype="video/mp4")

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        if os.path.exists(source_video):
            try:
                os.remove(source_video)
            except:
                pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
      
