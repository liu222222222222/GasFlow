import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Config:
    # 路径
    UPLOAD_DIR   = os.path.join(BASE_DIR, 'uploads')
    LOG_DIR      = os.path.join(BASE_DIR, 'logs')
    MODEL_PATH   = os.path.join(BASE_DIR, 'yolov8m_best.pt')

    # 识别阈值
    CONF_THRESHOLD = 0.1
    IOU_THRESHOLD  = 0.5

    # 图片压缩
    MAX_IMG_EDGE   = 1280
    JPEG_QUALITY   = 80