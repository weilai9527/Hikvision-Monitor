import os
import json
import threading
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent
CAMERA_DATA_PATH = BASE_DIR / "data" / "cameras.json"
if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: str) -> int:
    return int(os.environ.get(name, default))


def env_float(name: str, default: str) -> float:
    return float(os.environ.get(name, default))


def resolve_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return (BASE_DIR / path).resolve()


_config_lock = threading.Lock()
_legacy_rtsp_url = os.environ.get("RTSP_URL", "")
_legacy_camera_web_url = os.environ.get("CAMERA_WEB_URL", "")
ENABLE_YOLO = env_bool("ENABLE_YOLO", "0")
YOLO_MODEL_PATH = resolve_path(os.environ.get("YOLO_MODEL_PATH", "../vision-person-marker/models/yolov8s.pt"))
YOLO_DEVICE = os.environ.get("YOLO_DEVICE", "auto")
STREAM_WIDTH = env_int("STREAM_WIDTH", "960")
JPEG_QUALITY = env_int("JPEG_QUALITY", "82")
DETECT_EVERY_N_FRAMES = env_int("DETECT_EVERY_N_FRAMES", "10")
RECONNECT_DELAY = env_float("RECONNECT_DELAY", "2")
RTSP_TRANSPORT = os.environ.get("RTSP_TRANSPORT", "tcp")


def _replace_url_host(url: str, new_host: str) -> str:
    if not url:
        return url

    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return url

    userinfo = ""
    hostport = parts.netloc
    if "@" in hostport:
        userinfo, hostport = hostport.rsplit("@", 1)
        userinfo += "@"

    if hostport.startswith("["):
        closing = hostport.find("]")
        suffix = hostport[closing + 1 :] if closing != -1 else ""
    else:
        suffix = ""
        if ":" in hostport:
            suffix = hostport[hostport.find(":") :]

    return urlunsplit((parts.scheme, f"{userinfo}{new_host}{suffix}", parts.path, parts.query, parts.fragment))


def _camera_ip_from_url(url: str) -> str:
    return urlsplit(url).hostname or "" if url else ""


def _make_camera_id(index: int) -> str:
    return f"camera-{index}"


def _normalize_camera(camera: dict, index: int) -> dict:
    camera_id = str(camera.get("id") or _make_camera_id(index)).strip()
    name = str(camera.get("name") or f"监控 {index}").strip()
    rtsp_url = str(camera.get("rtsp_url") or "").strip()
    camera_web_url = str(camera.get("camera_web_url") or "").strip()
    ip = str(camera.get("ip") or _camera_ip_from_url(rtsp_url) or _camera_ip_from_url(camera_web_url)).strip()
    return {
        "id": camera_id,
        "name": name,
        "ip": ip,
        "rtsp_url": rtsp_url,
        "camera_web_url": camera_web_url,
    }


def _load_cameras() -> list[dict]:
    camera_data = _load_camera_data()
    data_cameras = camera_data.get("cameras")
    if isinstance(data_cameras, list):
        cameras = []
        for index, camera in enumerate(data_cameras, start=1):
            if isinstance(camera, dict):
                normalized = _normalize_camera(camera, index)
                if normalized["rtsp_url"] or normalized["ip"]:
                    cameras.append(normalized)
        if cameras:
            return cameras

    raw_cameras = os.environ.get("CAMERAS", "").strip()
    cameras = []
    if raw_cameras:
        try:
            parsed = json.loads(raw_cameras)
        except json.JSONDecodeError:
            parsed = []
        if isinstance(parsed, list):
            for index, camera in enumerate(parsed, start=1):
                if isinstance(camera, dict):
                    normalized = _normalize_camera(camera, index)
                    if normalized["rtsp_url"] or normalized["ip"]:
                        cameras.append(normalized)

    if not cameras and (_legacy_rtsp_url or _legacy_camera_web_url):
        ip = _camera_ip_from_url(_legacy_rtsp_url) or _camera_ip_from_url(_legacy_camera_web_url)
        cameras.append(
            {
                "id": "camera-1",
                "name": "监控 1",
                "ip": ip,
                "rtsp_url": _legacy_rtsp_url,
                "camera_web_url": _legacy_camera_web_url,
            }
        )

    return cameras


def _load_camera_data() -> dict:
    if not CAMERA_DATA_PATH.exists():
        return {}

    try:
        data = json.loads(CAMERA_DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def _load_active_camera_id() -> str:
    camera_data = _load_camera_data()
    data_active_id = str(camera_data.get("active_camera_id") or "").strip()
    return data_active_id or os.environ.get("ACTIVE_CAMERA_ID", "")


_active_camera_id = _load_active_camera_id()
_cameras = _load_cameras()
if not _active_camera_id and _cameras:
    _active_camera_id = _cameras[0]["id"]


def _public_camera(camera: dict) -> dict:
    return {
        "id": camera["id"],
        "name": camera["name"],
        "ip": camera["ip"],
        "camera_web_url": camera["camera_web_url"],
        "has_rtsp_url": bool(camera["rtsp_url"]),
    }


def _find_camera(camera_id: str | None = None) -> dict | None:
    selected_id = camera_id or _active_camera_id
    if selected_id:
        for camera in _cameras:
            if camera["id"] == selected_id:
                return camera
    return _cameras[0] if _cameras else None


def get_cameras() -> list[dict]:
    with _config_lock:
        return [_public_camera(camera) for camera in _cameras]


def get_active_camera_id() -> str:
    with _config_lock:
        return _active_camera_id


def get_active_camera() -> dict:
    with _config_lock:
        camera = _find_camera()
        return _public_camera(camera) if camera else {}


def get_rtsp_url(camera_id: str | None = None) -> str:
    with _config_lock:
        camera = _find_camera(camera_id)
        return camera["rtsp_url"] if camera else ""


def get_camera_web_url(camera_id: str | None = None) -> str:
    with _config_lock:
        camera = _find_camera(camera_id)
        return camera["camera_web_url"] if camera else ""


def get_camera_ip(camera_id: str | None = None) -> str:
    with _config_lock:
        camera = _find_camera(camera_id)
        return camera["ip"] if camera else ""


def _next_camera_id() -> str:
    used_ids = {camera["id"] for camera in _cameras}
    index = 1
    while _make_camera_id(index) in used_ids:
        index += 1
    return _make_camera_id(index)


def _write_env_values(values: dict[str, str]) -> None:
    env_path = BASE_DIR / ".env"
    existing_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    seen = set()
    new_lines = []

    for line in existing_lines:
        key = line.split("=", 1)[0].strip() if "=" in line else ""
        if key in values and line.lstrip() and not line.lstrip().startswith("#"):
            new_lines.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            new_lines.append(line)

    for key, value in values.items():
        if key not in seen:
            new_lines.append(f"{key}={value}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _save_camera_state() -> None:
    active = _find_camera()
    CAMERA_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    CAMERA_DATA_PATH.write_text(
        json.dumps({"active_camera_id": _active_camera_id, "cameras": _cameras}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    values = {
        "CAMERAS": json.dumps(_cameras, ensure_ascii=False, separators=(",", ":")),
        "ACTIVE_CAMERA_ID": _active_camera_id,
        "RTSP_URL": active["rtsp_url"] if active else "",
        "CAMERA_WEB_URL": active["camera_web_url"] if active else "",
    }
    _write_env_values(values)


def set_active_camera(camera_id: str) -> dict:
    global _active_camera_id
    with _config_lock:
        camera = _find_camera(camera_id)
        if camera is None or camera["id"] != camera_id:
            raise KeyError("camera not found")
        _active_camera_id = camera_id
        os.environ["ACTIVE_CAMERA_ID"] = _active_camera_id
        os.environ["RTSP_URL"] = camera["rtsp_url"]
        os.environ["CAMERA_WEB_URL"] = camera["camera_web_url"]
        _save_camera_state()
        return _public_camera(camera)


def update_camera_ip(new_ip: str, camera_id: str | None = None) -> dict[str, str]:
    clean_ip = new_ip.strip()
    ip_address(clean_ip)

    with _config_lock:
        camera = _find_camera(camera_id)
        if camera is None:
            raise KeyError("camera not found")

        camera["ip"] = clean_ip
        camera["rtsp_url"] = _replace_url_host(camera["rtsp_url"], clean_ip)
        camera["camera_web_url"] = _replace_url_host(camera["camera_web_url"], clean_ip)
        if camera["id"] == _active_camera_id:
            os.environ["RTSP_URL"] = camera["rtsp_url"]
            os.environ["CAMERA_WEB_URL"] = camera["camera_web_url"]
        _save_camera_state()
        return _public_camera(camera)


def add_camera(ip: str, name: str = "") -> dict:
    clean_ip = ip.strip()
    ip_address(clean_ip)

    global _active_camera_id
    with _config_lock:
        template = _find_camera()
        if template is None or not template["rtsp_url"]:
            raise ValueError("请先配置一个可用的 RTSP_URL 作为模板")

        camera = {
            "id": _next_camera_id(),
            "name": name.strip() or f"监控 {len(_cameras) + 1}",
            "ip": clean_ip,
            "rtsp_url": _replace_url_host(template["rtsp_url"], clean_ip),
            "camera_web_url": _replace_url_host(template["camera_web_url"], clean_ip),
        }
        _cameras.append(camera)
        if not _active_camera_id:
            _active_camera_id = camera["id"]
        _save_camera_state()
        return _public_camera(camera)


def delete_camera(camera_id: str) -> dict:
    global _active_camera_id
    with _config_lock:
        index = next((idx for idx, camera in enumerate(_cameras) if camera["id"] == camera_id), None)
        if index is None:
            raise KeyError("camera not found")
        removed = _cameras.pop(index)
        if _active_camera_id == camera_id:
            _active_camera_id = _cameras[0]["id"] if _cameras else ""
        _save_camera_state()
        return _public_camera(removed)


RTSP_URL = get_rtsp_url()
CAMERA_WEB_URL = get_camera_web_url()
