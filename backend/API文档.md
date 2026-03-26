# 🔌 后端API完整文档

## 📋 API列表总览

所有API的Base URL: `http://localhost:5000`

| 方法 | 路径 | 功能 | 前端调用 |
|------|------|------|----------|
| POST | `/api/analyze` | 上传视频并开始分析 | ✅ |
| GET | `/api/progress` | 实时进度推送（SSE） | ✅ |
| GET | `/api/video/<path>` | 获取视频文件 | ✅ |
| GET | `/api/history` | 获取历史记录 | ✅ |
| POST | `/api/history` | 保存历史记录 | ✅ |
| GET | `/api/health` | 健康检查 | ✅ |
| GET | `/api/diagnostics/<id>` | 获取指定诊断结果 | ✅ |
| GET | `/api/diagnostics/list` | 列出所有诊断记录 | ✅ |

---

## 📝 详细API说明

### 1. **POST /api/analyze**
上传视频并启动分析流程

**请求**
```http
POST /api/analyze
Content-Type: multipart/form-data

Body:
  video: <File> (MP4 or AVI格式)
```

**响应**
```json
{
  "message": "分析已启动",
  "video_path": "uploads/20251228_120000_video.mp4",
  "output_dir": "outputs/20251228_120000"
}
```

**错误响应**
```json
{
  "error": "没有上传文件" | "文件名为空" | "不支持的文件格式"
}
```

**前端调用**
```javascript
const formData = new FormData();
formData.append('video', file);

const response = await fetch('http://localhost:5000/api/analyze', {
    method: 'POST',
    body: formData
});
```

---

### 2. **GET /api/progress**
Server-Sent Events（SSE）流式推送分析进度

**请求**
```http
GET /api/progress
```

**响应流**
```
data: {"progress": 10, "message": "正在进行YOLO物体检测...", "timestamp": "2025-12-28T12:00:00"}

data: {"progress": 40, "message": "YOLO检测完成", "timestamp": "2025-12-28T12:00:15"}

data: {"progress": 100, "message": "分析完成", "timestamp": "2025-12-28T12:01:00", "results": {...}}
```

**进度阶段**
- 10%: YOLO检测开始
- 40%: YOLO检测完成
- 50%: 视频切片完成
- 70%: 场景分类完成
- 85%: 详细分析完成
- 95%: 总结生成完成
- 100%: 全部完成

**前端调用**
```javascript
const eventSource = new EventSource('http://localhost:5000/api/progress');

eventSource.onmessage = function(event) {
    const data = JSON.parse(event.data);
    updateProgress(data.progress, data.message);
    
    if (data.progress === 100) {
        eventSource.close();
        displayResults(data.results);
    }
};
```

---

### 3. **GET /api/video/<path>**
提供视频文件下载/流式播放

**请求**
```http
GET /api/video/outputs/20251228_120000/output_detected.mp4
```

**响应**
```
Content-Type: video/mp4
Binary video data
```

**前端调用**
```html
<video controls>
    <source src="http://localhost:5000/api/video/outputs/20251228_120000/output_detected.mp4" type="video/mp4">
</video>
```

---

### 4. **GET /api/history**
获取所有历史记录

**请求**
```http
GET /api/history
```

**响应**
```json
{
  "2025-12-28": [
    {
      "time": "12:00:00",
      "type": "化学实验",
      "summary": "滴定实验操作",
      "full_data": {...}
    }
  ],
  "2025-12-27": [...]
}
```

**前端调用**
```javascript
const response = await fetch('http://localhost:5000/api/history');
const historyData = await response.json();
```

---

### 5. **POST /api/history**
保存历史记录

**请求**
```http
POST /api/history
Content-Type: application/json

Body:
{
  "date": "2025-12-28",
  "data": [
    {
      "time": "12:00:00",
      "type": "化学实验",
      "summary": "滴定实验操作"
    }
  ]
}
```

**响应**
```json
{
  "message": "保存成功"
}
```

**前端调用**
```javascript
await fetch('http://localhost:5000/api/history', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ date: dateStr, data: historyData[dateStr] })
});
```

---

### 6. **GET /api/health**
健康检查接口

**请求**
```http
GET /api/health
```

**响应**
```json
{
  "status": "ok",
  "timestamp": "2025-12-28T12:00:00.000000"
}
```

**前端调用**
```javascript
const response = await fetch('http://localhost:5000/api/health');
const health = await response.json();
```

---

### 7. **GET /api/diagnostics/<id>** ✨ 新增
获取指定诊断的完整结果

**请求**
```http
GET /api/diagnostics/1
```

**响应**
```json
{
  "detection": [
    {
      "start_sec": 5.2,
      "end_sec": 15.8,
      "bbox_union": [100, 200, 300, 400],
      "detected_items": ["bottle", "cup"]
    }
  ],
  "classification": {
    "scene_type": "化学实验",
    "confidence": 0.95,
    "features": ["滴定管", "烧杯"],
    "summary": "正在进行滴定实验"
  },
  "timeseries": {
    "chunks": [...]
  },
  "summary": "核心事件概述: ...",
  "videos": {
    "original": "/api/video/outputs/20251228_120000/1.avi",
    "detected": "/api/video/outputs/20251228_120000/output_detected.mp4"
  }
}
```

**错误响应**
```json
{
  "error": "诊断结果不存在"
}
```

**前端调用**
```javascript
const response = await fetch(`http://localhost:5000/api/diagnostics/${diagId}`);
const diagnostic = await response.json();
```

---

### 8. **GET /api/diagnostics/list** ✨ 新增
列出所有诊断记录

**请求**
```http
GET /api/diagnostics/list
```

**响应**
```json
[
  {
    "id": 1,
    "timestamp": "20251228_120000",
    "path": "outputs/20251228_120000",
    "type": "化学实验",
    "summary": "滴定实验操作"
  },
  {
    "id": 2,
    "timestamp": "20251227_150000",
    "path": "outputs/20251227_150000",
    "type": "物理实验",
    "summary": "力学实验操作"
  }
]
```

**前端调用**
```javascript
const response = await fetch('http://localhost:5000/api/diagnostics/list');
const diagnostics = await response.json();
```

---

## 🔄 完整工作流程

```mermaid
sequenceDiagram
    participant 前端
    participant 后端
    participant YOLO
    participant AI分析
    participant 文件系统

    前端->>后端: POST /api/analyze (上传视频)
    后端->>文件系统: 保存视频文件
    后端->>前端: 返回任务信息
    
    前端->>后端: GET /api/progress (SSE连接)
    
    后端->>YOLO: 运行物体检测
    YOLO->>后端: 返回检测结果
    后端->>前端: 推送进度 40%
    
    后端->>文件系统: 视频切片
    后端->>前端: 推送进度 50%
    
    后端->>AI分析: 场景分类
    AI分析->>后端: 返回分类结果
    后端->>前端: 推送进度 70%
    
    后端->>AI分析: 详细分析
    AI分析->>后端: 返回分析结果
    后端->>前端: 推送进度 85%
    
    后端->>AI分析: 生成总结
    AI分析->>后端: 返回总结
    后端->>前端: 推送进度 100% + 完整结果
    
    前端->>后端: GET /api/video/* (获取视频)
    后端->>前端: 返回视频流
    
    前端->>后端: POST /api/history (保存历史)
    后端->>文件系统: 写入history.json
```

---

## 📊 数据结构说明

### **检测结果 (detection_intervals.json)**
```json
[
  {
    "start_sec": 5.2,
    "end_sec": 15.8,
    "bbox_union": [x1, y1, x2, y2],
    "detected_items": ["bottle", "cup"]
  }
]
```

### **分类结果 (classification_results.json)**
```json
{
  "scene_type": "化学实验",
  "confidence": 0.95,
  "features": ["滴定管", "烧杯", "试剂瓶"],
  "summary": "正在进行酸碱滴定实验",
  "description": "详细描述..."
}
```

### **时序结果 (results_timeseries.json)**
```json
{
  "chunks": [
    {
      "chunk_id": 0,
      "time_range": "0.0-5.0",
      "actions": ["准备试剂", "摆放仪器"],
      "objects": ["bottle", "cup"],
      "analysis": "详细分析文本..."
    }
  ]
}
```

---

## ⚠️ 错误处理

### **通用错误格式**
```json
{
  "error": "错误描述信息"
}
```

### **常见错误码**
- `400 Bad Request`: 请求参数错误
- `404 Not Found`: 资源不存在
- `500 Internal Server Error`: 服务器内部错误

---

## 🔧 配置说明

### **环境变量**
```python
UPLOAD_FOLDER = 'uploads'        # 上传目录
OUTPUT_FOLDER = 'outputs'        # 输出目录
ALLOWED_EXTENSIONS = {'mp4', 'avi'}  # 允许的文件格式
```

### **端口配置**
```python
host='0.0.0.0'  # 监听所有网卡
port=5000       # 端口号
debug=True      # 调试模式
threaded=True   # 多线程支持
```

---

## ✅ 前后端对应关系总结

| 前端功能 | 后端API | 状态 |
|---------|---------|------|
| 视频上传 | POST /api/analyze | ✅ 已实现 |
| 实时进度 | GET /api/progress | ✅ 已实现 |
| 视频播放 | GET /api/video/* | ✅ 已实现 |
| 历史记录查看 | GET /api/history | ✅ 已实现 |
| 历史记录保存 | POST /api/history | ✅ 已实现 |
| 诊断切换 | GET /api/diagnostics/<id> | ✅ 已实现 |
| 诊断列表 | GET /api/diagnostics/list | ✅ 已实现 |
| 系统状态 | GET /api/health | ✅ 已实现 |

---

## 🎉 结论

✅ **所有前端功能的后端API都已完整实现！**

### **主要功能**
1. ✅ 视频上传和分析
2. ✅ 实时进度推送
3. ✅ 视频文件服务
4. ✅ 历史记录管理
5. ✅ 诊断结果切换
6. ✅ 健康检查

### **新增功能**
- ✨ 诊断列表查询
- ✨ 单个诊断详情
- ✨ 自动加载历史诊断

**文档更新时间**: 2025-12-28






