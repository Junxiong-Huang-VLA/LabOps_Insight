"""
整合系统 - 故障诊断工具
"""
import requests
import sys
from pathlib import Path

def check_backend_service():
    """检查后端服务是否运行"""
    print("="*60)
    print("  整合系统故障诊断")
    print("="*60)
    print()
    
    # 检查服务是否运行
    print("[1/4] 检查后端服务...")
    
    try:
        response = requests.get('http://localhost:5000/api/health', timeout=3)
        if response.status_code == 200:
            data = response.json()
            print(f"  ✅ 后端服务正常运行")
            print(f"  状态: {data.get('status')}")
            print(f"  MediaPipe: {'可用' if data.get('mediapipe_available') else '不可用'}")
        else:
            print(f"  ❌ 后端响应异常: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"  ❌ 后端服务未启动")
        print(f"  请运行: 启动整合系统.bat")
        return False
    except Exception as e:
        print(f"  ❌ 检查失败: {str(e)}")
        return False
    
    print()
    
    # 检查文件结构
    print("[2/4] 检查文件结构...")
    
    files_to_check = [
        'app_integrated.py',
        'integrated_pdf_generator.py',
        'templates/integrated_index.html',
        'requirements.txt'
    ]
    
    all_exist = True
    for file in files_to_check:
        file_path = Path(file)
        if file_path.exists():
            print(f"  ✅ {file}")
        else:
            print(f"  ❌ {file} 缺失")
            all_exist = False
    
    print()
    
    # 检查目录
    print("[3/4] 检查工作目录...")
    
    dirs_to_check = ['uploads', 'outputs', 'templates']
    for dir_name in dirs_to_check:
        dir_path = Path(dir_name)
        if dir_path.exists():
            print(f"  ✅ {dir_name}/")
        else:
            print(f"  ⚠️  {dir_name}/ 不存在，将自动创建")
            dir_path.mkdir(exist_ok=True)
    
    print()
    
    # 测试API
    print("[4/4] 测试API端点...")
    
    endpoints = [
        ('GET', '/api/health', '健康检查'),
    ]
    
    for method, endpoint, desc in endpoints:
        try:
            url = f'http://localhost:5000{endpoint}'
            if method == 'GET':
                response = requests.get(url, timeout=3)
            
            if response.status_code == 200:
                print(f"  ✅ {endpoint} - {desc}")
            else:
                print(f"  ❌ {endpoint} - 状态码: {response.status_code}")
        except Exception as e:
            print(f"  ❌ {endpoint} - {str(e)[:50]}")
    
    print()
    print("="*60)
    print()
    
    return True

def diagnose_upload_error():
    """诊断上传失败问题"""
    print("[诊断] 上传失败: Unexpected token '<'")
    print()
    print("这个错误通常由以下原因引起：")
    print()
    print("1️⃣  后端服务未启动")
    print("   解决：运行 启动整合系统.bat")
    print()
    print("2️⃣  使用file://打开HTML（而不是http://）")
    print("   解决：必须通过Flask服务访问")
    print("   正确：http://localhost:5000")
    print("   错误：file:///E:/zuizhongban/...")
    print()
    print("3️⃣  端口5000被占用")
    print("   解决：修改app_integrated.py中的端口")
    print()
    print("4️⃣  CORS配置问题")
    print("   解决：确认flask-cors已安装")
    print()

if __name__ == "__main__":
    # 诊断上传错误
    diagnose_upload_error()
    
    print("="*60)
    print()
    
    # 检查后端服务
    is_healthy = check_backend_service()
    
    if is_healthy:
        print("[结果] ✅ 系统正常")
        print()
        print("如果仍然出现错误，请确保：")
        print("1. 通过 http://localhost:5000 访问（不是file://）")
        print("2. 浏览器控制台（F12）查看具体错误")
        print("3. 检查浏览器是否拦截请求")
    else:
        print("[结果] ❌ 发现问题")
        print()
        print("请按照上述提示解决问题")
    
    print()
    print("="*60)
