"""
Integrated System - Diagnostic Tool
"""
import requests
import sys
from pathlib import Path

print("="*60)
print("  Integrated System Diagnostic Tool")
print("="*60)
print()

# Check if backend is running
print("[1/3] Checking Backend Service...")
print()

try:
    response = requests.get('http://localhost:5000/api/health', timeout=3)
    if response.status_code == 200:
        data = response.json()
        print(f"  OK - Backend is running")
        print(f"  Status: {data.get('status')}")
        print(f"  MediaPipe: {'Available' if data.get('mediapipe_available') else 'Not Available'}")
        backend_ok = True
    else:
        print(f"  ERROR - Unexpected status code: {response.status_code}")
        backend_ok = False
except requests.exceptions.ConnectionError:
    print(f"  ERROR - Backend service is NOT running!")
    print(f"  Solution: Run '启动整合系统.bat'")
    backend_ok = False
except Exception as e:
    print(f"  ERROR - {str(e)}")
    backend_ok = False

print()
print("="*60)
print()

# Diagnose the upload error
print("[2/3] Diagnosing Upload Error...")
print()
print("Error: 'Unexpected token '<', \"<!doctype \"... is not valid JSON'")
print()
print("This error means:")
print("  - Frontend expected JSON response")
print("  - But received HTML page instead")
print()
print("Common causes:")
print()
print("1. Backend service NOT started")
print("   Solution: Run 启动整合系统.bat")
print()
print("2. Opening HTML with file:// (not http://)")
print("   WRONG: file:///E:/zuizhongban/integrated_system/...")
print("   RIGHT: http://localhost:5000")
print()
print("3. Port 5000 is occupied by another service")
print("   Solution: Change port in app_integrated.py")
print()

print("="*60)
print()

# Give solution
print("[3/3] Solution")
print()

if not backend_ok:
    print("STEP 1: Start the backend service")
    print("  cd E:\\zuizhongban\\integrated_system")
    print("  启动整合系统.bat")
    print()
    print("STEP 2: Open browser and visit")
    print("  http://localhost:5000")
    print()
    print("  DO NOT open the HTML file directly!")
    print("  DO NOT use file:// protocol!")
else:
    print("Backend is OK!")
    print()
    print("Make sure you:")
    print("  1. Visit http://localhost:5000 (not file://)")
    print("  2. Check browser console (F12) for errors")
    print("  3. Clear browser cache if needed")

print()
print("="*60)
