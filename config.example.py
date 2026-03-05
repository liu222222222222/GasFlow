"""
配置文件模板
使用方法：
1. 复制此文件为 config.local.py
2. 根据实际情况修改配置参数
3. config.local.py 不会被 git 跟踪，可以安全存放敏感信息
"""

import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Config:
    # ========== 路径配置 ==========
    UPLOAD_DIR   = os.path.join(BASE_DIR, 'uploads')
    LOG_DIR      = os.path.join(BASE_DIR, 'logs')
    MODEL_PATH   = os.path.join(BASE_DIR, 'yolov8m_best.pt')

    # ========== 识别阈值 ==========
    CONF_THRESHOLD = 0.1  # 置信度阈值
    IOU_THRESHOLD  = 0.5  # IOU阈值

    # ========== 图片压缩 ==========
    MAX_IMG_EDGE   = 1280  # 最大边长
    JPEG_QUALITY   = 80    # JPEG质量

    # ========== 远程接口配置 ==========
    # 远程客户信息接口地址
    REMOTE_URL = os.getenv("REMOTE_URL", "")
    # 远程接口密钥
    REMOTE_KEY = os.getenv("REMOTE_KEY", "")

    # ========== 默认账号密码 ==========
    # 注意：生产环境请修改默认密码！
    DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")
    DEFAULT_MASTER_PASSWORD = os.getenv("DEFAULT_MASTER_PASSWORD", "master123")

    # ========== 安全配置 ==========
    # 验证码过期时间（分钟）
    CAPTCHA_EXPIRE_MINUTES = 5

    # ========== 其他配置 ==========
    # 超时时间（秒）
    DB_TIMEOUT = 10
    REQUEST_TIMEOUT = 10