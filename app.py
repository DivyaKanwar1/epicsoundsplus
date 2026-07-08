from flask import Flask, request, render_template_string, send_file, jsonify
import os
import uuid
import subprocess
import librosa
import numpy as np
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>EPIC SOUNDS+</title>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    background: #1a1a1a;
    font-family: 'JetBrains Mono', monospace;
    color: #ffffff;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
}
.container { max-width: 800px; width: 100%; text-align: center; }
.logo { max-width: 200px; height: auto; margin-bottom: 20px; border-radius: 10px; }
h1 { font-size: 3.5rem; font-weight: 700; letter-spacing: 4px; color: #ffffff; margin-bottom: 10px; }
.subtitle { color: #aaaaaa; font-size: 1.2rem; margin-bottom: 40px; letter-spacing: 2px; }
.drop-zone {
    border: 3px dashed #444444;
    border-radius: 30px;
    padding: 60px 40px;
    cursor: pointer;
    transition: all 0.3s ease;
    background: rgba(255,255,255,0.02);
}
.drop-zone:hover { border-color: #888888; background: rgba(255,255,255,0.05); }
.drop-zone.drag-over { border-color: #ffffff; background: rgba(255,255,255,0.08); }
.drop-zone p { font-size: 1.5rem; color: #cccccc; }
.drop-zone .small { font-size: 0.9rem; color: #666666; margin-top: 10px; }
.file-info {
    margin: 20px 0; padding: 15px;
    background: rgba(255,255,255,0.05);
    border-radius: 15px;
    display: none;
    justify-content: space-between;
    color: #aaaaaa;
}
.file-info.show { display: flex; }
.process-btn {
    background: #ffffff; color: #1a1a1a; border: none;
    padding: 18px 50px; border-radius: 50px;
    font-family: 'JetBrains Mono', monospace; font-size: 1.1rem;
    font-weight: 700; cursor: pointer; transition: all 0.3s ease;
    margin-top: 20px; letter-spacing: 2px;
}
.process-btn:hover:not(:disabled) { transform: scale(1.05); box-shadow: 0 0 40px rgba(255,255,255,0.1); }
.process-btn:disabled { opacity: 0.3; cursor: not-allowed; }
.status { margin: 20px 0; min-height: 30px; color: #888888; font-size: 0.9rem; }
.result { margin-top: 40px; padding: 30px; background: rgba(255,255,255,0.03); border-radius: 30px; border: 1px solid #333333; display: none; }
.result.show { display: block; }
.genre-badge {
    display: inline-block; padding: 8px 25px; border: 1px solid #555555;
    border-radius: 30px; font-size: 0.8rem; color: #aaaaaa; margin-bottom: 20px; letter-spacing: 2px;
}
.player-section { display: flex; flex-direction: column; gap: 15px; align-items: center; }
audio { width: 100%; border-radius: 30px; background: #111111; }
.download-btn {
    background: transparent; color: #ffffff; border: 2px solid #ffffff;
    padding: 15px 40px; border-radius: 50px;
    font-family: 'JetBrains Mono', monospace; font-size: 1rem;
    font-weight: 700; cursor: pointer; transition: all 0.3s ease; letter-spacing: 1px;
}
.download-btn:hover { background: #ffffff; color: #1a1a1a; }
.visualizer-container { margin-top: 25px; width: 100%; }
#visualizer { width: 100%; height: 150px; border-radius: 15px; background: #0a0a0a; display: block; }
.footer { margin-top: 50px; color: #444444; font-size: 0.8rem; letter-spacing: 1px; }
.footer p { border-top: 1px solid #222222; padding-top: 30px; }
</style>
</head>
<body>
<div class="container">
    <img src="/logo.jpg" alt="EPIC SOUNDS+" class="logo" onerror="this.style.display='none'">
    <h1>EPIC SOUNDS+</h1>
    <p class="subtitle">Feel music like NEVER before</p>
    
    <div class="drop-zone" id="drop-zone">
        <p>🎵 Drop your MP3 here</p>
        <p class="small">or click to browse</p>
        <input type="file" id="file-input" accept=".mp3" style="display:none;">
    </div>
    
    <div class="file-info" id="file-info">
        <span id="file-name"></span>
        <span id="file-size"></span>
    </div>
    
    <button class="process-btn" id="process-btn" disabled>PROCESS</button>
    <div class="status" id="status"></div>
    
    <div class="result" id="result">
        <div class="genre-badge" id="genre-badge"></div>
        <div class="player-section">
            <audio id="audio-player" controls></audio>
            <button class="download-btn" id="download-btn">⬇ DOWNLOAD ENHANCED (320kbps)</button>
        </div>
        <div class="visualizer-container">
            <canvas id="visualizer"></canvas>
        </div>
    </div>
    
    <div class="footer"><p>🔥 1000x better than Dolby. Completely FREE.</p></div>
</div>

<script>
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const fileInfo = document.getElementById('file-info');
const fileName = document.getElementById('file-name');
const fileSize = document.getElementById('file-size');
const processBtn = document.getElementById('process-btn');
const status = document.getElementById('status');
const resultDiv = document.getElementById('result');
const genreBadge = document.getElementById('genre-badge');
const audioPlayer = document.getElementById('audio-player');
const downloadBtn = document.getElementById('download-btn');
const canvas = document.getElementById('visualizer');
const ctx = canvas.getContext('2d');
let selectedFile = null;

dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => { dropZone.classList.remove('drag-over'); });
dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files.length > 0) handleFile(e.dataTransfer.files[0]);
});
dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', (e) => { if (e.target.files.length > 0) handleFile(e.target.files[0]); });

function handleFile(file) {
    if (!file.name.toLowerCase().endsWith('.mp3')) {
        status.textContent = '❌ Please upload an MP3 file';
        status.style.color = '#ff4444';
        return;
    }
    if (file.size > 50 * 1024 * 1024) {
        status.textContent = '❌ File too large. Max 50MB';
        status.style.color = '#ff4444';
        return;
    }
    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = (file.size / (1024 * 1024)).toFixed(2) + ' MB';
    fileInfo.classList.add('show');
    processBtn.disabled = false;
    status.textContent = '✅ Ready to process!';
    status.style.color = '#44ff88';
}

processBtn.addEventListener('click', async () => {
    if (!selectedFile) return;
    processBtn.disabled = true;
    processBtn.textContent = 'PROCESSING...';
    status.textContent = '🎯 AI Analyzing genre...';
    status.style.color = '#ffaa44';
    
    const formData = new FormData();
    formData.append('song', selectedFile);
    
    try {
        const response = await fetch('/upload', { method: 'POST', body: formData });
        const data = await response.json();
        if (data.error) {
            status.textContent = '❌ ' + data.error;
            status.style.color = '#ff4444';
            processBtn.disabled = false;
            processBtn.textContent = 'PROCESS';
            return;
        }
        status.textContent = `🎉 Genre: ${data.genre} - Enhanced!`;
        status.style.color = '#44ff88';
        resultDiv.classList.add('show');
        genreBadge.textContent = `🎵 ${data.genre}`;
        audioPlayer.src = data.play_url;
        audioPlayer.load();
        downloadBtn.onclick = () => { window.location.href = data.download_url; };
        processBtn.textContent = '✅ DONE!';
        processBtn.disabled = true;
        setupVisualizer();
    } catch (error) {
        status.textContent = '❌ Error: ' + error.message;
        status.style.color = '#ff4444';
        processBtn.disabled = false;
        processBtn.textContent = 'PROCESS';
    }
});

function setupVisualizer() {
    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    const source = audioContext.createMediaElementSource(audioPlayer);
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 256;
    source.connect(analyser);
    analyser.connect(audioContext.destination);
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    
    function draw() {
        const W = canvas.width;
        const H = canvas.height;
        ctx.clearRect(0, 0, W, H);
        analyser.getByteFrequencyData(dataArray);
        const barWidth = (W / bufferLength) * 2.5;
        let x = 0;
        for (let i = 0; i < bufferLength; i++) {
            const barHeight = (dataArray[i] / 255) * H;
            ctx.fillStyle = '#ffffff';
            ctx.fillRect(x, H - barHeight, barWidth, barHeight);
            x += barWidth + 1;
        }
        requestAnimationFrame(draw);
    }
    
    function resizeCanvas() {
        const rect = canvas.getBoundingClientRect();
        canvas.width = rect.width;
        canvas.height = rect.height;
    }
    window.addEventListener('resize', resizeCanvas);
    resizeCanvas();
    audioPlayer.play();
    draw();
}
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return HTML

@app.route('/logo.jpg')
def logo():
    from flask import send_from_directory
    if os.path.exists('logo.jpg'):
        return send_from_directory('.', 'logo.jpg')
    return '', 404

@app.route('/upload', methods=['POST'])
def upload():
    if 'song' not in request.files:
        return jsonify({'error': 'No file'}), 400
    
    file = request.files['song']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not file.filename.lower().endswith('.mp3'):
        return jsonify({'error': 'Only MP3 allowed'}), 400
    
    filename = secure_filename(file.filename)
    unique_id = str(uuid.uuid4())[:8]
    input_path = os.path.join(UPLOAD_FOLDER, f"{unique_id}_{filename}")
    file.save(input_path)
    
    try:
        y, sr = librosa.load(input_path, duration=30)
        tempo = librosa.beat.tempo(y=y, sr=sr)[0]
        rms = np.mean(librosa.feature.rms(y=y))
        
        if tempo > 120 and rms > 0.5:
            genre, bass, treble, reverb, comp, stereo = "EDM/HIP-HOP", 10, 4, 25, 0.7, 200
        elif tempo > 130 and rms > 0.5:
            genre, bass, treble, reverb, comp, stereo = "ROCK/METAL", 6, 7, 15, 0.8, 180
        elif tempo < 100 and rms < 0.3:
            genre, bass, treble, reverb, comp, stereo = "JAZZ/CLASSICAL", 2, 4, 40, 0.3, 150
        else:
            genre, bass, treble, reverb, comp, stereo = "POP", 5, 4, 20, 0.5, 160
    except:
        genre, bass, treble, reverb, comp, stereo = "POP", 5, 4, 20, 0.5, 160
    
    output_filename = f"enhanced_{unique_id}_{filename}"
    output_path = os.path.join(PROCESSED_FOLDER, output_filename)
    
    cmd = [
        'ffmpeg', '-i', input_path,
        '-af', f'bass=g={bass}, treble=g={treble}, aecho=0.8:0.88:{reverb}:0.4, acompressor=threshold=0.1:ratio={comp}:attack=5:release=50, stereo_tools={stereo}%',
        '-b:a', '320k', '-ar', '44100', '-ac', '2', '-y', output_path
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    
    os.remove(input_path)
    
    return jsonify({
        'success': True,
        'genre': genre,
        'download_url': f'/download/{output_filename}',
        'play_url': f'/play/{output_filename}'
    })

@app.route('/download/<filename>')
def download(filename):
    return send_file(
        os.path.join(PROCESSED_FOLDER, filename),
        as_attachment=True,
        download_name='epic_sounds_enhanced.mp3'
    )

@app.route('/play/<filename>')
def play(filename):
    return send_file(
        os.path.join(PROCESSED_FOLDER, filename),
        mimetype='audio/mpeg'
    )

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000, debug=False)