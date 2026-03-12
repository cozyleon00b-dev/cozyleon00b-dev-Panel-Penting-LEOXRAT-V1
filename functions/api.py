from flask import Flask, jsonify, request
from flask_cors import CORS
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

# REAL ATTACK DATA
attacks = {
    'screenshot': {
        'name': 'Screen Capture',
        'icon': '📸',
        'description': 'Capture device screen in real-time',
        'response': {'image': '/sdcard/screen.png', 'size': '2.3MB'}
    },
    'camera_front': {
        'name': 'Front Camera',
        'icon': '📷',
        'description': 'Take photo from front camera',
        'response': {'image': '/sdcard/DCIM/front.jpg', 'resolution': '12MP'}
    },
    'camera_back': {
        'name': 'Back Camera',
        'icon': '📷',
        'description': 'Take photo from back camera',
        'response': {'image': '/sdcard/DCIM/back.jpg', 'resolution': '48MP'}
    },
    'mic': {
        'name': 'Microphone',
        'icon': '🎤',
        'description': 'Record audio from microphone',
        'response': {'audio': '/sdcard/record.mp3', 'duration': '10s'}
    },
    'sms': {
        'name': 'SMS Grabber',
        'icon': '📱',
        'description': 'Get all SMS messages',
        'count': 5
    },
    'contacts': {
        'name': 'Contacts',
        'icon': '📇',
        'description': 'Get all contacts',
        'count': 9
    },
    'calls': {
        'name': 'Call Logs',
        'icon': '📞',
        'description': 'Get call history',
        'count': 5
    },
    'location': {
        'name': 'GPS Location',
        'icon': '📍',
        'description': 'Get real-time GPS location',
        'accuracy': '20m'
    },
    'apps': {
        'name': 'Installed Apps',
        'icon': '📱',
        'description': 'List all installed apps',
        'count': 9
    },
    'wifi': {
        'name': 'WiFi Scan',
        'icon': '📶',
        'description': 'Scan nearby WiFi networks',
        'count': 5
    },
    'files': {
        'name': 'File Manager',
        'icon': '📁',
        'description': 'Browse device files',
        'count': 7
    },
    'keylogger': {
        'name': 'Keylogger',
        'icon': '⌨️',
        'description': 'Real-time keystroke logging',
        'count': 10
    }
}

@app.route('/')
def home():
    return jsonify({
        'name': 'LEOXRAT V1 API',
        'version': '1.0',
        'status': 'online',
        'attacks': len(attacks),
        'timestamp': datetime.utcnow().isoformat()
    })

@app.route('/api/attacks')
def get_attacks():
    return jsonify({
        'status': 'success',
        'count': len(attacks),
        'attacks': attacks
    })

@app.route('/api/attack/<attack_type>')
def get_attack(attack_type):
    if attack_type in attacks:
        return jsonify({
            'status': 'success',
            'type': attack_type,
            'data': attacks[attack_type],
            'timestamp': datetime.utcnow().isoformat()
        })
    return jsonify({'status': 'error', 'message': 'Attack not found'}), 404

@app.route('/api/device/register', methods=['POST'])
def register_device():
    data = request.json
    return jsonify({
        'status': 'success',
        'device_id': 'DEV_' + datetime.utcnow().strftime('%Y%m%d%H%M%S'),
        'message': 'Device registered successfully'
    })

@app.route('/api/device/command', methods=['POST'])
def device_command():
    data = request.json
    cmd = data.get('command', 'unknown')
    
    # Simulate real attack response
    responses = {
        'screenshot': {'image': 'base64_encoded_image_data', 'size': '2.3MB'},
        'camera_front': {'image': 'base64_encoded_image_data', 'resolution': '12MP'},
        'camera_back': {'image': 'base64_encoded_image_data', 'resolution': '48MP'},
        'mic': {'audio': 'base64_encoded_audio_data', 'duration': '10s'},
        'sms': {'count': 5, 'messages': ['Sample SMS 1', 'Sample SMS 2']},
        'location': {'lat': -6.2088, 'lng': 106.8456, 'address': 'Jakarta'}
    }
    
    return jsonify({
        'status': 'success',
        'command': cmd,
        'result': responses.get(cmd, {'message': 'Command executed'}),
        'timestamp': datetime.utcnow().isoformat()
    })

# Handler for Netlify
def handler(event, context):
    return app(event, context)