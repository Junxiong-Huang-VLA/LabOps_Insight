"""
API 测试脚本 - 验证所有端点是否正常工作
"""
import requests
import sys
import io

# 修复 Windows 控制台编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_URL = "http://localhost:5000"

def test_api(name, url, method='GET', **kwargs):
    """测试单个 API 端点"""
    try:
        if method == 'GET':
            response = requests.get(f"{BASE_URL}{url}", timeout=5, **kwargs)
        elif method == 'POST':
            response = requests.post(f"{BASE_URL}{url}", timeout=5, **kwargs)
        
        status_icon = "[OK]" if response.status_code < 400 else "[ERROR]"
        print(f"{status_icon} [{response.status_code}] {name}: {url}")
        
        if response.status_code >= 400:
            print(f"   错误内容: {response.text[:100]}")
        elif response.headers.get('content-type', '').startswith('application/json'):
            print(f"   响应: {response.json()}")
        
        return response.status_code < 400
    
    except requests.exceptions.ConnectionError:
        print(f"[ERROR] [连接失败] {name}: 服务器未运行")
        return False
    except Exception as e:
        print(f"[ERROR] [异常] {name}: {e}")
        return False

def main():
    print("=" * 60)
    print("API 端点测试")
    print("=" * 60)
    print()
    
    # 检查服务器是否运行
    print("1. 检查服务器状态...")
    if not test_api("主页", "/"):
        print("\n[ERROR] 服务器未运行! 请先启动服务:")
        print("   cd E:\\6666\\web_app")
        print("   python app.py")
        sys.exit(1)
    
    print()
    print("2. 测试系统 API...")
    test_api("系统检查", "/api/system/check")
    
    print()
    print("3. 测试任务 API...")
    test_api("状态查询(无效ID)", "/api/status/invalid-task-id")
    test_api("视频预览(无效ID)", "/api/preview/invalid-task-id")
    test_api("视频下载(无效ID)", "/api/download/invalid-task-id")
    
    print()
    print("4. 测试上传 API (需要视频文件)...")
    print("   [WARNING] 跳过 - 需要手动测试")
    
    print()
    print("=" * 60)
    print("测试完成!")
    print("=" * 60)
    print()
    print("如果看到 404 错误,请检查:")
    print("1. app.py 是否有该路由定义")
    print("2. 服务器是否完全重启")
    print("3. URL 拼写是否正确")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n测试已取消")
