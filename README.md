# Hikvision Monitor

独立的海康 RTSP 监控预览小应用，支持多路摄像头管理与 YOLO 目标检测。

## 功能特性

- 🎥 海康威视 RTSP 视频流实时预览
- 📷 多路摄像头管理（添加、删除、切换）
- 🤖 可选 YOLO 目标检测（人员/车辆）
- 🔄 断线自动重连
- 📱 响应式布局，支持手机/窄屏访问

## 安装

```bash
pip install -r requirements.txt
```

## 配置

复制 `.env.example` 为 `.env`，填入你的摄像头信息：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
RTSP_URL=rtsp://admin:your_password@192.168.1.100:554/Streaming/Channels/102
CAMERA_WEB_URL=http://192.168.1.100/doc/page/preview.asp
ENABLE_YOLO=false
```

> ⚠️ 密码中含有特殊字符（如 `@`）时需 URL 编码，例如 `@` → `%40`

## 启动

```bash
python main.py
```

浏览器打开：

```
http://127.0.0.1:8000
```

Windows 用户也可以直接双击 `start.bat`。

## YOLO 目标检测（可选）

如需开启 YOLO 检测，在 `.env` 中配置：

```env
ENABLE_YOLO=true
YOLO_MODEL_PATH=./models/yolov8s.pt
```

下载 YOLOv8 模型放到对应路径，或修改 `YOLO_MODEL_PATH` 指向已有模型文件。

如只想看监控预览，不跑检测，保持 `ENABLE_YOLO=false` 即可。

## 配置参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `RTSP_URL` | 摄像头 RTSP 地址 | - |
| `CAMERA_WEB_URL` | 海康摄像头网页后台地址 | - |
| `ENABLE_YOLO` | 是否开启 YOLO 检测 | `false` |
| `YOLO_MODEL_PATH` | YOLO 模型路径 | - |
| `STREAM_WIDTH` | 视频流宽度（px） | `960` |
| `JPEG_QUALITY` | JPEG 压缩质量（1-100） | `82` |
| `DETECT_EVERY_N_FRAMES` | 每 N 帧做一次检测 | `10` |
| `RECONNECT_DELAY` | 断线重连间隔（秒） | `2` |

## 项目结构

```
hikvision-monitor/
├── main.py              # Flask 后端入口
├── camera_service.py    # 视频流处理与 YOLO 检测
├── config.py            # 配置与摄像头数据管理
├── templates/
│   └── index.html       # 前端页面模板
├── static/
│   ├── app.js           # 前端交互逻辑
│   └── app.css          # 页面样式
├── data/                # 摄像头数据（本地保存，不提交）
├── requirements.txt     # 基础依赖
├── requirements-yolo.txt# YOLO 相关依赖
├── .env.example         # 配置示例
└── start.bat            # Windows 一键启动脚本
```

## 许可证

MIT
