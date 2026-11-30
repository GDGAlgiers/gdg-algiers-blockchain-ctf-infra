import os
import re
import hmac
import logging
import traceback
import requests
from functools import wraps
from typing import Callable, Any
import websockets
from websockets.client import connect
import asyncio
import json
import os.path
import html as html_module
from threading import BoundedSemaphore

from flask import Flask, Response, request, session, send_file, jsonify, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sock import Sock
from eth_account import Account as EthAccount

from .env import SESSION_COOKIE_NAME, SECRET_KEY # type: ignore
from .ppow import Challenge, check
from .blockchain_manager import BLOCKCHAIN_MANAGER, NodeInfo, instance_exists, load_instance, team_instance_exists

# Challenge name mapping by port
CHALLENGE_NAMES = {
    48335: "Challenge ETH",
    48334: "Challenge CAIRO",
    48336: "Challenge SOLANA",
}

# Get challenge name from PUBLIC_PORT environment variable
PUBLIC_PORT = int(os.getenv("PUBLIC_PORT", 0))
_configured_challenge_name = os.getenv("CHALLENGE_NAME", "").strip()
if _configured_challenge_name and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}", _configured_challenge_name):
    CHALLENGE_NAME = _configured_challenge_name
else:
    CHALLENGE_NAME = CHALLENGE_NAMES.get(PUBLIC_PORT, "Blockchain Launcher")

class AppConfig:
    """Centralized application configuration"""
    # Network settings
    HTTP_PORT = int(os.getenv("HTTP_PORT", 8545))
    LAUNCHER_PORT = int(os.getenv("LAUNCHER_PORT", 8546))
    ORIGIN = os.getenv("ORIGIN", "http://localhost")
    
    # Security settings
    SECRET_KEY = SECRET_KEY
    SESSION_COOKIE_NAME = SESSION_COOKIE_NAME
    DISABLE_TICKET = os.getenv("DISABLE_TICKET", "false").lower() == "true"
    FLAG = os.getenv("FLAG")
    CHALLENGE_LEVEL = int(os.getenv("CHALLENGE_LEVEL", 10000))
    RATE_LIMIT = os.getenv("RATE_LIMIT", "360 per minute")
    
    # Validation patterns
    UUID_PATTERN = re.compile(r'^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$')
    ALPHANUMERIC_PATTERN = re.compile(r'^[a-zA-Z0-9]{1,}$')
    
    # Blockchain method restrictions
    BLOCKCHAIN_RULES = {
        "eth": {
            # Explicit read-only RPC surface plus raw, player-signed
            # transactions. Never expose Anvil's unlocked-account methods.
            "allowed_methods": {
                "web3_clientVersion",
                "net_version",
                "net_listening",
                "net_peerCount",
                "eth_chainId",
                "eth_blockNumber",
                "eth_call",
                "eth_estimateGas",
                "eth_gasPrice",
                "eth_maxPriorityFeePerGas",
                "eth_feeHistory",
                "eth_getBalance",
                "eth_getCode",
                "eth_getStorageAt",
                "eth_getProof",
                "eth_getBlockByHash",
                "eth_getBlockByNumber",
                "eth_getBlockTransactionCountByHash",
                "eth_getBlockTransactionCountByNumber",
                "eth_getTransactionByBlockHashAndIndex",
                "eth_getTransactionByBlockNumberAndIndex",
                "eth_getTransactionByHash",
                "eth_getTransactionCount",
                "eth_getTransactionReceipt",
                "eth_getUncleByBlockHashAndIndex",
                "eth_getUncleByBlockNumberAndIndex",
                "eth_getUncleCountByBlockHash",
                "eth_getUncleCountByBlockNumber",
                "eth_getLogs",
                "eth_syncing",
                "eth_createAccessList",
                "eth_sendRawTransaction",
            },
        },
        "cairo": {
            "allowed_namespaces": ["starknet_"],
            "blocked_methods": []
        },
        "solana": {
            "blocked_namespaces": ["requestAirdrop"],
            "blocked_methods": []
        }
    }
    
    # Security headers
    SECURITY_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        # "Content-Security-Policy": "default-src 'self'",
        "Referrer-Policy": "strict-origin-when-cross-origin"
    }

config = AppConfig()

# Flask application setup
app = Flask(__name__, static_folder="frontend", static_url_path="/static")
sock = Sock(app)
app.secret_key = config.SECRET_KEY
app.config['SESSION_COOKIE_NAME'] = config.SESSION_COOKIE_NAME
app.config['SESSION_COOKIE_SECURE'] = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024

# Rate limiting setup
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=[config.RATE_LIMIT],
    storage_uri="memory://",
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("BlockchainGateway")
RPC_CONCURRENCY = BoundedSemaphore(int(os.getenv("RPC_CONCURRENCY", "32")))
MAX_RPC_BATCH_SIZE = int(os.getenv("MAX_RPC_BATCH_SIZE", "20"))

# Decorators and helpers
def validate_session(f):
    """Validate session ticket presence"""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not config.DISABLE_TICKET and not session.get("ticket"):
            return error_response("Authentication required", 401)
        return f(*args, **kwargs)
    return wrapper

def error_response(message: str, code: int = 400) -> Response:
    """Standard error response format"""
    return jsonify({
        "success": False,
        "error": message,
        "code": code
    }), code

def jsonrpc_error(code: int, message: str, request_id: Any = None) -> Response:
    """JSON-RPC error response format"""
    return jsonify({
        "jsonrpc": "2.0",
        "error": {"code": code, "message": message},
        "id": request_id
    })

def instance_authorized(node_info: NodeInfo) -> bool:
    """Authorize browser sessions and copied RPC URLs without exposing UUIDs."""
    presented_token = request.headers.get("X-Instance-Token") or request.args.get("token")
    if presented_token and node_info.rpc_token:
        if hmac.compare_digest(presented_token, node_info.rpc_token):
            return True

    ticket = session.get("ticket")
    return bool(ticket and hmac.compare_digest(ticket, node_info.team))

# Request lifecycle handlers
@app.before_request
def initialize_session():
    """Initialize session with challenge and ticket"""
    if config.DISABLE_TICKET and "ticket" not in session:
        session["ticket"] = os.urandom(16).hex()
        
    if "challenge" not in session:
        session["challenge"] = str(Challenge.generate(config.CHALLENGE_LEVEL))

@app.after_request
def add_security_headers(response: Response) -> Response:
    """Add security headers to all responses"""
    for header, value in config.SECURITY_HEADERS.items():
        response.headers[header] = value
    return response

# Core application routes
@app.route("/solution", methods=["POST"])
@limiter.limit("5 per minute")
def handle_solution():
    """Process proof-of-work challenge solution"""
    try:
        solution = request.json.get("solution", "")
        challenge = Challenge.from_string(session["challenge"])
        
        if not check(challenge, solution):
            raise ValueError("Invalid solution")
            
        session["ticket"] = os.urandom(16).hex()
        session.pop("challenge", None)
        return jsonify({"message": "Challenge solved successfully"})
        
    except Exception as e:
        session["challenge"] = str(Challenge.generate(config.CHALLENGE_LEVEL))
        logger.warning(f"Challenge failed: {str(e)}")
        return error_response("Challenge verification failed", 401)

@app.route("/launch", methods=["POST"])
@validate_session
@limiter.limit("6 per minute")
async def launch_instance():
    """Handle blockchain instance launch"""
    try:
        deploy_handler = app.config.get("DEPLOY_HANDLER")
        if not deploy_handler:
            raise RuntimeError("Deployment handler not configured")
            
        node_info = await BLOCKCHAIN_MANAGER.start_instance(session["ticket"], deploy_handler)
        session["data"] = generate_session_data(node_info)
        return jsonify({
            "success": True,
            **session["data"],
        })
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Instance launch failed: {str(e)}")
        return error_response(f"Instance launch failed: {str(e)}", 500)

@app.route("/kill", methods=["POST"])
@validate_session
def kill_instance():
    """Terminate blockchain instance"""
    try:
        BLOCKCHAIN_MANAGER.terminate_instance(session["ticket"])
        session["data"] = None
        return jsonify({
            "success": True,
            "message": "Instance terminated successfully"
        })
        
    except Exception as e:
        logger.error(f"Instance termination failed: {str(e)}")
        return error_response(f"Instance termination failed: {str(e)}", 500)

@app.route("/flag")
@validate_session
@limiter.limit("6 per minute")
async def get_flag():
    """Retrieve flag after successful challenge solution"""
    try:
        if not await BLOCKCHAIN_MANAGER.verify_solution(session["ticket"]):
            return error_response("Challenge not solved yet", 403)
            
        return jsonify({
            "success": True,
            "flag": config.FLAG,
            "message": "Congratulations!"
        })
        
    except Exception as e:
        logger.error(f"Flag retrieval failed: {str(e)}")
        return error_response("Flag verification failed", 500)

@app.route("/<uuid:uuid>", methods=["POST"])
@limiter.limit("120 per minute")
def proxy_request(uuid: str):
    """Proxy HTTP requests to blockchain nodes"""
    try:
        data = request.get_json(silent=True)
        blockchain_type = BLOCKCHAIN_MANAGER.blockchain_type
        rules = config.BLOCKCHAIN_RULES.get(blockchain_type, {})
        
        # Validate JSON-RPC request
        if isinstance(data, list):
            if not data or len(data) > MAX_RPC_BATCH_SIZE:
                return jsonrpc_error(-32600, "Invalid request batch")
            return jsonrpc_error(-32600, "Batch requests are not supported")
        if not isinstance(data, dict) or "method" not in data:
            return jsonrpc_error(-32600, "Invalid request", data.get("id") if isinstance(data, dict) else None)

        # Validate node exists
        if not instance_exists(uuid):
            return jsonrpc_error(-32602, "Invalid instance ID", data.get("id"))
            
        node_info = load_instance(uuid)

        if not instance_authorized(node_info):
            return jsonrpc_error(-32001, "Instance authorization required", data.get("id"))
            
        # Validate method permissions
        method = data["method"]
        if blockchain_type == "eth":
            if method not in rules["allowed_methods"]:
                return jsonrpc_error(-32601, "Method not allowed", data.get("id"))
            # pre-tx hook
            if method == "eth_sendRawTransaction":
                params = data.get("params")
                if not isinstance(params, list) or len(params) != 1 or not isinstance(params[0], str):
                    return jsonrpc_error(-32602, "Invalid raw transaction", data.get("id"))
                try:
                    sender = EthAccount.recover_transaction(params[0])
                except ValueError:
                    return jsonrpc_error(-32602, "Invalid raw transaction", data.get("id"))
                if sender.lower() != node_info.accounts[1].address.lower():
                    return jsonrpc_error(-32003, "Only the player account may submit transactions", data.get("id"))
                pre_tx_hook = app.config.get("PRE_TX_HOOK")
                if pre_tx_hook:
                    status, msg = pre_tx_hook(data, node_info=node_info)
                    if status // 100 != 2:
                        return jsonrpc_error(status, msg, data.get("id"))
                
        elif blockchain_type == "cairo":
            if not any(method.startswith(ns) for ns in rules["allowed_namespaces"]):
                return jsonrpc_error(-32601, "Method not allowed", data.get("id"))
            if method in rules["blocked_methods"]:
                return jsonrpc_error(-32601, "Method not allowed", data.get("id"))
        elif blockchain_type == "solana":
            if any(method.startswith(ns) for ns in rules["blocked_namespaces"]):
                return jsonrpc_error(-32601, "Method not allowed", data.get("id"))
        
        # Forward request to node
        if not RPC_CONCURRENCY.acquire(blocking=False):
            return jsonrpc_error(-32005, "RPC capacity exceeded", data.get("id"))
        try:
            response = requests.post(
                f"http://127.0.0.1:{node_info.port}/",
                json=data,
                timeout=10
            )
        finally:
            RPC_CONCURRENCY.release()
        
        # post-tx hook
        if blockchain_type == "eth":
            if method == "eth_sendRawTransaction":
                post_tx_hook = app.config.get("POST_TX_HOOK")
                if post_tx_hook:
                    status, msg = post_tx_hook(data, response, node_info=node_info)
                    if status // 100 != 2:
                        return jsonrpc_error(status, msg, data.get("id"))

        return Response(
            response.content,
            status=response.status_code,
            headers=dict(response.headers)
        )
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Node communication error: {str(e)}")
        return jsonrpc_error(-32000, "Backend service unavailable", data.get("id") if isinstance(data, dict) else None)

@sock.route("/<uuid:uuid>")
@limiter.limit("240 per minute")
async def proxy_websocket(ws: websockets.WebSocketServerProtocol, uuid: str):
    """Proxy WebSocket connections to blockchain nodes"""
    try:
        if not instance_exists(uuid) or BLOCKCHAIN_MANAGER.blockchain_type != "solana":
            ws.send(json.dumps({
                "jsonrpc": "2.0",
                "error": {"code": -32602, "message": "Invalid instance ID"},
                "id": None
            }))
            return

        node_info = load_instance(uuid)
        if not instance_authorized(node_info):
            ws.send(json.dumps({
                "jsonrpc": "2.0",
                "error": {"code": -32001, "message": "Instance authorization required"},
                "id": None
            }))
            return
        blockchain_type = BLOCKCHAIN_MANAGER.blockchain_type
        rules = config.BLOCKCHAIN_RULES.get(blockchain_type, {})

        async with connect(f"ws://127.0.0.1:{int(node_info.port)+1}/") as node_ws:
            while True:
                message = ws.receive()
                data = json.loads(message)
                
                # Validate method permissions
                if "method" in data:
                    method = data["method"]
                    if blockchain_type == "solana":
                        if any(method.startswith(ns) for ns in rules["blocked_namespaces"]):
                            ws.send(json.dumps({
                                "jsonrpc": "2.0",
                                "error": {"code": -32601, "message": "Method not allowed"},
                                "id": data.get("id")
                            }))
                            continue
                
                try:
                    await asyncio.wait_for(node_ws.send(message), timeout=1)
                    message = await asyncio.wait_for(node_ws.recv(), timeout=1)
                    ws.send(message)
                except asyncio.TimeoutError:
                    logger.warning("WebSocket operation timed out after 1 seconds")
                    continue
                except Exception as e:
                    logger.error(f"WebSocket operation error: {str(e)}")
                    continue

    except Exception as e:
        logger.error(f"WebSocket proxy error: {str(e)}")
        traceback.print_exc()
        try:
            await ws.send(json.dumps({
                "jsonrpc": "2.0",
                "error": {"code": -32000, "message": "Backend service unavailable"},
                "id": None
            }))
        except:
            pass

# Supporting routes
@app.route("/data")
def get_instance_data():
    """Retrieve instance metadata"""
    return jsonify(session.get("data", {}))

@app.route("/status")
@validate_session
def get_instance_status():
    """Check if an instance is running for the current session"""
    try:
        running = team_instance_exists(session["ticket"])
        return jsonify({
            "success": True,
            "running": running
        })
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        return error_response(f"Status check failed: {str(e)}", 500)

@app.route("/challenge")
def get_current_challenge():
    """Get current proof-of-work challenge"""
    return jsonify({"challenge": session.get("challenge")})

# Get the directory where this module is located
_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
_FRONTEND_DIR = os.path.join(_MODULE_DIR, "frontend")

@app.route("/")
def serve_frontend():
    """Serve static frontend interface with challenge name injection"""
    try:
        index_path = os.path.join(_FRONTEND_DIR, "index.html")
        with open(index_path, "r") as f:
            html = f.read()

        try:
            port = int(request.host.split(":")[-1])
        except Exception:
            port = PUBLIC_PORT

        challenge_name = CHALLENGE_NAME
        challenge_name_json = json.dumps(challenge_name)
        challenge_name_html = html_module.escape(challenge_name)

        html = re.sub(r"<title>.*?</title>", f"<title>{challenge_name}</title>", html, count=1, flags=re.DOTALL)
        html = html.replace("Blockchain CTF", challenge_name_html)
        html = html.replace('"Blockchain Launcher"', challenge_name_json)
        html = html.replace("'Blockchain Launcher'", challenge_name_json)

        # Inject challenge name via JavaScript to survive React hydration
        inject_script = f'''<script>
        (() => {{
            const name = {challenge_name_json};
            const applyName = () => {{
                const heading = document.querySelector('h1');
                const target = heading?.querySelector('.text-foreground') || heading;
                if (target && target.textContent !== name) target.textContent = name;
                if (document.title !== name) document.title = name;
            }};
            applyName();
            document.addEventListener('DOMContentLoaded', applyName);
            new MutationObserver(applyName).observe(document.documentElement, {{
                childList: true, subtree: true, characterData: true
            }});
        }})();
        </script></body>'''
        html = html.replace('</body>', inject_script)
        return html, 200, {'Content-Type': 'text/html'}
    except Exception as e:
        logger.error(f"Error serving frontend: {str(e)}")
        return send_file(os.path.join(_FRONTEND_DIR, "index.html"))

@app.route("/favicon.ico")
def serve_favicon():
    """Serve the browser favicon from the exported frontend."""
    return send_file(os.path.join(_FRONTEND_DIR, "ctf-badge.png"), mimetype="image/png")

@app.route("/<path:path>")
def serve_static(path):
    """Serve static files from the frontend directory"""
    try:
        # Prevent directory traversal attacks
        if '..' in path:
            return error_response("Invalid path", 403)
            
        # Handle Next.js static files
        if path.startswith('_next/'):
            return send_from_directory(_FRONTEND_DIR, path)
            
        # Check if file exists
        file_path = os.path.join(_FRONTEND_DIR, path)
        if os.path.isfile(file_path):
            return send_file(file_path)
            
        # If it's a UUID format, return the SPA frontend
        # to let the client-side router handle it
        if config.UUID_PATTERN.match(path):
            return serve_frontend()
            
        # Return the SPA for all other routes that don't match files
        # This allows the Next.js client-side router to handle routes
        if not path.endswith(('.html', '.css', '.js', '.json', '.ico', '.png', '.jpg', '.svg', '.woff', '.woff2')):
            return serve_frontend()
            
        # File not found
        return send_file(os.path.join(_FRONTEND_DIR, "404.html")), 404
    except Exception as e:
        logger.error(f"Error serving static file: {path}, error: {str(e)}")
        return error_response("Resource not found", 404)

# Helper functions
def generate_session_data(node_info: NodeInfo) -> dict:
    """Generate standardized session data structure"""
    base_data = {
        "0": {
            "RPC_URL": f"{{ORIGIN}}/{node_info.uuid}?token={node_info.rpc_token}",
            "WS_URL": f"ws://{{ORIGIN}}/{node_info.uuid}/ws?token={node_info.rpc_token}"
        },
        "message": "Your private blockchain has been deployed. It will automatically terminate in 30 minutes.",
    }
    
    if BLOCKCHAIN_MANAGER.blockchain_type == "solana":
        base_data.update({
            "1": {"PLAYER_KEYPAIR": node_info.accounts[1].private_key},
            "2": {"CTX_PUBKEY": node_info.accounts[2].public_key},
            "3": {"PROGRAM_ID": node_info.contract_addr},
        })
    else:
        base_data.update({
            "1": {"PRIVKEY": node_info.accounts[1].private_key},
            "2": {"SETUP_CONTRACT_ADDR": node_info.contract_addr},
            "3": {"WALLET_ADDR": node_info.accounts[1].address},
        })
    
    return base_data

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return error_response("Resource not found", 404)

@app.errorhandler(500)
def internal_error(e):
    return error_response("Internal server error", 500)

@app.errorhandler(Exception)
def handle_exceptions(e):
    logger.exception(f"Unhandled exception occurred: {str(e)}")
    return error_response(f"An unexpected error occurred: {str(e)}", 500)

# Application initialization
def run_launcher(
    deploy_handler: Callable,
    pre_tx_hook: Callable = None, post_tx_hook: Callable = None
) -> Flask:
    """Initialize and run the application"""
    app.config["DEPLOY_HANDLER"] = deploy_handler
    
    app.config["PRE_TX_HOOK"] = pre_tx_hook
    app.config["POST_TX_HOOK"] = post_tx_hook
    
    return app
