from flask import Flask, request, jsonify
import asyncio
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from google.protobuf.json_format import MessageToJson
import binascii
import aiohttp
import requests
import json
import like_pb2
import like_count_pb2
import uid_generator_pb2
from google.protobuf.message import DecodeError

app = Flask(__name__)

# Encryption constants
KEY = b'Yg&tc%DEuh6%Zc^8'
IV = b'6oyZDr22E3ychjM%'

def load_tokens(server_name):
    """Load tokens based on server region"""
    try:
        if server_name == "IND":
            with open("token_ind.json", "r") as f:
                tokens = json.load(f)
        elif server_name in {"BR", "US", "SAC", "NA"}:
            with open("token_br.json", "r") as f:
                tokens = json.load(f)
        else:
            with open("token_bd.json", "r") as f:
                tokens = json.load(f)
        return tokens
    except Exception as e:
        app.logger.error(f"Error loading tokens for server {server_name}: {e}")
        return None

def encrypt_message(plaintext):
    """Encrypt message using AES-CBC"""
    try:
        cipher = AES.new(KEY, AES.MODE_CBC, IV)
        padded_message = pad(plaintext, AES.block_size)
        encrypted_message = cipher.encrypt(padded_message)
        return binascii.hexlify(encrypted_message).decode('utf-8')
    except Exception as e:
        app.logger.error(f"Error encrypting message: {e}")
        return None

def decrypt_message(hex_data):
    """Decrypt AES-CBC encrypted data"""
    try:
        encrypted_data = bytes.fromhex(hex_data) if isinstance(hex_data, str) else hex_data
        cipher = AES.new(KEY, AES.MODE_CBC, IV)
        decrypted = cipher.decrypt(encrypted_data)
        # Remove padding
        pad_len = decrypted[-1]
        return decrypted[:-pad_len]
    except Exception as e:
        app.logger.error(f"Error decrypting message: {e}")
        return None

def create_protobuf_message(user_id, region):
    """Create like protobuf message"""
    try:
        message = like_pb2.like()
        message.uid = int(user_id)
        message.region = region
        return message.SerializeToString()
    except Exception as e:
        app.logger.error(f"Error creating protobuf message: {e}")
        return None

async def send_request(encrypted_uid, token, url):
    """Send async POST request"""
    try:
        edata = bytes.fromhex(encrypted_uid)
        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip",
            'Authorization': f"Bearer {token}",
            'Content-Type': "application/x-www-form-urlencoded",
            'Expect': "100-continue",
            'X-Unity-Version': "2018.4.11f1",
            'X-GA': "v1 1",
            'ReleaseVersion': "OB54"
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=edata, headers=headers) as response:
                if response.status != 200:
                    app.logger.error(f"Request failed with status code: {response.status}")
                    return response.status
                return await response.text()
    except Exception as e:
        app.logger.error(f"Exception in send_request: {e}")
        return None

async def send_multiple_requests(uid, server_name, url):
    """Send 100 like requests concurrently"""
    try:
        region = server_name
        protobuf_message = create_protobuf_message(uid, region)
        if protobuf_message is None:
            app.logger.error("Failed to create protobuf message.")
            return None
        encrypted_uid = encrypt_message(protobuf_message)
        if encrypted_uid is None:
            app.logger.error("Encryption failed.")
            return None
        tasks = []
        tokens = load_tokens(server_name)
        if tokens is None:
            app.logger.error("Failed to load tokens.")
            return None
        for i in range(100):
            token = tokens[i % len(tokens)]["token"]
            tasks.append(send_request(encrypted_uid, token, url))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return results
    except Exception as e:
        app.logger.error(f"Exception in send_multiple_requests: {e}")
        return None

def create_protobuf(uid):
    """Create UID generator protobuf"""
    try:
        message = uid_generator_pb2.uid_generator()
        message.saturn_ = int(uid)
        message.garena = 1
        return message.SerializeToString()
    except Exception as e:
        app.logger.error(f"Error creating uid protobuf: {e}")
        return None

def enc(uid):
    """Encrypt UID"""
    protobuf_data = create_protobuf(uid)
    if protobuf_data is None:
        return None
    encrypted_uid = encrypt_message(protobuf_data)
    return encrypted_uid

def make_request(encrypt, server_name, token):
    """Make synchronous POST request"""
    try:
        if server_name == "IND":
            url = "https://client.ind.freefiremobile.com/GetPlayerPersonalShow"
        elif server_name in {"BR", "US", "SAC", "NA"}:
            url = "https://client.us.freefiremobile.com/GetPlayerPersonalShow"
        else:
            url = "https://clientbp.ggpolarbear.com/GetPlayerPersonalShow"
        edata = bytes.fromhex(encrypt)
        headers = {
            'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip",
            'Authorization': f"Bearer {token}",
            'Content-Type': "application/x-www-form-urlencoded",
            'Expect': "100-continue",
            'X-Unity-Version': "2018.4.11f1",
            'X-GA': "v1 1",
            'ReleaseVersion': "OB54"
        }
        response = requests.post(url, data=edata, headers=headers, verify=False)
        hex_data = response.content.hex()
        binary = bytes.fromhex(hex_data)
        decode = decode_protobuf(binary)
        if decode is None:
            app.logger.error("Protobuf decoding returned None.")
        return decode
    except Exception as e:
        app.logger.error(f"Error in make_request: {e}")
        return None

def decode_protobuf(binary):
    """Decode protobuf data"""
    try:
        items = like_count_pb2.Info()
        items.ParseFromString(binary)
        return items
    except DecodeError as e:
        app.logger.error(f"Error decoding Protobuf data: {e}")
        return None
    except Exception as e:
        app.logger.error(f"Unexpected error during protobuf decoding: {e}")
        return None

def fetch_player_info(uid):
    """Fetch player info from API"""
    try:
        url = f"https://nr-codex-info.vercel.app/get?uid={uid}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            account_info = data.get("AccountInfo", {})
            return {
                "Level": account_info.get("AccountLevel", "NA"),
                "Region": account_info.get("AccountRegion", "NA"),
                "ReleaseVersion": account_info.get("ReleaseVersion", "NA")
            }
        else:
            app.logger.error(f"Player info API failed with status code: {response.status_code}")
            return {"Level": "NA", "Region": "NA", "ReleaseVersion": "NA"}
    except Exception as e:
        app.logger.error(f"Error fetching player info from API: {e}")
        return {"Level": "NA", "Region": "NA", "ReleaseVersion": "NA"}

# ============================================================
# MAJOR LOGIN IMPLEMENTATION
# ============================================================

def create_major_login_protobuf(uid, region=None, device_id=None):
    """
    Create protobuf for Major Login
    You need to define the protobuf structure based on your .proto file
    """
    try:
        # Assuming you have a major_login_pb2 module
        # If not, you'll need to create the .proto file and compile it
        from major_login_pb2 import MajorLoginRequest
        
        message = MajorLoginRequest()
        message.uid = int(uid)
        if region:
            message.region = region
        if device_id:
            message.device_id = device_id
        # Add other fields as needed based on the MajorLogin request structure
        
        return message.SerializeToString()
    except ImportError:
        # Fallback: Create a simple protobuf structure
        # You'll need to define this based on actual MajorLogin protobuf
        app.logger.warning("major_login_pb2 not found, using fallback")
        return create_fallback_major_login_protobuf(uid, region, device_id)
    except Exception as e:
        app.logger.error(f"Error creating major login protobuf: {e}")
        return None

def create_fallback_major_login_protobuf(uid, region=None, device_id=None):
    """
    Fallback method to create MajorLogin protobuf
    Replace this with actual protobuf structure
    """
    try:
        # This is a placeholder - you need to define the actual protobuf
        # For now, creating a simple structure
        message = type('obj', (object,), {})()
        message.uid = int(uid)
        message.region = region or "NA"
        message.device_id = device_id or "device123"
        message.timestamp = int(time.time())
        # Serialize to bytes (this won't work for actual protobuf)
        return str(message.__dict__).encode()
    except Exception as e:
        app.logger.error(f"Error in fallback major login: {e}")
        return None

def make_major_login_request(encrypted_data, token, server_name="BD"):
    """
    Send Major Login request to the server
    """
    try:
        # Determine URL based on server
        if server_name == "IND":
            url = "https://login.ind.freefiremobile.com/MajorLogin"
        elif server_name in {"BR", "US", "SAC", "NA"}:
            url = "https://login.us.freefiremobile.com/MajorLogin"
        else:
            url = "https://loginbp.ggpolarbear.com/MajorLogin"
        
        # Prepare data (it should be bytes, not hex for this request)
        if isinstance(encrypted_data, str):
            edata = bytes.fromhex(encrypted_data)
        else:
            edata = encrypted_data
        
        headers = {
            'Accept': '*/*',
            'Accept-Encoding': 'deflate, gzip',
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Host': url.split('/')[2],
            'ReleaseVersion': 'OB54',
            'User-Agent': 'UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
            'X-GA': 'v1 1',
            'X-Unity-Version': '2022.3.47f1'
        }
        
        response = requests.post(url, data=edata, headers=headers, verify=False)
        
        if response.status_code == 200:
            app.logger.info(f"Major Login successful for UID")
            return {
                'success': True,
                'status_code': response.status_code,
                'response_hex': response.content.hex()[:100] + '...' if len(response.content.hex()) > 100 else response.content.hex()
            }
        else:
            app.logger.error(f"Major Login failed with status: {response.status_code}")
            return {
                'success': False,
                'status_code': response.status_code,
                'error': f"HTTP {response.status_code}"
            }
    except Exception as e:
        app.logger.error(f"Error in make_major_login_request: {e}")
        return {
            'success': False,
            'error': str(e)
        }

async def async_major_login(uid, token, server_name="BD"):
    """
    Async version of Major Login
    """
    try:
        # Create protobuf for Major Login
        protobuf_data = create_major_login_protobuf(uid)
        if protobuf_data is None:
            return {'success': False, 'error': 'Failed to create protobuf'}
        
        # Encrypt the protobuf data
        encrypted_data = encrypt_message(protobuf_data)
        if encrypted_data is None:
            return {'success': False, 'error': 'Encryption failed'}
        
        # Determine URL
        if server_name == "IND":
            url = "https://login.ind.freefiremobile.com/MajorLogin"
        elif server_name in {"BR", "US", "SAC", "NA"}:
            url = "https://login.us.freefiremobile.com/MajorLogin"
        else:
            url = "https://loginbp.ggpolarbear.com/MajorLogin"
        
        edata = bytes.fromhex(encrypted_data)
        headers = {
            'Accept': '*/*',
            'Accept-Encoding': 'deflate, gzip',
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Host': url.split('/')[2],
            'ReleaseVersion': 'OB54',
            'User-Agent': 'UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
            'X-GA': 'v1 1',
            'X-Unity-Version': '2022.3.47f1'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=edata, headers=headers) as response:
                response_data = await response.read()
                if response.status == 200:
                    return {
                        'success': True,
                        'status_code': response.status,
                        'response_hex': response_data.hex()[:100] + '...' if len(response_data.hex()) > 100 else response_data.hex()
                    }
                else:
                    return {
                        'success': False,
                        'status_code': response.status,
                        'error': f"HTTP {response.status}"
                    }
    except Exception as e:
        app.logger.error(f"Error in async_major_login: {e}")
        return {'success': False, 'error': str(e)}

@app.route('/like', methods=['GET'])
def handle_requests():
    """Handle like requests - existing functionality"""
    uid = request.args.get("uid")
    server_name = request.args.get("server_name", "").upper()
    if not uid or not server_name:
        return jsonify({"error": "UID and server_name are required"}), 400

    try:
        def process_request():
            player_info = fetch_player_info(uid)
            region = player_info["Region"]
            level = player_info["Level"]
            release_version = player_info["ReleaseVersion"]

            if region != "NA" and server_name != region:
                app.logger.warning(f"Server name {server_name} does not match API region {region}. Using API region.")
                server_name_used = region
            else:
                server_name_used = server_name

            tokens = load_tokens(server_name_used)
            if tokens is None:
                raise Exception("Failed to load tokens.")
            token = tokens[0]['token']
            encrypted_uid = enc(uid)
            if encrypted_uid is None:
                raise Exception("Encryption of UID failed.")

            before = make_request(encrypted_uid, server_name_used, token)
            if before is None:
                raise Exception("Failed to retrieve initial player info.")
            try:
                jsone = MessageToJson(before)
            except Exception as e:
                raise Exception(f"Error converting 'before' protobuf to JSON: {e}")
            data_before = json.loads(jsone)
            before_like = data_before.get('AccountInfo', {}).get('Likes', 0)
            try:
                before_like = int(before_like)
            except Exception:
                before_like = 0
            app.logger.info(f"Likes before command: {before_like}")

            if server_name_used == "IND":
                url = "https://client.ind.freefiremobile.com/LikeProfile"
            elif server_name_used in {"BR", "US", "SAC", "NA"}:
                url = "https://client.us.freefiremobile.com/LikeProfile"
            else:
                url = "https://clientbp.ggpolarbear.com/LikeProfile"

            asyncio.run(send_multiple_requests(uid, server_name_used, url))

            after = make_request(encrypted_uid, server_name_used, token)
            if after is None:
                raise Exception("Failed to retrieve player info after like requests.")
            try:
                jsone_after = MessageToJson(after)
            except Exception as e:
                raise Exception(f"Error converting 'after' protobuf to JSON: {e}")
            data_after = json.loads(jsone_after)
            after_like = int(data_after.get('AccountInfo', {}).get('Likes', 0))
            player_uid = int(data_after.get('AccountInfo', {}).get('UID', 0))
            player_name = str(data_after.get('AccountInfo', {}).get('PlayerNickname', ''))
            like_given = after_like - before_like
            status = 1 if like_given != 0 else 2
            result = {
                "LikesGivenByAPI": like_given,
                "LikesafterCommand": after_like,
                "LikesbeforeCommand": before_like,
                "PlayerNickname": player_name,
                "Region": region,
                "Level": level,
                "UID": player_uid,
                "ReleaseVersion": release_version,
                "status": status
            }
            return result

        result = process_request()
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"Error processing request: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/major-login', methods=['GET', 'POST'])
def major_login():
    """
    Major Login endpoint
    GET: Simple login with UID
    POST: Full login with additional parameters
    """
    try:
        if request.method == 'GET':
            uid = request.args.get("uid")
            server_name = request.args.get("server_name", "BD").upper()
            region = request.args.get("region", "NA")
            device_id = request.args.get("device_id", None)
            
            if not uid:
                return jsonify({"error": "UID is required"}), 400
        
        else:  # POST
            data = request.get_json() or {}
            uid = data.get("uid")
            server_name = data.get("server_name", "BD").upper()
            region = data.get("region", "NA")
            device_id = data.get("device_id", None)
            
            if not uid:
                return jsonify({"error": "UID is required"}), 400

        # Validate server
        if server_name not in {"BD", "IND", "BR", "US", "SAC", "NA"}:
            server_name = "BD"

        # Load tokens
        tokens = load_tokens(server_name)
        if tokens is None:
            return jsonify({"error": "Failed to load tokens"}), 500
        
        token = tokens[0]['token'] if tokens else None
        if not token:
            return jsonify({"error": "No valid token found"}), 500

        # Create and encrypt protobuf
        protobuf_data = create_major_login_protobuf(uid, region, device_id)
        if protobuf_data is None:
            return jsonify({"error": "Failed to create Major Login protobuf"}), 500

        encrypted_data = encrypt_message(protobuf_data)
        if encrypted_data is None:
            return jsonify({"error": "Encryption failed"}), 500

        # Send request
        result = make_major_login_request(encrypted_data, token, server_name)
        
        # Add UID and server info to response
        result['uid'] = uid
        result['server'] = server_name
        result['region'] = region
        
        return jsonify(result)

    except Exception as e:
        app.logger.error(f"Error in major_login: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/major-login-async', methods=['GET'])
async def major_login_async():
    """Async version of Major Login"""
    try:
        uid = request.args.get("uid")
        server_name = request.args.get("server_name", "BD").upper()
        region = request.args.get("region", "NA")
        device_id = request.args.get("device_id", None)
        
        if not uid:
            return jsonify({"error": "UID is required"}), 400

        if server_name not in {"BD", "IND", "BR", "US", "SAC", "NA"}:
            server_name = "BD"

        tokens = load_tokens(server_name)
        if tokens is None:
            return jsonify({"error": "Failed to load tokens"}), 500
        
        token = tokens[0]['token'] if tokens else None
        if not token:
            return jsonify({"error": "No valid token found"}), 500

        result = await async_major_login(uid, token, server_name)
        result['uid'] = uid
        result['server'] = server_name
        
        return jsonify(result)

    except Exception as e:
        app.logger.error(f"Error in major_login_async: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "message": "Major Login service is running"})

if __name__ == '__main__':
    import time
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)