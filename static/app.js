(function () {
    const monitor = document.querySelector(".monitor");
    const rawStream = document.getElementById("rawStream");
    const detectStream = document.getElementById("detectStream");
    const rawPlaceholder = document.getElementById("rawPlaceholder");
    const detectPlaceholder = document.getElementById("detectPlaceholder");
    const startButton = document.getElementById("startButton");
    const stopButton = document.getElementById("stopButton");
    const detectButton = document.getElementById("detectButton");
    const targetButton = document.getElementById("targetButton");
    const saveIpButton = document.getElementById("saveIpButton");
    const cameraIpInput = document.getElementById("cameraIpInput");
    const sourceInput = document.getElementById("sourceInput");
    const cameraWebLink = document.getElementById("cameraWebLink");
    const cameraList = document.getElementById("cameraList");
    const newCameraNameInput = document.getElementById("newCameraNameInput");
    const newCameraIpInput = document.getElementById("newCameraIpInput");
    const addCameraButton = document.getElementById("addCameraButton");
    const statusText = document.getElementById("statusText");
    const statusDot = document.getElementById("statusDot");
    const rawChip = document.getElementById("rawChip");
    const detectChip = document.getElementById("detectChip");
    const countLabel = document.getElementById("countLabel");
    const countValue = document.getElementById("countValue");
    const meta = document.getElementById("meta");
    const hint = document.getElementById("hint");
    const toast = document.getElementById("toast");

    let cameras = Array.isArray(window.INITIAL_CAMERAS) ? window.INITIAL_CAMERAS : [];
    let activeCameraId = monitor.dataset.activeCameraId || (cameras[0] && cameras[0].id) || "";
    let hasRtsp = monitor.dataset.hasRtsp === "1";
    const yoloEnabled = monitor.dataset.yolo === "1";
    let running = false;
    let detecting = false;
    let target = "person";
    let statusTimer = null;
    let toastTimer = null;

    function streamUrl(withDetection) {
        const params = new URLSearchParams({
            detect: withDetection ? "1" : "0",
            target,
            camera_id: activeCameraId,
            t: String(Date.now()),
        });
        return `/api/stream?${params.toString()}`;
    }

    function showToast(message, type) {
        clearTimeout(toastTimer);
        toast.textContent = message;
        toast.className = `toast ${type} show`;
        toastTimer = setTimeout(() => toast.classList.remove("show"), 3000);
    }

    function setStatus(text, type) {
        statusText.textContent = text;
        statusDot.className = `dot ${type}`;
    }

    function updateSourceInput(ip) {
        sourceInput.value = ip ? `${ip} / Channel 102` : "未配置";
    }

    function activeCamera() {
        return cameras.find((camera) => camera.id === activeCameraId) || cameras[0] || null;
    }

    function syncActiveCamera() {
        const camera = activeCamera();
        activeCameraId = camera ? camera.id : "";
        hasRtsp = Boolean(camera && camera.has_rtsp_url);
        monitor.dataset.hasRtsp = hasRtsp ? "1" : "0";
        monitor.dataset.activeCameraId = activeCameraId;
        monitor.dataset.cameraIp = camera ? camera.ip : "";
        cameraIpInput.value = camera ? camera.ip : "";
        updateSourceInput(camera ? camera.ip : "");
        if (cameraWebLink && camera && camera.camera_web_url) {
            cameraWebLink.href = camera.camera_web_url;
        }
    }

    function renderCameraList() {
        cameraList.innerHTML = "";
        if (!cameras.length) {
            const empty = document.createElement("p");
            empty.className = "empty";
            empty.textContent = "还没有监控，请先添加一个摄像头 IP。";
            cameraList.appendChild(empty);
            return;
        }

        cameras.forEach((camera) => {
            const item = document.createElement("div");
            item.className = `camera-item${camera.id === activeCameraId ? " active" : ""}`;

            const info = document.createElement("button");
            info.type = "button";
            info.className = "camera-select";
            info.innerHTML = `<strong></strong><span></span>`;
            info.querySelector("strong").textContent = camera.name || "未命名监控";
            info.querySelector("span").textContent = camera.ip || "未配置 IP";
            info.addEventListener("click", () => activateCamera(camera.id));

            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "icon-danger";
            remove.textContent = "删除";
            remove.disabled = cameras.length <= 1;
            remove.addEventListener("click", () => removeCamera(camera.id));

            item.appendChild(info);
            item.appendChild(remove);
            cameraList.appendChild(item);
        });
    }

    function refreshButtons() {
        startButton.disabled = running || !hasRtsp;
        stopButton.disabled = !running;
        detectButton.disabled = !running || !yoloEnabled;
        targetButton.disabled = !running || !yoloEnabled;
        saveIpButton.disabled = !cameraIpInput.value.trim();
        addCameraButton.disabled = !newCameraIpInput.value.trim();
        detectButton.textContent = detecting ? "关闭检测" : "开启检测";
        targetButton.textContent = target === "person" ? "切换车辆" : "切换人员";
        countLabel.textContent = target === "person" ? "当前人数" : "当前车辆数";
        detectChip.textContent = detecting ? "实时检测" : "未开启";
    }

    async function pollStatus() {
        if (!running) {
            return;
        }

        try {
            const response = await fetch("/api/status", { cache: "no-store" });
            const data = await response.json();
            const connected = Boolean(data.connected);
            setStatus(connected ? "监控已连接" : "正在重连", connected ? "active" : "idle");
            rawChip.textContent = connected ? "在线" : "连接中";
            countValue.textContent = String(data.count || 0);

            if (data.error) {
                meta.textContent = data.error;
            } else if (detecting) {
                const size = data.width && data.height ? `${data.width}x${data.height}` : "等待画面";
                const elapsed = data.elapsed_ms ? `，YOLO ${data.elapsed_ms} ms` : "";
                meta.textContent = `${data.detecting ? "正在检测" : "检测运行中"}，${size}${elapsed}`;
            } else {
                const size = data.width && data.height ? `${data.width}x${data.height}` : "等待画面";
                meta.textContent = `实时预览中，${size}`;
            }
        } catch (error) {
            setStatus("状态读取失败", "error");
            meta.textContent = error.message || "无法读取监控状态";
        } finally {
            statusTimer = setTimeout(pollStatus, 1000);
        }
    }

    function start() {
        if (!hasRtsp) {
            showToast("请先在 .env 里配置 RTSP_URL", "error");
            return;
        }
        running = true;
        rawStream.src = streamUrl(false);
        rawPlaceholder.hidden = true;
        detectPlaceholder.hidden = false;
        setStatus("正在连接监控", "idle");
        rawChip.textContent = "连接中";
        hint.textContent = "正在通过后端拉取海康 RTSP 子码流。";
        refreshButtons();
        pollStatus();
        showToast("监控预览已启动", "success");
    }

    function stop() {
        running = false;
        detecting = false;
        clearTimeout(statusTimer);
        rawStream.removeAttribute("src");
        detectStream.removeAttribute("src");
        rawPlaceholder.hidden = false;
        detectPlaceholder.hidden = false;
        setStatus(hasRtsp ? "已停止" : "未配置", hasRtsp ? "idle" : "error");
        rawChip.textContent = "待连接";
        detectChip.textContent = "未开启";
        countValue.textContent = "0";
        meta.textContent = "尚未开始实时预览";
        refreshButtons();
    }

    function toggleDetection() {
        if (!running || !yoloEnabled) {
            return;
        }
        detecting = !detecting;
        if (detecting) {
            detectStream.src = streamUrl(true);
            detectPlaceholder.hidden = true;
            meta.textContent = "YOLO 检测正在启动...";
        } else {
            detectStream.removeAttribute("src");
            detectPlaceholder.hidden = false;
            countValue.textContent = "0";
            meta.textContent = "实时检测已关闭";
        }
        refreshButtons();
    }

    function toggleTarget() {
        target = target === "person" ? "vehicle" : "person";
        countValue.textContent = "0";
        if (detecting) {
            detectStream.src = streamUrl(true);
        }
        refreshButtons();
        meta.textContent = `已切换为${target === "person" ? "人员" : "车辆"}检测`;
    }

    async function saveCameraIp() {
        const ip = cameraIpInput.value.trim();
        if (!ip) {
            showToast("请输入新的摄像头 IP", "error");
            return;
        }

        const wasRunning = running;
        if (running) {
            stop();
        }

        saveIpButton.disabled = true;
        saveIpButton.textContent = "应用中...";
        try {
            const response = await fetch("/api/camera", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ip, camera_id: activeCameraId }),
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "摄像头 IP 更新失败");
            }

            cameras = data.cameras || cameras;
            activeCameraId = data.active_camera_id || activeCameraId;
            syncActiveCamera();
            renderCameraList();

            setStatus("IP 已更新", "idle");
            hint.textContent = "已保存新的摄像头 IP，点击开始重新连接。";
            meta.textContent = wasRunning ? "连接地址已变更，请重新开始预览。" : "摄像头连接地址已更新。";
            showToast("摄像头 IP 已更新", "success");
        } catch (error) {
            setStatus("IP 更新失败", "error");
            meta.textContent = error.message || "摄像头 IP 更新失败";
            showToast(error.message || "摄像头 IP 更新失败", "error");
        } finally {
            saveIpButton.textContent = "应用 IP";
            refreshButtons();
        }
    }

    async function activateCamera(cameraId) {
        if (cameraId === activeCameraId) {
            return;
        }

        const wasRunning = running;
        if (running) {
            stop();
        }

        try {
            const response = await fetch(`/api/cameras/${encodeURIComponent(cameraId)}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ action: "activate" }),
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "切换监控失败");
            }

            cameras = data.cameras || cameras;
            activeCameraId = data.active_camera_id || cameraId;
            syncActiveCamera();
            renderCameraList();
            setStatus("已切换监控", "idle");
            meta.textContent = wasRunning ? "已切换监控，请重新开始预览。" : "当前预览监控已切换。";
            showToast("已切换当前监控", "success");
        } catch (error) {
            setStatus("切换失败", "error");
            meta.textContent = error.message || "切换监控失败";
            showToast(error.message || "切换监控失败", "error");
        } finally {
            refreshButtons();
        }
    }

    async function addCamera() {
        const ip = newCameraIpInput.value.trim();
        const name = newCameraNameInput.value.trim();
        if (!ip) {
            showToast("请输入摄像头 IP", "error");
            return;
        }

        addCameraButton.disabled = true;
        addCameraButton.textContent = "添加中...";
        try {
            const response = await fetch("/api/cameras", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ip, name }),
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "添加监控失败");
            }

            cameras = data.cameras || cameras;
            newCameraNameInput.value = "";
            newCameraIpInput.value = "";
            syncActiveCamera();
            renderCameraList();
            showToast("监控已添加", "success");
        } catch (error) {
            setStatus("添加失败", "error");
            meta.textContent = error.message || "添加监控失败";
            showToast(error.message || "添加监控失败", "error");
        } finally {
            addCameraButton.textContent = "添加监控";
            refreshButtons();
        }
    }

    async function removeCamera(cameraId) {
        if (cameras.length <= 1) {
            showToast("至少保留一个监控", "error");
            return;
        }

        const wasActive = cameraId === activeCameraId;
        if (wasActive && running) {
            stop();
        }

        try {
            const response = await fetch(`/api/cameras/${encodeURIComponent(cameraId)}`, { method: "DELETE" });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "删除监控失败");
            }

            cameras = data.cameras || cameras;
            activeCameraId = data.active_camera_id || (cameras[0] && cameras[0].id) || "";
            syncActiveCamera();
            renderCameraList();
            meta.textContent = wasActive ? "已删除当前监控，请重新开始预览。" : "监控已删除。";
            showToast("监控已删除", "success");
        } catch (error) {
            setStatus("删除失败", "error");
            meta.textContent = error.message || "删除监控失败";
            showToast(error.message || "删除监控失败", "error");
        } finally {
            refreshButtons();
        }
    }

    function init() {
        syncActiveCamera();
        renderCameraList();
        if (!hasRtsp) {
            setStatus("未配置 RTSP", "error");
            hint.textContent = "请先在 .env 里配置 RTSP_URL。";
        }
        refreshButtons();
    }

    startButton.addEventListener("click", start);
    stopButton.addEventListener("click", stop);
    detectButton.addEventListener("click", toggleDetection);
    targetButton.addEventListener("click", toggleTarget);
    saveIpButton.addEventListener("click", saveCameraIp);
    cameraIpInput.addEventListener("input", refreshButtons);
    addCameraButton.addEventListener("click", addCamera);
    newCameraIpInput.addEventListener("input", refreshButtons);
    window.addEventListener("beforeunload", stop);
    init();
})();
