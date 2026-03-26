"""
新版视频分析流水线 - 完整版
第一部分：豆包提取关键帧 + 描述 + 图片
第二部分：视频片段分析 + Mem0整合 + 豆包总结
"""
import os
import cv2
import json
import base64
from pathlib import Path
from openai import OpenAI
from datetime import datetime

# 禁用代理
os.environ['NO_PROXY'] = '*'
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(key, None)

# 配置豆包API
client = OpenAI(
    api_key="0b23ab86-aa02-4724-ae34-4b582f2e9442",
    base_url="https://ark.cn-beijing.volces.com/api/v3",
    timeout=60.0,
    max_retries=3
)

VISION_MODEL = "doubao-seed-1-6-vision-250815"

class VideoAnalyzer:
    def __init__(self, video_path, output_dir):
        self.video_path = Path(video_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 视频信息
        cap = cv2.VideoCapture(str(video_path))
        self.fps = cap.get(cv2.CAP_PROP_FPS)
        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.duration = self.total_frames / self.fps
        self.width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        
        print(f"视频时长: {self.duration:.1f}秒 ({self.duration/60:.1f}分钟)")
        print(f"分辨率: {self.width}x{self.height}")
        print(f"帧率: {self.fps:.2f} FPS")
    
    def part1_keyframe_analysis(self):
        """
        第一部分：AI直接分析完整视频
        """
        print(f"\n{'='*60}")
        print(f"  第一部分：AI分析完整视频")
        print(f"{'='*60}\n")
        
        # Step 1: 将完整视频发送给豆包AI
        print("[1.1] 豆包AI分析完整视频（一次性理解全部内容）...")
        
        keyframe_timestamps = self._analyze_full_video_with_ai()
        
        print(f"[1.2] AI识别出 {len(keyframe_timestamps)} 个关键时刻")
        
        # Step 2: 提取关键帧图片并详细分析
        print(f"[1.3] 提取关键帧并生成详细描述...")
        
        keyframe_results = []
        for i, timestamp in enumerate(keyframe_timestamps):
            frame = self._extract_frame_at_time(timestamp)
            if frame is None:
                continue
            
            # 保存图片（高质量）
            img_path = self.output_dir / f"keyframe_{i+1:03d}_{timestamp:.1f}s.jpg"
            cv2.imwrite(str(img_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            
            # 豆包详细分析这一帧
            description = self._analyze_single_frame(frame, timestamp)
            
            keyframe_results.append({
                'number': i + 1,
                'timestamp': timestamp,
                'image_path': str(img_path.absolute()),
                'description': description
            })
            
            print(f"  [OK] 关键帧{i+1}/{len(keyframe_timestamps)}: {timestamp:.1f}s")
        
        # 保存
        with open(self.output_dir / 'part1_keyframes.json', 'w', encoding='utf-8') as f:
            json.dump(keyframe_results, f, ensure_ascii=False, indent=2)
        
        print(f"\n[完成] 第一部分：{len(keyframe_results)}个关键帧（AI完整视频分析）")
        return keyframe_results
    
    def _analyze_full_video_with_ai(self):
        """
        让豆包AI直接分析完整视频文件
        """
        import time
        
        try:
            # 读取视频文件并编码
            print("    正在编码视频...")
            
            # 对于长视频，可能需要压缩
            video_size = self.video_path.stat().st_size / (1024 * 1024)  # MB
            
            if video_size > 10:  # 如果视频大于10MB
                print(f"    视频较大({video_size:.1f}MB)，创建压缩版本...")
                compressed_path = self.output_dir / 'compressed_for_ai.mp4'
                
                try:
                    import imageio_ffmpeg
                    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
                except:
                    FFMPEG = "ffmpeg"
                
                # 压缩视频：降低分辨率和码率
                import subprocess
                cmd = [
                    FFMPEG, "-i", str(self.video_path),
                    "-vf", "scale=640:-1",  # 宽度640
                    "-b:v", "500k",  # 码率500k
                    "-an",  # 去除音频
                    "-y", str(compressed_path)
                ]
                subprocess.run(cmd, capture_output=True, timeout=120)
                
                video_to_send = compressed_path
            else:
                video_to_send = self.video_path
            
            # 编码视频为base64
            with open(video_to_send, 'rb') as f:
                video_bytes = f.read()
                video_base64 = base64.b64encode(video_bytes).decode()
            
            print(f"    视频已编码，发送给AI分析...")
            
            # 调用豆包分析完整视频
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",  # 豆包视频也用这个类型
                            "image_url": {
                                "url": f"data:video/mp4;base64,{video_base64}"
                            }
                        },
                        {
                            "type": "text",
                            "text": f"""这是一个{self.duration:.1f}秒的实验视频。

请**识别所有关键时刻**的时间点（秒），包括：
- 实验开始和结束
- 每个操作步骤的开始
- 重要动作和转换
- 物品的使用时刻

**只输出时间列表**（每行一个数字，秒）：
0.0
5.2
...
"""
                        }
                    ]
                }],
                max_tokens=1000,
                timeout=120.0
            )
            
            # 解析AI返回的时间点
            result_text = response.choices[0].message.content
            print(f"    AI返回：{result_text[:200]}...")
            
            timestamps = []
            for line in result_text.split('\n'):
                line = line.strip().replace('秒', '').replace('s', '').replace('`', '')
                if not line or line.startswith('#'):
                    continue
                try:
                    t = float(line.split()[0] if ' ' in line else line)
                    if 0 <= t <= self.duration:
                        timestamps.append(t)
                except:
                    continue
            
            timestamps = sorted(set(timestamps))
            
            if len(timestamps) >= 3:
                print(f"    [SUCCESS] AI从完整视频中识别出 {len(timestamps)} 个关键时刻")
                return timestamps
            else:
                raise Exception(f"AI识别不足: {len(timestamps)}个时刻")
                
        except Exception as e:
            print(f"    [ERROR] 完整视频分析失败: {str(e)}")
            raise Exception("豆包API不支持完整视频或分析失败")
    
    def _ai_filter_keyframes(self, candidate_timestamps):
        """
        AI筛选：从画面变化点中选出真正重要的
        """
        import time
        
        # 如果候选太多，先粗筛选（最多保留50个）
        if len(candidate_timestamps) > 50:
            # 按时间均匀采样，保留最分散的50个
            step = len(candidate_timestamps) / 50
            filtered_candidates = [candidate_timestamps[int(i * step)] for i in range(50)]
        else:
            filtered_candidates = candidate_timestamps
        
        print(f"    从{len(candidate_timestamps)}个候选中筛选...")
        
        # 抽取几个样本让AI判断
        sample_indices = [0, len(filtered_candidates)//4, len(filtered_candidates)//2, 
                         len(filtered_candidates)*3//4, -1]
        
        samples_to_check = []
        for idx in sample_indices:
            if idx < len(filtered_candidates):
                t = filtered_candidates[idx]
                frame = self._extract_frame_at_time(t)
                if frame is not None:
                    samples_to_check.append({'timestamp': t, 'frame': frame})
        
        # AI分析样本并决定筛选标准
        try:
            sample_descs = []
            for sample in samples_to_check[:5]:
                _, buffer = cv2.imencode('.jpg', sample['frame'])
                img_base64 = base64.b64encode(buffer).decode()
                
                response = client.chat.completions.create(
                    model=VISION_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                            {"type": "text", "text": f"{sample['timestamp']:.1f}秒：这是关键时刻吗？为什么？（一句话）"}
                        ]
                    }],
                    max_tokens=50
                )
                
                sample_descs.append(f"{sample['timestamp']:.1f}s: {response.choices[0].message.content}")
                time.sleep(1.5)
            
            # 让AI基于样本，从候选列表中选择
            candidates_str = ", ".join([f"{t:.1f}" for t in filtered_candidates])
            
            prompt = f"""视频时长{self.duration:.1f}秒。

以下是检测到的画面变化时刻（秒）：
{candidates_str}

样本分析：
{chr(10).join(sample_descs)}

请从上面的时刻中，**选出所有真正重要的关键时刻**（操作转换、重要步骤）。

输出格式（每行一个数字）：
3.5
12.8
..."""
            
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500
            )
            
            # 解析AI选择的时间点
            selected = []
            for line in response.choices[0].message.content.split('\n'):
                line = line.strip().replace('秒', '').replace('s', '')
                try:
                    t = float(line)
                    if t in candidate_timestamps or any(abs(t - ct) < 1.0 for ct in candidate_timestamps):
                        # 找最接近的实际时间点
                        closest = min(candidate_timestamps, key=lambda x: abs(x - t))
                        selected.append(closest)
                except:
                    continue
            
            selected = sorted(set(selected))
            
            if len(selected) >= 3:
                print(f"    AI筛选出 {len(selected)} 个关键时刻")
                return selected
            else:
                # AI筛选失败，返回所有候选（相信OpenCV）
                print(f"    AI筛选失败，使用所有{len(filtered_candidates)}个变化点")
                return filtered_candidates
                
        except Exception as e:
            print(f"    AI筛选失败: {str(e)[:60]}")
            print(f"    使用所有{len(filtered_candidates)}个画面变化点")
            return filtered_candidates
    
    def part2_segment_analysis_with_mem0(self):
        """
        第二部分：视频片段分析 + Mem0整合
        - 分段视频
        - 豆包分析每段
        - 存入Mem0
        - 豆包整合Mem0内容
        """
        print(f"\n{'='*60}")
        print(f"  第二部分：视频片段分析与整合")
        print(f"{'='*60}\n")
        
        # Step 1: 将视频分成片段（每30秒一段）
        print("[2.1] 分割视频片段...")
        segment_duration = 30  # 每段30秒
        num_segments = int(self.duration / segment_duration) + 1
        
        segments = []
        for i in range(num_segments):
            start_time = i * segment_duration
            end_time = min((i + 1) * segment_duration, self.duration)
            
            if end_time - start_time < 10:  # 跳过太短的片段
                continue
            
            segments.append({
                'segment_id': i + 1,
                'start_time': start_time,
                'end_time': end_time,
                'duration': end_time - start_time
            })
        
        print(f"  分成 {len(segments)} 个片段")
        
        # Step 2: 豆包分析每个片段
        print("[2.2] 分析每个视频片段...")
        
        segment_analyses = []
        mem0_memories = []
        
        for segment in segments:
            # 提取该片段的中间帧
            mid_time = (segment['start_time'] + segment['end_time']) / 2
            frame = self._extract_frame_at_time(mid_time)
            
            if frame is None:
                continue
            
            # 豆包分析
            analysis = self._analyze_segment(frame, segment)
            
            segment_analyses.append({
                'segment_id': segment['segment_id'],
                'time_range': f"{segment['start_time']:.1f}s - {segment['end_time']:.1f}s",
                'analysis': analysis
            })
            
            # 存入Mem0
            mem0_memory = self._store_to_mem0(segment['segment_id'], analysis)
            mem0_memories.append(mem0_memory)
            
            print(f"  [OK] 片段{segment['segment_id']}: {segment['start_time']:.1f}s-{segment['end_time']:.1f}s")
        
        # Step 3: 从Mem0检索并用豆包整合
        print("[2.3] 整合所有片段分析...")
        
        integrated_summary = self._integrate_with_mem0_and_ai(mem0_memories, segment_analyses)
        
        # 保存第二部分结果
        with open(self.output_dir / 'part2_segments.json', 'w', encoding='utf-8') as f:
            json.dump(segment_analyses, f, ensure_ascii=False, indent=2)
        
        with open(self.output_dir / 'part2_integrated.txt', 'w', encoding='utf-8') as f:
            f.write(integrated_summary)
        
        print(f"\n[完成] 第二部分：{len(segments)}个片段整合")
        return segment_analyses, integrated_summary
    
    def _sample_frames_for_ai(self, num_samples=20):
        """采样帧供豆包分析决策"""
        print(f"  采样{num_samples}个时间点供AI分析...")
        cap = cv2.VideoCapture(str(self.video_path))
        interval = max(1, self.total_frames // num_samples)
        
        frames = []
        for i in range(0, self.total_frames, interval):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ret, frame = cap.read()
            if ret:
                timestamp = i / self.fps
                frames.append({
                    'timestamp': timestamp,
                    'frame': frame
                })
                if len(frames) >= num_samples:
                    break
        
        cap.release()
        print(f"  采样完成：{len(frames)}个点")
        return frames
    
    def _ask_ai_for_keyframes(self, sample_frames):
        """
        真正让豆包AI决定哪些是关键时刻
        发送采样帧，让AI判断重要时刻
        """
        print(f"  让豆包AI分析{len(sample_frames)}个采样帧，识别关键时刻...")
        
        # 构建提示词
        frame_info = "\n".join([
            f"- {frame['timestamp']:.1f}秒"
            for frame in sample_frames
        ])
        
        prompt = f"""我给你看一个实验视频的{len(sample_frames)}个采样时间点：

{frame_info}

视频总时长：{self.duration:.1f}秒

请分析这个实验视频，**识别出10-20个最重要的关键时刻**。

关键时刻的标准：
1. 实验操作的开始/结束
2. 关键步骤的转换点
3. 重要物品的使用
4. 明显的动作变化

请**只输出时间点列表**，格式：
```
0.0
15.5
32.8
...
```

每行一个时间（秒），按时间顺序。
"""
        
        try:
            # 先分析几个关键采样帧让AI理解内容
            sample_descriptions = []
            for i in [0, len(sample_frames)//3, len(sample_frames)*2//3, -1]:
                frame_data = sample_frames[i]
                _, buffer = cv2.imencode('.jpg', frame_data['frame'])
                img_base64 = base64.b64encode(buffer).decode()
                
                response = client.chat.completions.create(
                    model=VISION_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                            {"type": "text", "text": f"这是{frame_data['timestamp']:.1f}秒的画面，简要描述场景。"}
                        ]
                    }],
                    max_tokens=100
                )
                
                sample_descriptions.append({
                    'timestamp': frame_data['timestamp'],
                    'description': response.choices[0].message.content
                })
            
            # 现在让AI根据这些描述决定关键帧
            desc_text = "\n\n".join([
                f"{d['timestamp']:.1f}秒: {d['description']}"
                for d in sample_descriptions
            ])
            
            final_prompt = f"""基于以下实验视频的采样分析：

{desc_text}

视频总时长：{self.duration:.1f}秒

请识别10-20个关键时刻的时间点。标准：操作转换点、重要步骤。

**只输出时间列表**（每行一个数字，单位秒）："""
            
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[
                    {"role": "user", "content": final_prompt}
                ],
                max_tokens=200
            )
            
            # 解析时间点
            result_text = response.choices[0].message.content
            timestamps = []
            
            for line in result_text.split('\n'):
                line = line.strip().replace('```', '').replace('秒', '').replace('s', '')
                try:
                    t = float(line)
                    if 0 <= t <= self.duration:
                        timestamps.append(t)
                except:
                    continue
            
            if len(timestamps) < 5:
                # AI识别失败，使用智能默认策略
                print("  AI识别不足，使用智能策略...")
                num_keyframes = max(10, min(30, int(self.duration / 30)))
                interval = self.duration / num_keyframes
                timestamps = [i * interval for i in range(num_keyframes)]
            
            timestamps.sort()
            print(f"  [OK] 识别出 {len(timestamps)} 个关键时刻")
            return timestamps[:30]  # 最多30个
            
        except Exception as e:
            print(f"  AI决策失败: {e}，使用默认策略")
            # 降级：智能计算
            num_keyframes = max(10, min(30, int(self.duration / 30)))
            interval = self.duration / num_keyframes
            return [i * interval for i in range(num_keyframes)]
    
    def _extract_frame_at_time(self, timestamp):
        """提取指定时间的帧"""
        cap = cv2.VideoCapture(str(self.video_path))
        frame_id = int(timestamp * self.fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_id)
        ret, frame = cap.read()
        cap.release()
        return frame if ret else None
    
    def _analyze_single_frame(self, frame, timestamp):
        """豆包分析单个帧（带重试和延迟）"""
        import time
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                _, buffer = cv2.imencode('.jpg', frame)
                img_base64 = base64.b64encode(buffer).decode()
                
                response = client.chat.completions.create(
                    model=VISION_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                            {"type": "text", "text": f"这是{timestamp:.1f}秒的关键时刻，请描述：1.操作内容 2.使用物品 3.操作特点（100字内）"}
                        ]
                    }],
                    max_tokens=200
                )
                
                # 添加延迟，避免API限流
                time.sleep(2)
                
                return response.choices[0].message.content
                
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"    重试{attempt+1}/{max_retries}...")
                    time.sleep(3)
                else:
                    return f"分析失败（已重试{max_retries}次）: {str(e)[:50]}"
    
    def _analyze_segment(self, frame, segment):
        """豆包分析视频片段"""
        try:
            _, buffer = cv2.imencode('.jpg', frame)
            img_base64 = base64.b64encode(buffer).decode()
            
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                        {"type": "text", "text": f"这是视频{segment['start_time']:.1f}s-{segment['end_time']:.1f}s这个时间段的代表画面，请概括这段时间内的实验操作。"}
                    ]
                }],
                max_tokens=200
            )
            
            return response.choices[0].message.content
        except Exception as e:
            return f"分析失败: {str(e)[:100]}"
    
    def _store_to_mem0(self, segment_id, analysis):
        """存储到Mem0记忆模型"""
        try:
            from mem0 import Memory
            
            # 初始化Mem0
            config = {
                "vector_store": {
                    "provider": "qdrant",
                    "config": {
                        "collection_name": "video_analysis",
                        "host": "localhost",
                        "port": 6333,
                    }
                }
            }
            
            m = Memory.from_config(config)
            
            # 添加记忆
            result = m.add(analysis, user_id=f"segment_{segment_id}")
            
            return {
                'segment_id': segment_id,
                'memory_id': result.get('id', ''),
                'analysis': analysis
            }
        except Exception as e:
            print(f"  [Mem0警告] 存储失败: {e}，使用普通存储")
            return {
                'segment_id': segment_id,
                'memory_id': f'local_{segment_id}',
                'analysis': analysis
            }
    
    def _integrate_with_mem0_and_ai(self, mem0_memories, segment_analyses):
        """
        从Mem0检索所有记忆，用豆包整合
        """
        print("[2.4] 豆包整合所有片段分析...")
        
        # 整合所有分析内容
        all_analyses = "\n\n".join([
            f"**片段{seg['segment_id']} ({seg['time_range']}):**\n{seg['analysis']}"
            for seg in segment_analyses
        ])
        
        # 用豆包整合
        try:
            prompt = f"""请基于以下视频各个时间段的分析，生成一份完整的实验操作综合报告：

{all_analyses}

请按以下结构生成：
1. 实验整体概述
2. 完整操作流程
3. 关键步骤说明
4. 使用的仪器和物品汇总
5. 操作规范性评价
6. 总结与建议
"""
            
            response = client.chat.completions.create(
                model=VISION_MODEL,  # 使用同一个模型
                messages=[
                    {"role": "system", "content": "你是专业的实验分析专家。"},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1500
            )
            
            integrated = response.choices[0].message.content
            print("  [OK] 整合完成")
            return integrated
            
        except Exception as e:
            print(f"  [ERROR] 整合失败: {e}")
            return all_analyses  # 返回原始内容
    
    def generate_two_part_pdf(self, keyframe_results, segment_analyses, integrated_summary):
        """生成两部分PDF"""
        print(f"\n[PDF] 生成两部分PDF报告...")
        
        # 调用PDF生成
        from generate_two_part_pdf import generate_pdf
        pdf_path = generate_pdf(
            self.output_dir,
            keyframe_results,
            segment_analyses,
            integrated_summary
        )
        
        return pdf_path
    
    def run(self):
        """运行完整流程"""
        print(f"\n{'='*60}")
        print(f"  实验视频智能分析系统")
        print(f"  视频：{self.video_path.name}")
        print(f"{'='*60}\n")
        
        # 第一部分：关键帧分析
        keyframe_results = self.part1_keyframe_analysis()
        
        # 第二部分：片段分析 + Mem0整合
        segment_analyses, integrated_summary = self.part2_segment_analysis_with_mem0()
        
        # 生成PDF
        pdf_path = self.generate_two_part_pdf(keyframe_results, segment_analyses, integrated_summary)
        
        print(f"\n{'='*60}")
        print(f"  分析完成！")
        print(f"  PDF报告：{pdf_path}")
        print(f"{'='*60}\n")
        
        return pdf_path

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python final_pipeline.py <video_path> [output_dir]")
        video = "1.avi"
        output = f"outputs/final_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    else:
        video = sys.argv[1]
        output = sys.argv[2] if len(sys.argv) > 2 else f"outputs/final_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    analyzer = VideoAnalyzer(video, output)
    analyzer.run()
