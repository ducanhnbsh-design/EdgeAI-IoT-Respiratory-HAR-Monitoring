"""Cài và kiểm tra môi trường theo vị trí giải nén, không chứa đường dẫn máy tác giả."""
import argparse
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent
VENV_PYTHON = ROOT / '.venv' / 'Scripts' / 'python.exe'
PROBE = "import sys,struct,json; print(json.dumps({'version':list(sys.version_info[:2]),'bits':struct.calcsize('P')*8,'prefix':sys.prefix}))"


def probe(command):
    try:
        p = subprocess.run(command + ['-c', PROBE], capture_output=True, text=True, timeout=15)
        data = json.loads(p.stdout.strip())
        if p.returncode == 0 and [3, 11] <= data['version'] <= [3, 13] and data['bits'] == 64:
            return data
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


def select_python():
    candidates = []
    if shutil.which('py'):
        candidates += [['py', '-' + v] for v in ('3.13', '3.12', '3.11')]
    candidates += [[sys.executable], ['python']]
    return next((cmd for cmd in candidates if probe(cmd)), None)


def install():
    if os.name != 'nt':
        raise RuntimeError('Dùng setup_linux.sh trên Linux; bộ cài này dành Windows.')
    if VENV_PYTHON.exists():
        data = probe([str(VENV_PYTHON)])
        if not data or Path(data['prefix']).resolve() != VENV_PYTHON.parent.parent.resolve():
            raise RuntimeError('.venv không dùng được tại vị trí này. Đóng Python, đổi tên .venv cũ rồi chạy lại setup; không sao chép .venv giữa máy.')
    else:
        python = select_python()
        if python is None:
            raise RuntimeError('Cài Python 64-bit 3.11, 3.12 hoặc 3.13 từ https://www.python.org/downloads/windows/ rồi chạy lại.')
        subprocess.run(python + ['-m', 'venv', str(ROOT / '.venv')], check=True)
    subprocess.run([str(VENV_PYTHON), '-m', 'pip', 'install', '--only-binary=:all:', '-r', str(ROOT / 'requirements.txt')], check=True)
    subprocess.run([str(VENV_PYTHON), '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_core.py'], cwd=ROOT, check=True)
    subprocess.run([str(VENV_PYTHON), '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_assessment.py'], cwd=ROOT, check=True)
    subprocess.run([str(VENV_PYTHON), '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_windows_setup.py'], cwd=ROOT, check=True)
    print('DA CAI DAT. Chay 1_CHAY_AI_VA_MIBAND.bat hoac 2_CHAY_AI_TU_MQTT.bat.')


def ollama_executable():
    found = shutil.which('ollama')
    if found:
        return found
    local = os.environ.get('LOCALAPPDATA')
    candidate = Path(local) / 'Programs' / 'Ollama' / 'ollama.exe' if local else None
    return str(candidate) if candidate and candidate.is_file() else None


def model_endpoint(url):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, '/api/tags', '', ''))


def ollama_check(cfg):
    try:
        with urllib.request.urlopen(model_endpoint(cfg['ai']['url']), timeout=5) as response:
            body = json.load(response)
        models = {m.get('name', m.get('model')) for m in body.get('models', [])}
        model = cfg['ai']['model']
        if model in models or (':' not in model and model + ':latest' in models):
            return True, 'Ollama va model da san sang: ' + model
        return False, 'Chua co model. Chay CAI_MODEL_AI.bat hoac ollama pull ' + model
    except Exception as exc:
        return False, 'Khong ket noi duoc Ollama. Mo ung dung Ollama; ' + str(exc)[:160]


def check(mqtt_only=False):
    cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    problems = []
    print('Python:', sys.executable, platform.python_version(), platform.machine())
    if not probe([sys.executable]):
        problems.append('Can Python 64-bit 3.11..3.13.')
    names = ['numpy', 'scipy', 'paho.mqtt.client', 'matplotlib']
    if cfg['ble']['enabled'] and not mqtt_only:
        names.append('bleak')
    for name in names:
        try:
            importlib.import_module(name)
            print('OK thu vien:', name)
        except Exception as exc:
            problems.append(name + ': ' + str(exc))
    try:
        with socket.create_connection((cfg['mqtt']['host'], cfg['mqtt']['port']), timeout=5):
            print('OK TCP broker; chua xac nhan dang nhap/ACL:', cfg['mqtt']['host'])
    except OSError as exc:
        problems.append('Khong toi duoc broker: ' + str(exc))
    if cfg['ai']['enabled']:
        ready, message = ollama_check(cfg)
        print(message)
        if not ready:
            problems.append(message)
    print('Che do:', 'NHAN MQTT, KHONG QUET BLE' if mqtt_only else 'THEO config.json; can Bluetooth neu ble.enabled=true')
    print('Can dong bo gio Windows. Chi chay mot bo xu ly cho cung nguoi/topic.')
    if problems:
        for problem in problems:
            print('CAN KIEM TRA:', problem)
        return 1
    print('KIEM TRA CO BAN DAT. Chua thay the thu Mi Band va MQTT that.')
    return 0


def install_model():
    cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    executable = ollama_executable()
    if executable is None:
        raise RuntimeError('Cai Ollama tu https://ollama.com/download/windows, mo Ollama, sau do chay lai CAI_MODEL_AI.bat.')
    ready, _ = ollama_check(cfg)
    if ready:
        print('Model da co. Khong tai lai.')
        return
    # Chỉ tải model đã khai báo; không cài hoặc chạy trình cài đặt bên ngoài.
    subprocess.run([executable, 'pull', cfg['ai']['model']], check=True)
    ready, message = ollama_check(cfg)
    print(message)
    if not ready:
        raise RuntimeError('Mo Ollama va thu lai kiem tra moi truong.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['install', 'check', 'model'])
    parser.add_argument('--mqtt-only', action='store_true')
    args = parser.parse_args()
    if args.command == 'install':
        install()
    elif args.command == 'model':
        install_model()
    else:
        return check(args.mqtt_only)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError, OSError) as exc:
        print('CHUA HOAN TAT:', exc)
        raise SystemExit(1)
