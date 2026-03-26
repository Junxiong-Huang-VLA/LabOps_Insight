# 环境说明 (tai)

## 激活环境
```bash
conda activate tai
```

## 已完成的安装
- **Conda 环境** `tai`（Python 3.10）
- **PyTorch** 2.6.0+cu124、torchvision、torchaudio（CUDA 12.4）
- **mmcv-full** 1.7.1、mmdet、以及 `requirements_pip.txt` 中除 pyaudio 外的全部 pip 依赖

## 可选：安装 pyaudio
若需要麦克风/录音（pyaudio），先安装系统库再装 Python 包：

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y libportaudio2 portaudio19-dev

# 然后
conda activate tai
pip install pyaudio==0.2.14
```

## 使用代理时安装 PyTorch
若终端里设置了 HTTP/HTTPS 代理导致连不上 PyTorch 源，可临时取消代理再安装：

```bash
env -u HTTP_PROXY -u HTTPS_PROXY -u http_proxy -u https_proxy \
  pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
```

或用当前环境 pip：
```bash
env -u HTTP_PROXY -u HTTPS_PROXY -u http_proxy -u https_proxy \
  /home/lassapplepie/anaconda3/envs/tai/bin/pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
```
