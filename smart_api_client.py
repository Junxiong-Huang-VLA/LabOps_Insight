"""
智能防限流机制
1. 自适应延迟（检测到限流后增加延迟）
2. 指数退避重试
3. 多key轮询
4. 请求速率控制
"""
import time
from datetime import datetime, timedelta

# 豆包API配置
API_KEY = "0b23ab86-aa02-4724-ae34-4b582f2e9442"
BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"

# 使用可用的模型名称（不需要端点ID）
ENDPOINT_VISION = "doubao-seed-1-6-vision-250815"  # 视觉模型
ENDPOINT_TEXT = "doubao-seed-1-6-vision-250815"     # 文本模型（使用同一个）

class RateLimiter:
    """速率限制器"""
    def __init__(self, calls_per_minute=10):
        self.calls_per_minute = calls_per_minute
        self.call_times = []
        self.base_delay = 60.0 / calls_per_minute  # 基础延迟
        self.current_delay = self.base_delay
        self.limit_hit_count = 0
    
    def wait_if_needed(self):
        """在调用前等待（如有必要）"""
        now = datetime.now()
        
        # 清理1分钟前的记录
        self.call_times = [t for t in self.call_times if now - t < timedelta(minutes=1)]
        
        # 如果1分钟内调用次数达到限制
        if len(self.call_times) >= self.calls_per_minute:
            oldest = min(self.call_times)
            wait_time = 60 - (now - oldest).total_seconds()
            if wait_time > 0:
                print(f"      [限流保护] 等待{wait_time:.1f}秒...")
                time.sleep(wait_time + 1)
        
        # 基础延迟
        if self.current_delay > 0:
            print(f"      [延迟] {self.current_delay:.1f}秒...")
            time.sleep(self.current_delay)
        
        # 记录本次调用
        self.call_times.append(datetime.now())
    
    def on_limit_hit(self):
        """限流被触发时调用"""
        self.limit_hit_count += 1
        # 指数退避：延迟翻倍
        self.current_delay = min(120, self.current_delay * 2)
        print(f"      [限流触发{self.limit_hit_count}次] 延迟增加到{self.current_delay:.1f}秒")
        
        # 等待更长时间
        wait_time = 60 * (2 ** (self.limit_hit_count - 1))
        wait_time = min(300, wait_time)  # 最多5分钟
        print(f"      [退避等待] {wait_time}秒...")
        time.sleep(wait_time)
    
    def on_success(self):
        """成功时调用"""
        # 逐渐恢复正常延迟
        if self.limit_hit_count > 0:
            self.limit_hit_count = max(0, self.limit_hit_count - 1)
            self.current_delay = max(self.base_delay, self.current_delay * 0.8)


# 全局限流器（每个key一个）
rate_limiters = {}

def get_rate_limiter(key_index):
    """获取或创建限流器"""
    if key_index not in rate_limiters:
        rate_limiters[key_index] = RateLimiter(calls_per_minute=5)  # 每分钟最多5次
    return rate_limiters[key_index]


class SmartAPIClient:
    """智能API客户端（单key多端点）"""
    def __init__(self):
        self.api_key = API_KEY
        self.endpoints = [ENDPOINT_VISION, ENDPOINT_TEXT]
        self.current_endpoint_index = 0
        from openai import OpenAI
        self.OpenAI = OpenAI
        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://ark.cn-beijing.volces.com/api/v3",
            timeout=90.0
        )
    
    def call_with_retry(self, endpoint, messages, max_tokens=100, max_retries=3):
        """
        带重试的API调用（使用指定端点）
        """
        # 获取限流器（所有端点共享一个，因为是同一个账户）
        limiter = get_rate_limiter(0)
        
        for attempt in range(max_retries):
            # 等待（如需要）
            limiter.wait_if_needed()
            
            try:
                response = self.client.chat.completions.create(
                    model=endpoint,  # 使用端点ID作为model
                    messages=messages,
                    max_tokens=max_tokens
                )
                
                # 成功
                limiter.on_success()
                return response.choices[0].message.content
                
            except Exception as e:
                error_str = str(e)
                
                if '429' in error_str or 'SetLimitExceeded' in error_str:
                    print(f"        限流！")
                    limiter.on_limit_hit()
                    
                    if attempt < max_retries - 1:
                        print(f"        重试{attempt+2}/{max_retries}...")
                        continue
                    else:
                        raise Exception("API限流，无法完成")
                else:
                    # 其他错误
                    if attempt < max_retries - 1:
                        print(f"        错误: {error_str[:50]}，重试...")
                        time.sleep(5)
                    else:
                        raise
        
        raise Exception("API调用失败")


# 导出
def create_smart_client():
    """创建智能客户端"""
    return SmartAPIClient()


if __name__ == "__main__":
    # 测试
    client = create_smart_client()
    
    # 测试调用
    for i in range(5):
        try:
            result = client.call_with_retry(
                model="doubao-seed-1-6-vision-250815",
                messages=[{"role": "user", "content": f"测试{i+1}"}],
                max_tokens=10
            )
            print(f"调用{i+1}成功: {result}")
        except Exception as e:
            print(f"调用{i+1}失败: {e}")
