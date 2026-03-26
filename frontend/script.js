// ==================== 全局变量 ====================
let uploadedFile = null;
let currentMonth = new Date();
let selectedDate = new Date();
let historyData = {};

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', function() {
    initializeEventListeners();
    loadHistoryData();
    loadDiagnosticsList();  // 加载诊断列表
    generateCalendar();
});

function initializeEventListeners() {
    // 文件上传
    const uploadInput = document.getElementById('video-upload');
    const uploadArea = document.getElementById('upload-area');
    const analyzeBtn = document.getElementById('analyze-btn');
    
    uploadInput.addEventListener('change', handleFileSelect);
    
    // 拖拽上传
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.style.background = '#f0f0f0';
        uploadArea.style.borderColor = '#667eea';
        console.log('拖拽悬停...');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.style.background = 'white';
        uploadArea.style.borderColor = '#667eea';
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.style.background = 'white';
        uploadArea.style.borderColor = '#667eea';
        console.log('文件拖放事件触发');
        
        const files = e.dataTransfer.files;
        console.log('拖放的文件数量:', files.length);
        
        if (files.length > 0) {
            console.log('处理第一个文件:', files[0].name);
            handleFile(files[0]);
        } else {
            console.warn('没有拖放任何文件');
        }
    });
    
    // 分析按钮
    analyzeBtn.addEventListener('click', startAnalysis);
    
    // 诊断按钮切换
    document.querySelectorAll('.diag-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            document.querySelectorAll('.diag-btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            
            const diagId = parseInt(this.dataset.diag);
            loadDiagnostic(diagId);
        });
    });
    
    // 总结标签切换
    document.querySelectorAll('.summary-tab').forEach(tab => {
        tab.addEventListener('click', function() {
            document.querySelectorAll('.summary-tab').forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            const contentType = this.dataset.content;
            updateSummaryContent(contentType);
        });
    });
}

// ==================== 文件处理 ====================
function handleFileSelect(e) {
    const file = e.target.files[0];
    handleFile(file);
}

function handleFile(file) {
    if (!file) {
        console.log('没有选择文件');
        return;
    }
    
    console.log('文件信息:', {
        name: file.name,
        type: file.type,
        size: file.size
    });
    
    // AVI文件的MIME类型可能为空或不同，所以通过文件扩展名判断
    const fileName = file.name.toLowerCase();
    const validExtensions = ['.mp4', '.avi', '.mov'];
    const isValidFile = validExtensions.some(ext => fileName.endsWith(ext));
    
    if (!isValidFile) {
        alert('请上传 MP4 或 AVI 格式的视频文件');
        console.error('不支持的文件类型:', file.type, file.name);
        return;
    }
    
    uploadedFile = file;
    document.getElementById('analyze-btn').disabled = false;
    
    // 预览原视频
    const originalVideo = document.getElementById('original-video');
    originalVideo.src = URL.createObjectURL(file);
    
    // 更新上传区域文本
    const uploadLabel = document.querySelector('.upload-label p');
    if (uploadLabel) {
        uploadLabel.textContent = `已选择: ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
        uploadLabel.style.color = '#4caf50';
    }
    
    console.log('文件已加载，可以开始分析');
}

// ==================== 视频分析 ====================
async function startAnalysis() {
    if (!uploadedFile) {
        alert('请先上传视频文件');
        return;
    }
    
    const progressSection = document.getElementById('progress-section');
    const uploadArea = document.getElementById('upload-area');
    const analyzeBtn = document.getElementById('analyze-btn');
    
    // 显示进度条
    progressSection.style.display = 'block';
    uploadArea.style.display = 'none';
    analyzeBtn.disabled = true;
    
    try {
        // 创建FormData
        const formData = new FormData();
        formData.append('video', uploadedFile);
        
        // 上传并分析
        updateProgress(10, '正在上传视频...');
        
        const response = await fetch('http://localhost:5000/api/analyze', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error('分析失败');
        }
        
        // 使用EventSource接收进度更新
        const eventSource = new EventSource('http://localhost:5000/api/progress');
        
        eventSource.onmessage = function(event) {
            const data = JSON.parse(event.data);
            console.log('[PROGRESS]', data);
            updateProgress(data.progress, data.message);
            
            if (data.progress === 100 && data.results) {
                eventSource.close();
                console.log('[COMPLETE] Analysis finished, displaying results');
                displayResults(data.results);
            } else if (data.progress === -1 && data.message !== 'waiting') {
                // 错误
                eventSource.close();
                alert('分析失败: ' + data.message);
                resetUploadArea();
            }
        };
        
        eventSource.onerror = function() {
            eventSource.close();
            throw new Error('进度监听失败');
        };
        
    } catch (error) {
        console.error('分析失败:', error);
        alert('视频分析失败，请重试');
        resetUploadArea();
    }
}

function updateProgress(percent, message) {
    const progressFill = document.getElementById('progress-fill');
    const progressText = document.getElementById('progress-text');
    
    progressFill.style.width = percent + '%';
    progressText.textContent = message;
}

function displayResults(results) {
    console.log('[DISPLAY] Showing results:', results);
    
    // 显示检测视频
    const detectionVideo = document.getElementById('detection-video');
    if (results.detection_video_url) {
        detectionVideo.src = 'http://localhost:5000' + results.detection_video_url;
        console.log('[DISPLAY] Detection video URL:', detectionVideo.src);
    }
    
    // 显示原视频
    const originalVideo = document.getElementById('original-video');
    if (results.original_video_url) {
        originalVideo.src = 'http://localhost:5000' + results.original_video_url;
    } else if (uploadedFile) {
        // 如果没有返回原视频URL，使用上传的文件
        originalVideo.src = URL.createObjectURL(uploadedFile);
    }
    
    // 显示分类结果
    if (results.classification) {
        displayClassification(results.classification);
    }
    
    // 显示时序结果
    if (results.timeline) {
        displayTimeline(results.timeline);
    }
    
    // 隐藏进度，显示上传区域
    setTimeout(() => {
        resetUploadArea();
        alert('分析完成！请查看结果');
    }, 1000);
}

function displayClassification(classification) {
    const summaryContent = document.getElementById('summary-content');
    summaryContent.innerHTML = `
        <p><strong>实验类型：</strong>${classification.scene_type || '未知'}</p>
        <p><strong>置信度：</strong>${classification.confidence || 'N/A'}</p>
        <p><strong>关键特征：</strong></p>
        <p>${classification.features ? classification.features.join('、') : '无'}</p>
        <p><strong>详细描述：</strong></p>
        <p>${classification.description || '暂无详细描述'}</p>
    `;
}

function displayTimeline(timeline) {
    const timelineOutput = document.getElementById('timeline-output');
    let output = '时序检测结果：\n\n';
    
    if (timeline.intervals && timeline.intervals.length > 0) {
        timeline.intervals.forEach((interval, index) => {
            output += `[${index + 1}] ${formatTime(interval.start_time)} - ${formatTime(interval.end_time)}\n`;
            output += `    检测物品: ${interval.detected_items ? interval.detected_items.join(', ') : '无'}\n`;
            if (interval.action) {
                output += `    动作描述: ${interval.action}\n`;
            }
            output += '\n';
        });
    } else {
        output += '暂无检测结果\n';
    }
    
    timelineOutput.value = output;
}

function formatTime(seconds) {
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

function resetUploadArea() {
    document.getElementById('progress-section').style.display = 'none';
    document.getElementById('upload-area').style.display = 'block';
    document.getElementById('analyze-btn').disabled = false;
    document.querySelector('.upload-label p').textContent = '点击上传或拖拽视频文件';
}

// ==================== 日历功能 ====================
function showCalendar() {
    document.getElementById('calendar-modal').style.display = 'block';
    generateCalendar();
}

function closeCalendar() {
    document.getElementById('calendar-modal').style.display = 'none';
}

function generateCalendar() {
    const year = currentMonth.getFullYear();
    const month = currentMonth.getMonth();
    
    // 更新年月选择器
    document.getElementById('year-select').innerHTML = 
        `<option value="${year}">${year}年${month + 1}月</option>`;
    
    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    
    const calendarDays = document.getElementById('calendar-days');
    calendarDays.innerHTML = '';
    
    // 空白天数
    const startDay = firstDay === 0 ? 6 : firstDay - 1;
    for (let i = 0; i < startDay; i++) {
        calendarDays.appendChild(document.createElement('div'));
    }
    
    // 日期
    const today = new Date();
    for (let day = 1; day <= daysInMonth; day++) {
        const dayElement = document.createElement('div');
        dayElement.className = 'calendar-day';
        
        const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
        
        // 检查是否有数据
        if (historyData[dateStr]) {
            dayElement.classList.add('has-data');
        }
        
        // 检查是否是今天
        if (today.getFullYear() === year && 
            today.getMonth() === month && 
            today.getDate() === day) {
            dayElement.classList.add('today');
        }
        
        dayElement.innerHTML = `
            <div class="day-number">${day}</div>
            <div class="day-label">${getChineseDay(day)}</div>
        `;
        
        dayElement.addEventListener('click', function(e) {
            e.stopPropagation();
            selectDate(dateStr, dayElement);
        });
        calendarDays.appendChild(dayElement);
    }
}

function updateCalendar() {
    generateCalendar();
}

function getChineseDay(day) {
    const chineseDays = ['初一', '初二', '初三', '初四', '初五', '初六', '初七', '初八', '初九', '初十',
                         '十一', '十二', '十三', '十四', '十五', '十六', '十七', '十八', '十九', '二十',
                         '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八', '廿九', '三十'];
    return chineseDays[day - 1] || '';
}

function selectDate(dateStr, dayElement) {
    selectedDate = new Date(dateStr);
    
    // 高亮选中日期
    document.querySelectorAll('.calendar-day').forEach(day => {
        day.classList.remove('selected');
    });
    if (dayElement) {
        dayElement.classList.add('selected');
    }
    
    // 显示该日期的数据
    displayDailySummary(dateStr);
}

function displayDailySummary(dateStr) {
    const summaryTable = document.querySelector('.summary-table');
    const data = historyData[dateStr];
    
    if (!data || data.length === 0) {
        summaryTable.innerHTML = `
            <div class="summary-row">
                <div class="cell cell-time" colspan="3">该日期暂无记录</div>
            </div>
        `;
        return;
    }
    
    summaryTable.innerHTML = data.map((item, index) => `
        <div class="summary-row" onclick="loadHistoryItem('${dateStr}', ${index})" style="cursor: pointer;">
            <div class="cell cell-time">${item.time || '呼吸'}</div>
            <div class="cell cell-category">${item.type || '实验类别'}</div>
            <div class="cell cell-summary">${item.summary || '一句总结'}</div>
        </div>
    `).join('');
}

function prevMonth() {
    currentMonth.setMonth(currentMonth.getMonth() - 1);
    generateCalendar();
}

function nextMonth() {
    currentMonth.setMonth(currentMonth.getMonth() + 1);
    generateCalendar();
}

// ==================== 诊断管理 ====================
async function loadDiagnostic(diagId) {
    """加载指定诊断的结果"""
    try {
        const response = await fetch(`http://localhost:5000/api/diagnostics/${diagId}`);
        if (!response.ok) {
            throw new Error('加载诊断失败');
        }
        
        const data = await response.json();
        
        // 更新视频
        if (data.videos) {
            document.getElementById('original-video').src = `http://localhost:5000${data.videos.original}`;
            document.getElementById('detection-video').src = `http://localhost:5000${data.videos.detected}`;
        }
        
        // 更新分类结果
        if (data.classification) {
            displayClassification(data.classification);
        }
        
        // 更新时序结果
        if (data.detection) {
            displayTimeline({ intervals: data.detection });
        }
        
        // 更新总结
        if (data.summary) {
            document.getElementById('timeline-output').value += '\n\n=== 总结 ===\n' + data.summary;
        }
        
    } catch (error) {
        console.error('加载诊断失败:', error);
        alert('加载诊断失败，该诊断可能不存在');
    }
}

async function loadDiagnosticsList() {
    """加载诊断列表"""
    try {
        const response = await fetch('http://localhost:5000/api/diagnostics/list');
        const diagnostics = await response.json();
        
        // 更新诊断按钮数量
        const topButtons = document.querySelector('.top-buttons');
        const viewAllBtn = topButtons.querySelector('.view-all-btn');
        
        // 清除现有按钮
        topButtons.querySelectorAll('.diag-btn').forEach(btn => btn.remove());
        
        // 添加新按钮（最多显示前5个）
        diagnostics.slice(0, 5).forEach((diag, index) => {
            const btn = document.createElement('button');
            btn.className = 'diag-btn' + (index === 0 ? ' active' : '');
            btn.dataset.diag = diag.id;
            btn.textContent = `诊断${diag.id}`;
            btn.addEventListener('click', function() {
                document.querySelectorAll('.diag-btn').forEach(b => b.classList.remove('active'));
                this.classList.add('active');
                loadDiagnostic(diag.id);
            });
            topButtons.insertBefore(btn, viewAllBtn);
        });
        
        // 如果有诊断，自动加载第一个
        if (diagnostics.length > 0) {
            loadDiagnostic(diagnostics[0].id);
        }
        
    } catch (error) {
        console.error('加载诊断列表失败:', error);
    }
}

// ==================== 历史记录 ====================
async function loadHistoryData() {
    try {
        const response = await fetch('http://localhost:5000/api/history');
        historyData = await response.json();
    } catch (error) {
        console.error('加载历史数据失败:', error);
    }
}

function saveToHistory(results) {
    const dateStr = new Date().toISOString().split('T')[0];
    const timeStr = new Date().toTimeString().split(' ')[0];
    
    if (!historyData[dateStr]) {
        historyData[dateStr] = [];
    }
    
    historyData[dateStr].push({
        time: timeStr,
        type: results.classification.scene_type,
        summary: results.summary_oneline,
        full_data: results
    });
    
    // 保存到服务器
    fetch('http://localhost:5000/api/history', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: dateStr, data: historyData[dateStr] })
    });
}

async function loadHistoryItem(dateStr, index) {
    const item = historyData[dateStr][index];
    displayResults(item.full_data);
    closeCalendar();
}

// ==================== 工具函数 ====================
function copyOutput() {
    const output = document.getElementById('full-output');
    output.select();
    document.execCommand('copy');
    alert('已复制到剪贴板');
}

function updateSummaryContent(contentType) {
    // 根据不同标签显示不同内容
    const summaryContent = document.getElementById('summary-content');
    // 实现内容切换逻辑
}

// 视频时间同步
document.getElementById('original-video')?.addEventListener('timeupdate', function() {
    document.getElementById('original-time').textContent = formatTime(this.currentTime);
});

document.getElementById('detection-video')?.addEventListener('timeupdate', function() {
    document.getElementById('detection-time').textContent = formatTime(this.currentTime);
});

