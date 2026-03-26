# 实验视频智能分析系统 - 前后端实现

## 📋 项目概述

这是一个基于YOLO物体检测和AI视频分析的智能实验室视频分析系统，可以自动识别实验操作、裁剪关键片段并生成详细分析报告。

## 🏗️ 系统架构

### 后端技术栈
- **物体检测**: DAMO-YOLO (ModelScope)
- **视频处理**: OpenCV + FFmpeg
- **AI分析**: 阿里云DashScope API (Qwen3-Omni-Flash)
- **记忆存储**: Mem0 + Qdrant向量数据库
- **Web框架**: Flask + CORS

### 前端技术栈
- **纯HTML/CSS/JavaScript** (无框架依赖)
- **现代UI设计** (渐变色、卡片式布局)
- **实时进度显示** (Server-Sent Events)
- **日历视图** (历史记录查看)

## 🚀 快速开始

### 1. 安装依赖

```bash
# 安装后端依赖
cd backend
pip install -r requirements.txt

# 确保已安装主环境依赖
pip install torch opencv-python modelscope openai mem0 qdrant-client
```

### 2. 启动服务

```bash
# 启动Flask后端
python backend/app.py

# 服务将在 http://localhost:5000 启动
```

### 3. 打开前端

在浏览器中打开 `frontend/index.html` 文件，或使用简单的HTTP服务器：

```bash
# 使用Python HTTP服务器
cd frontend
python -m http.server 8080

# 访问 http://localhost:8080
```

## 📁 文件结构

```
project/
├── frontend/               # 前端文件
│   ├── index.html         # 主页面
│   ├── styles.css         # 样式文件
│   └── script.js          # 交互逻辑
│
├── backend/               # 后端API
│   ├── app.py            # Flask服务器
│   └── requirements.txt  # Python依赖
│
├── hand_v1.py            # YOLO检测脚本
├── to_mvideo.py          # 视频切片脚本
├── anl_al_twostage.py    # 两阶段AI分析
├── zongjie.py            # 总结生成
├── mem0_manager_v2.py    # 记忆管理
└── scene_prompts.json    # AI提示词配置
```

## 🎯 功能特点

### 1. 视频上传与检测
- ✅ 支持拖拽上传 MP4/AVI 格式
- ✅ YOLO实时物体检测 (bottle, cup, scissors等)
- ✅ 自动标注检测框
- ✅ 智能裁剪关键片段

### 2. AI智能分析
- ✅ **第一阶段**: 场景分类识别
- ✅ **第二阶段**: 详细内容分析
- ✅ 基于Qwen3-Omni多模态模型
- ✅ 生成结构化分析报告

### 3. 可视化展示
- ✅ 原视频 vs 检测视频对比播放
- ✅ 实时时间同步显示
- ✅ 时序检测结果时间线
- ✅ 分类结果与详细分析切换

### 4. 历史记录管理
- ✅ 日历视图查看历史
- ✅ 每日分析记录存储
- ✅ 快速加载历史结果
- ✅ 中国农历日期显示

## 🔧 API接口说明

### POST /api/analyze
上传视频并开始分析

**请求**: 
- `Content-Type: multipart/form-data`
- `video`: 视频文件

**响应**:
```json
{
  "message": "分析已启动",
  "video_path": "uploads/xxx.mp4",
  "output_dir": "outputs/20251228_120000"
}
```

### GET /api/progress
获取分析进度 (SSE流)

**响应流**:
```
data: {"progress": 50, "message": "正在分析..."}
data: {"progress": 100, "message": "完成", "results": {...}}
```

### GET /api/history
获取历史记录

### POST /api/history
保存历史记录

## 🎨 界面预览

### 主界面
- **左侧**: 视频上传、原视频/检测视频对比播放
- **右侧**: 文本总结、时序结果、完整输出

### 日历视图
- **左侧**: 月历显示，标记有数据的日期
- **右侧**: 选中日期的分析记录列表

## ⚙️ 配置选项

### 环境变量 (可选)
```bash
# YOLO检测参数
export SCORE_THRESH=0.3          # 置信度阈值
export END_GAP_SECONDS=2.0       # 检测间隔
export CROP_PADDING=20           # 裁剪边距

# API配置
export DASHSCOPE_API_KEY=your_key
```

### 自定义场景提示词
编辑 `scene_prompts.json` 文件自定义AI分析提示词

## 🔍 工作流程

1. **上传视频** → 用户通过前端上传MP4/AVI视频
2. **YOLO检测** → 检测实验室物品，标注检测框
3. **视频切片** → 根据检测间隔裁剪关键片段
4. **场景分类** → AI识别实验类型
5. **详细分析** → 对每个片段进行深度分析
6. **生成总结** → 整合所有分析生成报告
7. **结果展示** → 前端展示视频和分析结果

## 📊 数据存储

### 输出目录结构
```
outputs/20251228_120000/
├── 1.avi                          # 原视频副本
├── output_detected.mp4            # 带检测框的视频
├── detection_intervals.json       # 检测时间间隔
├── classification_results.json    # 分类结果
├── results_timeseries.json       # 时序分析结果
├── summary.txt                    # 文本总结
└── chunk/                         # 视频片段目录
    ├── chunk_00000_0.0_5.0.mp4
    ├── chunk_00000_0.0_5.0.classification.txt
    ├── chunk_00000_0.0_5.0.omni_analysis.txt
    └── ...
```

## 🐛 故障排查

### 前端无法连接后端
- 检查Flask服务是否运行在 `http://localhost:5000`
- 检查CORS配置是否正确

### YOLO检测失败
- 确认模型文件在 `./model` 目录
- 检查CUDA/GPU是否可用

### AI分析超时
- 检查DashScope API密钥是否有效
- 确认网络连接正常

## 📝 TODO

- [ ] 支持批量视频上传
- [ ] 添加用户认证系统
- [ ] 导出分析报告为PDF
- [ ] 支持实时视频流分析
- [ ] 多语言国际化支持

## 📄 许可证

MIT License

---

**开发者**: AI助手
**最后更新**: 2025-12-28






