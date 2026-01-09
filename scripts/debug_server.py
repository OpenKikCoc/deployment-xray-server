#!/usr/bin/env python3
import argparse
import json
import os
import sys
import socket
import ssl
import subprocess
import shutil
import time
from datetime import datetime

# ==========================================
# Colors & Helpers
# ==========================================
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
RESET = '\033[0m'

def log(msg, color=RESET, icon="*"):
    print(f"{color}[{icon}] {msg}{RESET}")

def run_cmd(cmd, check=False, shell=False):
    """Run shell command and return result"""
    try:
        # If cmd is a list and shell=True, join it (best practice fix)
        if shell and isinstance(cmd, list):
            cmd = " ".join(cmd)
            
        result = subprocess.run(
            cmd, 
            shell=shell, 
            check=check, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE,
            universal_newlines=True # Replaces text=True for Python < 3.7 compatibility
        )
        return result
    except FileNotFoundError:
        # This specifically catches "command not found" when shell=False
        cmd_name = cmd[0] if isinstance(cmd, list) else cmd
        print(f"{RED}[DEBUG] Command not found: {cmd_name}{RESET}")
        return None
    except Exception as e:
        print(f"{RED}[DEBUG] Execution failed: {e}{RESET}")
        return None

def load_env(file_path='.env'):
    if not os.path.exists(file_path):
        return {}
    env = {}
    with open(file_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                parts = line.split('=', 1)
                if len(parts) == 2:
                    env[parts[0]] = parts[1]
    return env

# ==========================================
# Server Side Checks
# ==========================================
def check_docker_command():
    """Detect if we should use 'docker compose' or 'docker-compose'"""
    if shutil.which('docker-compose'):
        return ['docker-compose']
    elif shutil.which('docker'):
        # Check if 'docker compose' subcommand works
        res = run_cmd(['docker', 'compose', 'version'])
        if res and res.returncode == 0:
            return ['docker', 'compose']
    return None

DOCKER_COMPOSE_CMD = []

def check_server_config():
    log("Verifying Xray Config Syntax...", CYAN)
    
    # Check if config.json exists
    # Note: On server, we expect config.json to be generated or template available.
    # But usually we want to check the RUNNING config inside container.
    
    if not shutil.which('docker'):
        log("Docker not found. Cannot perform server checks.", RED, "!")
        return

    # Method 1: Dump config from running container
    log("dumping config from container 'xray'...", YELLOW)
    res = run_cmd(["docker", "cp", "xray:/etc/xray/config.json", "./debug_dump.json"])
    
    if res and res.returncode == 0:
        log("Config dumped successfully.", GREEN, "+")
        
        # Method 2: Validate using xray core
        log("Validating config using xray-core...", YELLOW)
        # We mount the dumped config and local certs to a temporary container to test
        # Note: We assume ./certs exists on host as mapped in docker-compose
        
        cmd = [
            "docker", "run", "--rm",
            "-v", f"{os.getcwd()}/debug_dump.json:/etc/xray/config.json",
            "-v", f"{os.getcwd()}/certs:/etc/xray/certs",
            "ghcr.io/xtls/xray-core:latest",
            "run", "-test", "-c", "/etc/xray/config.json"
        ]
        
        val_res = run_cmd(cmd)
        if val_res and val_res.returncode == 0:
            log("Config Syntax & Cert Paths: VALID", GREEN, "+")
            print(val_res.stderr) # Xray prints validation info to stderr
        else:
            log("Config Validation FAILED", RED, "!")
            if val_res:
                print(val_res.stderr)
                print(val_res.stdout)
                
        # Cleanup
        if os.path.exists("./debug_dump.json"):
            os.remove("./debug_dump.json")
    else:
        log("Failed to dump config. Is 'xray' container running?", RED, "!")
        if res: print(res.stderr)

def check_server_certs():
    log("Checking Certificates...", CYAN)
    cert_path = "./certs/server.crt"
    key_path = "./certs/server.key"
    
    if not os.path.exists(cert_path) or not os.path.exists(key_path):
        log(f"Cert files missing in {os.getcwd()}/certs", RED, "!")
        return

    # Check expiration using openssl
    cmd = ["openssl", "x509", "-in", cert_path, "-noout", "-enddate"]
    res = run_cmd(cmd)
    if res and res.returncode == 0:
        log(f"Cert Found: {res.stdout.strip()}", GREEN, "+")
    else:
        log("Failed to parse certificate.", RED, "!")
        if res: print(res.stderr)

def check_docker_status():
    global DOCKER_COMPOSE_CMD
    DOCKER_COMPOSE_CMD = check_docker_command()
    
    if not DOCKER_COMPOSE_CMD:
        log("Neither 'docker compose' nor 'docker-compose' found.", RED, "!")
        return

    log(f"Checking Container Status (using {' '.join(DOCKER_COMPOSE_CMD)})...", CYAN)
    res = run_cmd(DOCKER_COMPOSE_CMD + ["ps"])
    if res:
        print(res.stdout)
    
    log("Checking Xray Logs (Tail 10)...", CYAN)
    res = run_cmd(DOCKER_COMPOSE_CMD + ["logs", "--tail=10", "xray"])
    if res:
        print(res.stdout)
        print(res.stderr)

# ==========================================
# Client Side Checks
# ==========================================
def check_network_connectivity(host, port):
    log(f"Checking TCP/TLS to {host}:{port}...", CYAN)
    
    # TCP
    try:
        socket.create_connection((host, port), timeout=5).close()
        log("TCP Connection: OK", GREEN, "+")
    except Exception as e:
        log(f"TCP Connection FAILED: {e}", RED, "!")
        return False

    # TLS
    try:
        context = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                subject = dict(x[0] for x in cert['subject'])
                issuer = dict(x[0] for x in cert['issuer'])
                log(f"TLS Handshake: OK (CN={subject.get('commonName')}, Issuer={issuer.get('commonName')})", GREEN, "+")
    except Exception as e:
        log(f"TLS Handshake FAILED: {e}", RED, "!")
        return False
        
    return True

def check_end_to_end(domain, uuid):
    log("Starting End-to-End Simulation...", CYAN)
    
    if not shutil.which('docker'):
        log("Docker not found locally. Skipping End-to-End test.", YELLOW, "-")
        return

    # Generate temp client config
    client_config = {
        "log": {"loglevel": "warning"},
        "inbounds": [{"port": 10800, "listen": "0.0.0.0", "protocol": "socks", "settings": {"udp": True}}],
        "outbounds": [{
            "protocol": "vless",
            "settings": {
                "vnext": [{
                    "address": domain, 
                    "port": 443, 
                    "users": [{"id": uuid, "encryption": "none"}]
                }]
            },
            "streamSettings": {
                "network": "tcp", 
                "security": "tls", 
                "tlsSettings": {"serverName": domain}
            }
        }]
    }
    
    with open('test_client.json', 'w') as f:
        json.dump(client_config, f)
        
    container_name = f"xray-debug-{int(time.time())}"
    
    try:
        log("Starting temporary Xray Client...", YELLOW)
        # Run Xray Client Container
        cmd = [
            "docker", "run", "-d", "--rm", "--name", container_name,
            "-v", f"{os.getcwd()}/test_client.json:/etc/xray/config.json",
            "-p", "10800:10800",
            "ghcr.io/xtls/xray-core:latest",
            "run", "-c", "/etc/xray/config.json"
        ]
        run_cmd(cmd, check=True)
        time.sleep(2) # Wait for startup
        
        # Test Connection via Proxy
        target_url = "https://www.google.com" if "CN" not in domain else "https://www.baidu.com"
        log(f"Testing Proxy connection to {target_url}...", YELLOW)
        
        curl_cmd = [
            "curl", "-4", "-I", "-s", "-v", 
            "--socks5", "127.0.0.1:10800",
            "--connect-timeout", "10",
            target_url
        ]
        res = run_cmd(curl_cmd)
        
        if res and res.returncode == 0:
            log("End-to-End Connection: SUCCESS", GREEN, "+")
        else:
            log("End-to-End Connection: FAILED", RED, "!")
            if res:
                log("Curl Error Detail:", RED)
                print(res.stderr)
            
            # Dump Logs
            log("Xray Client Logs:", YELLOW)
            logs = run_cmd(["docker", "logs", container_name])
            if logs: print(logs.stderr)
            
    except Exception as e:
        log(f"Error during E2E test: {e}", RED, "!")
    finally:
        run_cmd(["docker", "stop", container_name])
        if os.path.exists("test_client.json"):
            os.remove("test_client.json")

# ==========================================
# Main Entry
# ==========================================
def main():
    parser = argparse.ArgumentParser(description="Xray Deployment Debugger")
    parser.add_argument('--mode', choices=['server', 'client', 'auto'], default='auto', help="Debug mode")
    args = parser.parse_args()
    
    print("========================================")
    print("   Xray Debugger")
    print("========================================")

    # Load Env
    env = load_env()
    domain = env.get('DOMAIN')
    uuid = env.get('UUID')
    
    if args.mode == 'auto':
        # Simple heuristic: if docker-compose.yml exists, maybe we are on server?
        # But user might have source code on client too.
        # Default to client check unless --server is specified, 
        # or if we detect we are likely on the server (e.g. valid certs exist).
        if os.path.exists("./certs/server.key"):
            args.mode = 'server'
        else:
            args.mode = 'client'
    
    log(f"Mode: {args.mode.upper()}", GREEN)

    if args.mode == 'server':
        check_docker_status()
        check_server_certs()
        check_server_config()
    else:
        if not domain or not uuid:
            log("Missing DOMAIN/UUID in .env. Cannot run client checks.", RED, "!")
            sys.exit(1)
        
        log(f"Target: {domain} | UUID: {uuid}", YELLOW)
        if check_network_connectivity(domain, 443):
            check_end_to_end(domain, uuid)

if __name__ == "__main__":
    main()
