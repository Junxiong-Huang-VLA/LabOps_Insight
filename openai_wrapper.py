"""
OpenAI客户端包装器
解决volcengine_ark包中proxies参数的兼容性问题
"""
import os
from openai import OpenAI


def get_doubao_client():
    """
    获取豆包AI客户端
    使用包装方式避免proxies参数问题
    """
    # 清除代理设置
    for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(key, None)
    
    # 从环境变量读取API密钥
    api_key = os.getenv('DOUBAO_API_KEY') or os.getenv('ARK_API_KEY')
    
    if not api_key:
        raise ValueError(
            "未找到豆包API密钥！\n"
            "请设置环境变量 DOUBAO_API_KEY 或 ARK_API_KEY\n"
            "或在代码中直接配置 api_key"
        )
    
    # 创建OpenAI客户端（兼容豆包）
    client = OpenAI(
        api_key=api_key,
        base_url="https://ark.cn-beijing.volces.com/api/v3"
    )
    
    return client


def test_connection():
    """测试豆包API连接"""
    try:
        client = get_doubao_client()
        
        # 简单测试
        response = client.chat.completions.create(
            model="doubao-seed-1-6-vision-250815",
            messages=[
                {"role": "user", "content": "你好"}
            ]
        )
        
        print("✅ 豆包API连接成功！")
        print(f"响应: {response.choices[0].message.content}")
        return True
        
    except ValueError as e:
        print(f"❌ 配置错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("测试豆包API连接...")
    test_connection()
