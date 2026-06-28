# 项目文件说明

这个项目是一个 Flask 写的海康 RTSP 监控预览小工具。下面按文件说明每个东西是干嘛的。

## 启动和依赖

### `start.bat`

Windows 启动脚本。双击它会进入当前项目目录，然后运行后端服务。

### `requirements.txt`

项目基础依赖列表。第一次运行前用：

```bat
python -m pip install -r requirements.txt
```

里面包含 Flask、OpenCV、dotenv、Pillow、ultralytics 等依赖。

### `requirements-yolo.txt`

YOLO 检测相关的单独依赖文件。如果只想装检测相关依赖，可以参考这个文件。

## 后端代码

### `main.py`

Flask 后端入口文件。

主要负责：

- 打开首页 `/`
- 提供视频流接口 `/api/stream`
- 提供状态接口 `/api/status`
- 提供单个摄像头配置接口 `/api/camera`
- 提供多个摄像头管理接口 `/api/cameras`
- 启动本地服务，默认地址是 `http://127.0.0.1:8000`

### `config.py`

配置和摄像头数据管理文件。

主要负责：

- 读取 `.env`
- 读取和保存 `data/cameras.json`
- 管理当前选中的摄像头
- 添加、删除、切换摄像头
- 修改摄像头 IP
- 根据新 IP 自动替换 RTSP 地址和海康后台地址里的 IP

### `camera_service.py`

摄像头视频处理文件。

主要负责：

- 连接海康 RTSP 视频流
- 把视频帧转成浏览器能看的 MJPEG 流
- 断线后自动重连
- 返回当前连接状态
- 如果开启 YOLO，给画面加检测框

## 前端页面

### `templates/index.html`

网页模板文件。

主要负责页面结构：

- 标题栏
- 原始画面区域
- 检测画面区域
- 监控列表
- 新增监控输入框
- 当前摄像头 IP 修改框
- 开始、停止、检测等按钮
- 状态显示区域

### `static/app.js`

网页交互逻辑文件。

主要负责：

- 点击开始后加载视频流
- 停止预览
- 开关 YOLO 检测
- 切换人员/车辆检测
- 添加监控
- 删除监控
- 切换当前监控
- 修改当前监控 IP
- 定时读取后端状态并刷新页面文字

### `static/app.css`

网页样式文件。

主要负责：

- 页面布局
- 视频区域样式
- 按钮样式
- 监控列表样式
- 状态面板样式
- 手机/窄屏适配

## 配置和数据

### `.env`

本地运行配置文件。

这里保存：

- 当前选中摄像头的 `RTSP_URL`
- 当前选中摄像头的 `CAMERA_WEB_URL`
- 是否开启 YOLO
- 画面宽度、JPEG 质量、重连间隔等参数
- 兼容用的 `CAMERAS` 和 `ACTIVE_CAMERA_ID`

注意：`.env` 通常包含密码，不建议发给别人。

### `.env.example`

配置示例文件。

新机器部署时可以复制它为 `.env`，再改里面的账号、密码、IP。

### `data/cameras.json`

多个摄像头的数据文件。

现在程序会优先从这里读取摄像头列表，结构大概是：

```json
{
  "active_camera_id": "camera-1",
  "cameras": [
    {
      "id": "camera-1",
      "name": "监控 1",
      "ip": "169.254.102.72",
      "rtsp_url": "rtsp://admin:密码@169.254.102.72:554/Streaming/Channels/102",
      "camera_web_url": "http://169.254.102.72/doc/page/preview.asp"
    }
  ]
}
```

字段说明：

- `active_camera_id`：当前选中的摄像头 ID
- `id`：摄像头唯一 ID
- `name`：页面上显示的名称
- `ip`：摄像头当前 IP
- `rtsp_url`：后端连接摄像头的视频流地址
- `camera_web_url`：海康摄像头网页后台地址

## 项目说明

### `README.md`

原来的项目使用说明。

主要写了：

- 怎么安装依赖
- 怎么配置 `.env`
- 怎么启动项目
- RTSP 地址示例

### `.gitignore`

告诉 Git 哪些文件不用提交。

例如：

- `.env`
- `__pycache__/`
- `*.pyc`
- `*.log`
- 虚拟环境目录

## 自动生成文件

### `__pycache__/`

Python 自动生成的缓存目录。

里面的 `.pyc` 文件不用手动改，也不用管。删除后 Python 下次运行还会自动生成。

