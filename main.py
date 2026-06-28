from flask import Flask, Response, jsonify, render_template, request, stream_with_context

from ipaddress import AddressValueError

from camera_service import generate_stream, get_status
from config import (
    ENABLE_YOLO,
    add_camera,
    delete_camera,
    get_active_camera,
    get_active_camera_id,
    get_camera_ip,
    get_camera_web_url,
    get_cameras,
    get_rtsp_url,
    set_active_camera,
    update_camera_ip,
)

app = Flask(__name__)


@app.route("/")
def index():
    return render_template(
        "index.html",
        has_rtsp_url=bool(get_rtsp_url()),
        active_camera=get_active_camera(),
        active_camera_id=get_active_camera_id(),
        cameras=get_cameras(),
        camera_ip=get_camera_ip(),
        camera_web_url=get_camera_web_url(),
        yolo_enabled=ENABLE_YOLO,
    )


@app.route("/api/stream")
def stream():
    detect = request.args.get("detect", "0") == "1"
    target = request.args.get("target", "person")
    camera_id = request.args.get("camera_id", "")
    return Response(
        stream_with_context(generate_stream(detect=detect, target=target, camera_id=camera_id)),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/api/status")
def status():
    return jsonify(get_status())


@app.route("/api/camera", methods=["GET", "POST"])
def camera_config():
    if request.method == "GET":
        active_camera = get_active_camera()
        return jsonify(
            {
                "has_rtsp_url": bool(get_rtsp_url()),
                "active_camera_id": get_active_camera_id(),
                "active_camera": active_camera,
                "cameras": get_cameras(),
                "ip": get_camera_ip(),
                "camera_web_url": get_camera_web_url(),
            }
        )

    payload = request.get_json(silent=True) or {}
    new_ip = str(payload.get("ip", "")).strip()
    camera_id = str(payload.get("camera_id", "")).strip() or None
    if not new_ip:
        return jsonify({"error": "请输入新的摄像头 IP"}), 400

    try:
        result = update_camera_ip(new_ip, camera_id=camera_id)
    except (ValueError, AddressValueError):
        return jsonify({"error": "IP 格式不正确，请输入类似 192.168.31.238 的地址"}), 400
    except KeyError:
        return jsonify({"error": "找不到这个摄像头"}), 404

    return jsonify(
        {
            "has_rtsp_url": bool(get_rtsp_url()),
            "active_camera_id": get_active_camera_id(),
            "active_camera": get_active_camera(),
            "cameras": get_cameras(),
            **result,
        }
    )


@app.route("/api/cameras", methods=["GET", "POST"])
def cameras_config():
    if request.method == "GET":
        return jsonify({"active_camera_id": get_active_camera_id(), "cameras": get_cameras()})

    payload = request.get_json(silent=True) or {}
    ip = str(payload.get("ip", "")).strip()
    name = str(payload.get("name", "")).strip()
    if not ip:
        return jsonify({"error": "请输入摄像头 IP"}), 400

    try:
        camera = add_camera(ip, name=name)
    except (ValueError, AddressValueError) as exc:
        return jsonify({"error": str(exc) or "IP 格式不正确"}), 400

    return jsonify({"active_camera_id": get_active_camera_id(), "camera": camera, "cameras": get_cameras()})


@app.route("/api/cameras/<camera_id>", methods=["PATCH", "DELETE"])
def camera_item(camera_id):
    if request.method == "DELETE":
        try:
            removed = delete_camera(camera_id)
        except KeyError:
            return jsonify({"error": "找不到这个摄像头"}), 404
        return jsonify({"active_camera_id": get_active_camera_id(), "removed": removed, "cameras": get_cameras()})

    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action", "")).strip()
    try:
        if action == "activate":
            camera = set_active_camera(camera_id)
            return jsonify({"active_camera_id": get_active_camera_id(), "active_camera": camera, "cameras": get_cameras()})

        if "ip" in payload:
            camera = update_camera_ip(str(payload.get("ip", "")).strip(), camera_id=camera_id)
            return jsonify({"active_camera_id": get_active_camera_id(), "camera": camera, "cameras": get_cameras()})
    except (ValueError, AddressValueError):
        return jsonify({"error": "IP 格式不正确，请输入类似 192.168.31.238 的地址"}), 400
    except KeyError:
        return jsonify({"error": "找不到这个摄像头"}), 404

    return jsonify({"error": "没有可执行的操作"}), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False, threaded=True)
