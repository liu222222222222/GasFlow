# app.py - 燃气表抄表完整后端（含 orgid 隐藏字段）
import os
import uuid
import datetime
import sqlite3
import logging
import base64
import requests
from flask import Flask, request, jsonify, send_from_directory, send_file
from PIL import Image, ImageOps
from io import BytesIO
import pandas as pd
import cv2
from gas_meter_detector import GasMeterDetector
from datetime import datetime, timedelta
import random
import hashlib

CAPTCHA = {}   # {token: {'ans': str, 'exp': datetime}}

# ---------- 基础配置 ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
LOG_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs('data', exist_ok=True)

logging.basicConfig(
    filename=os.path.join(LOG_DIR, 'app.log'),
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder='static', static_url_path='/')
detector = GasMeterDetector()
detector.load_model('yolov8m_best.pt')

# ---------- 数据库初始化 ----------
def init_db():
    # 1. 创建组织机构表（orgs）
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS orgs(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                orgid TEXT UNIQUE NOT NULL,
                org_name TEXT NOT NULL,
                short_name TEXT NOT NULL,
                parent_orgid TEXT,
                org_type TEXT,
                shared_orgids TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # 创建backups表
        conn.execute('''
            CREATE TABLE IF NOT EXISTS backups(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_type TEXT NOT NULL,
                backup_time TIMESTAMP NOT NULL,
                operator TEXT NOT NULL,
                backup_file TEXT,
                backup_size INTEGER,
                backup_count INTEGER,
                file_count INTEGER,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
    
    # 2. 创建readings表
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        # 兼容旧库，先尝试加字段
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN orgid TEXT')
        except sqlite3.OperationalError:
            pass
        # 新增字段：防盗卡
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN defendcard_one TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN defendcard_two TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN fdk_photo1 TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN fdk_photo2 TEXT')
        except sqlite3.OperationalError:
            pass
        # 新增字段：表具信息
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN meter_brand TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN meter_style TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN manufacture_date TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN meter_direction TEXT')
        except sqlite3.OperationalError:
            pass
        # 新增字段：质检
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN quality_check_no TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE readings ADD COLUMN quality_check_photo TEXT')
        except sqlite3.OperationalError:
            pass
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS readings(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cust_code   TEXT,
                cust_name   TEXT,
                meter_no    TEXT,
                address     TEXT,
                base_reading REAL,
                reading     REAL,
                lat         TEXT,
                lng         TEXT,
                shot_time   TEXT,
                operator    TEXT,
                photo       TEXT,
                note        TEXT,
                orgid       TEXT,
                defendcard_one TEXT,
                defendcard_two TEXT,
                fdk_photo1 TEXT,
                fdk_photo2 TEXT,
                meter_brand TEXT,
                meter_style TEXT,
                manufacture_date TEXT,
                meter_direction TEXT,
                quality_check_no TEXT,
                quality_check_photo TEXT
            )
        ''')
    
    # 3. 创建operators表
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        # 兼容旧库，尝试添加新字段
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN orgid TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN admin_role TEXT DEFAULT "operator"')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN status INTEGER DEFAULT 1')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN created_by TEXT')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('ALTER TABLE operators ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP')
        except sqlite3.OperationalError:
            pass
        
        # 新建表结构
        conn.execute('''
            CREATE TABLE IF NOT EXISTS operators_new(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE,
                name TEXT,
                pwd TEXT,
                orgid TEXT,
                admin_role TEXT DEFAULT 'operator',
                status INTEGER DEFAULT 1,
                created_by TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute('INSERT OR IGNORE INTO operators_new(code,name,pwd) VALUES("admin","管理员","admin123")')
    
    # 4. 创建索引优化查询性能
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        # readings表索引
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_orgid ON readings(orgid)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_operator ON readings(operator)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_shot_time ON readings(shot_time)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_meter_no ON readings(meter_no)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_cust_code ON readings(cust_code)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_orgid_shot ON readings(orgid, shot_time)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_readings_orgid_operator_shot ON readings(orgid, operator, shot_time)')
        except sqlite3.OperationalError:
            pass
        # backups表索引
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_backups_type ON backups(backup_type)')
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute('CREATE INDEX IF NOT EXISTS idx_backups_time ON backups(backup_time)')
        except sqlite3.OperationalError:
            pass

init_db()

# ---------- 初始化组织机构数据 ----------
def init_orgs():
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        # 检查是否已有数据
        count = conn.execute('SELECT COUNT(*) FROM orgs').fetchone()[0]
        if count > 0:
            logger.info("组织机构数据已存在，跳过初始化")
            return
        
        # 插入示例组织机构数据
        # 用户可以通过 init_data.py 脚本导入自己的组织机构数据
        orgs_data = [
            ('1001', '示例燃气集团有限公司', '集团', None, '总公司'),
            ('100101', '示例燃气股份有限公司第一分公司', '一分公司', '1001', '分公司'),
            ('100102', '示例燃气股份有限公司第二分公司', '二分公司', '1001', '分公司'),
            ('100201', '示例燃气服务公司', '服务公司', None, '子公司'),
        ]
        
        for orgid, org_name, short_name, parent_orgid, org_type in orgs_data:
            conn.execute('''
                INSERT OR IGNORE INTO orgs(orgid, org_name, short_name, parent_orgid, org_type)
                VALUES(?, ?, ?, ?, ?)
            ''', (orgid, org_name, short_name, parent_orgid, org_type))
        
        # 设置共享组织（数据共享规则）- 示例配置
        conn.execute('UPDATE orgs SET shared_orgids = \'["1001","100101","100102"]\' WHERE orgid = "1001"')
        conn.execute('UPDATE orgs SET shared_orgids = \'["1001","100101","100102"]\' WHERE orgid = "100101"')
        conn.execute('UPDATE orgs SET shared_orgids = \'["1001","100101","100102"]\' WHERE orgid = "100102"')
        
        conn.commit()
        logger.info("组织机构数据初始化完成，共插入 %d 条记录", len(orgs_data))
        logger.info("提示：可以使用 init_data.py 脚本导入您自己的组织机构数据")

# 启动时初始化组织机构数据
init_orgs()

# ---------- 初始化集团超级管理员 ----------
def init_master_admin():
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        # 1. 创建master账号（集团超级管理员）
        conn.execute('''
            INSERT OR IGNORE INTO operators(code, name, pwd, orgid, admin_role, created_by)
            VALUES("master", "集团超级管理员", "master123", "1001", "master", "system")
        ''')
        
        # 2. 将原有的admin账号改为admin（分公司管理员）
        conn.execute('UPDATE operators SET admin_role = "admin" WHERE code = "admin"')
        
        conn.commit()
        logger.info("集团超级管理员账号初始化完成")

# 启动时初始化集团超级管理员
init_master_admin()

# ---------- 权限控制函数 ----------
def get_allowed_orgids(user_orgid, admin_role):
    """
    获取用户可查看的组织机构ID列表
    - master: 查看所有
    - admin: 查看本公司+分公司（根据共享规则）
    - operator: 只能看自己的记录（通过operator字段过滤）
    """
    # 集团超级管理员 - 查看所有
    if admin_role == 'master':
        return ['*']
    
    # 公司管理员 - 查看本公司+分公司（根据共享规则）
    if admin_role == 'admin':
        # 获取该公司的共享组织
        with sqlite3.connect('data/readings.db', timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute('SELECT shared_orgids FROM orgs WHERE orgid=?', (user_orgid,)).fetchone()
            if row and row['shared_orgids']:
                import json
                return json.loads(row['shared_orgids'])
            else:
                return [user_orgid]
    
    # 普通操作员 - 只能看自己的记录（通过operator字段过滤）
    return [user_orgid]

def get_org_and_children(orgid):
    """
    获取指定公司及其所有下级公司的orgid列表
    用于数据看板按公司层级汇总数据
    """
    orgids = []
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        # 递归获取所有下级公司
        def collect_children(parent_id):
            orgids.append(parent_id)
            # 查找所有直接下级公司
            children = conn.execute('SELECT orgid FROM orgs WHERE parent_orgid=?', (parent_id,)).fetchall()
            for child in children:
                collect_children(child['orgid'])
        
        collect_children(orgid)
    
    return orgids

def can_manage_operators(admin_role, target_orgid, creator_orgid):
    """
    判断管理员是否有权限创建/管理目标公司的操作员
    - master: 可以管理所有
    - admin: 只能管理本公司+分公司的操作员
    - operator: 无管理权限
    """
    logger.info(f"can_manage_operators - admin_role={admin_role}, target_orgid={target_orgid}, creator_orgid={creator_orgid}")
    
    # 集团超级管理员 - 可以管理所有
    if admin_role == 'master':
        logger.info("can_manage_operators - master, return True")
        return True
    
    # 公司管理员 - 只能管理本公司+分公司的操作员
    if admin_role == 'admin':
        # 获取该公司的共享组织
        with sqlite3.connect('data/readings.db', timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute('SELECT shared_orgids FROM orgs WHERE orgid=?', (creator_orgid,)).fetchone()
            logger.info(f"can_manage_operators - shared_orgids={row['shared_orgids'] if row else None}")
            if row and row['shared_orgids']:
                import json
                allowed = json.loads(row['shared_orgids'])
                result = target_orgid in allowed
                logger.info(f"can_manage_operators - allowed={allowed}, target_orgid={target_orgid}, result={result}")
                return result
            else:
                result = target_orgid == creator_orgid
                logger.info(f"can_manage_operators - no shared_orgids, target_orgid==creator_orgid: {result}")
                return result
    
    # 普通操作员 - 无管理权限
    logger.info("can_manage_operators - operator, return False")
    return False

def get_org_short_name(orgid):
    """
    获取公司简称
    """
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT short_name FROM orgs WHERE orgid=?', (orgid,)).fetchone()
        return row['short_name'] if row else orgid

# ---------- 工具 ----------
ALLOWED_EXT = {'png', 'jpg', 'jpeg'}
def allowed(filename): return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXT

# ---------- 远程客户信息 ----------
# 请通过环境变量配置远程接口地址和密钥
# 或者创建 config.local.py 文件（参考 config.example.py）
REMOTE_URL = os.getenv("REMOTE_URL", "")
REMOTE_KEY = os.getenv("REMOTE_KEY", "")

def fetch_remote(cust_code, meter_no):
    try:
        params = {"getuserinfo":1,"key":REMOTE_KEY}
        if cust_code: params["usercode"] = cust_code
        if meter_no:  params["meternumber"] = meter_no
        logger.info(f"【远程接口】请求参数: {params}")
        r = requests.get(REMOTE_URL, params=params, timeout=10)
        logger.info(f"【远程接口】响应状态: {r.status_code}")
        logger.info(f"【远程接口】响应内容: {r.text[:500]}")
        d = r.json()
        logger.info(f"【远程接口】解析JSON: success={d.get('success')}")
        if d.get("success"):
            attr = d["attributes"]
            logger.info(f"【远程接口】attributes: {attr}")
            return {
                "cust_code": attr.get("userinfocode"),
                "name": attr.get("username"),
                "meter_no": attr.get("meternumber"),
                "address": attr.get("address"),
                "base_reading": float(attr.get("meterbase",0)),
                "orgid": attr.get("orgid") or None,
                # 新增字段：防盗卡
                "defendcard_one": attr.get("f_defendcard_one") or "",
                "defendcard_two": attr.get("f_defendcard_two") or "",
                # 新增字段：表具信息
                "meter_brand": attr.get("f_meter_brand") or "",
                "meter_style": attr.get("f_meter_style") or "",
                # 新增字段：生产日期
                "manufacture_date": attr.get("f_manufacture_date") or "",
            }
        else:
            logger.warning(f"【远程接口】返回success=false: {d}")
    except Exception as e:
        logger.exception("远程接口异常")
    return None
# ----------验证码 ----------
@app.route('/api/captcha')
def api_captcha():
    a, b = random.randint(1, 9), random.randint(1, 9)
    ans = str(a + b)
    token =token = hashlib.md5(f"{ans}{datetime.now().timestamp()}".encode()).hexdigest()
    CAPTCHA[token] = {'ans': ans, 'exp': datetime.now() + timedelta(minutes=5)}
    return jsonify(token=token, question=f"{a} + {b} = ?")

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    token = data.get('token')
    u_ans = data.get('captcha', '').strip()
    code = data.get('code', '')
    pwd = data.get('pwd', '')
    
    logger.info(f"登录尝试: code={code}, token={token}, captcha={u_ans}")

    # 验证码校验
    if not token:
        logger.warning("验证码token为空")
        return jsonify(status='fail', msg='验证码错误: token为空')
    if token not in CAPTCHA:
        logger.warning(f"验证码token无效: {token}, 当前CAPTCHA keys: {list(CAPTCHA.keys())}")
        return jsonify(status='fail', msg='验证码错误: token无效')
    if datetime.now() > CAPTCHA[token]['exp']:
        logger.warning(f"验证码已过期: {CAPTCHA[token]['exp']}")
        return jsonify(status='fail', msg='验证码错误: 已过期')
    if u_ans != CAPTCHA[token]['ans']:
        logger.warning(f"验证码错误: 输入={u_ans}, 正确={CAPTCHA[token]['ans']}")
        return jsonify(status='fail', msg='验证码错误: 答案错误')

    # 清理已用验证码
    CAPTCHA.pop(token, None)

    # 原账号密码校验
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        # 使用ATTACH DATABASE连接readings.db
        conn.execute('ATTACH DATABASE ? AS rdb', ('data/readings.db',))
        row = conn.execute('''
            SELECT o.*, org.short_name, org.org_name
            FROM operators o
            LEFT JOIN rdb.orgs org ON o.orgid = org.orgid
            WHERE (o.code=? OR o.name=?) AND o.pwd=?
        ''', (code, code, pwd)).fetchone()
        conn.execute('DETACH DATABASE rdb')
        
        if not row:
            logger.warning(f"账号密码错误: code={code}")
            return jsonify(status='fail', msg='账号或密码错误')
        
        logger.info(f"登录成功: code={row['code']}, name={row['name']}")
        return jsonify({
            'status': 'ok',
            'code': row['code'],
            'name': row['name'],
            'orgid': row['orgid'] or '',
            'org_name': row['org_name'] or '',
            'short_name': row['short_name'] or '',
            'admin_role': row['admin_role'] or 'operator',
            'user_status': row['status'] or 1
        })

# ---------- 重复检查 ----------
@app.route('/api/app/duplicate', methods=['POST'])
def api_duplicate():
    """
    只要 readings 里存在该户号/表号即视为重复
    返回：{duplicate: true/false, last_record: {cust_name, reading, shot_time, operator}}
    """
    meter_no = request.json.get('meter_no', '').strip()
    cust_code = request.json.get('cust_code', '').strip()
    kw = meter_no or cust_code
    if not kw:
        return jsonify(duplicate=False)

    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('''
            SELECT cust_name, reading, shot_time, operator
            FROM readings
            WHERE meter_no=? OR cust_code=?
            ORDER BY shot_time DESC
            LIMIT 1
        ''', (kw, kw)).fetchone()

    if row:
        return jsonify(duplicate=True, last_record=dict(row))
    return jsonify(duplicate=False)

# ---------- 识别核心 ----------
@app.route('/api/app/scan', methods=['POST'])
def api_scan():
    try:
        file = request.files.get('file')
        if not file: return jsonify(status='ok', reading=0, scan_meter_no='', img_b64='')
        img = Image.open(file.stream)
        img = ImageOps.exif_transpose(img)
        img.thumbnail((400,400), Image.LANCZOS)
        fpath = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}.jpg")
        img.save(fpath, 'JPEG', quality=85)
        data = detector.extract_data_for_excel(fpath)
        reading = float(data.get('meter_reading','0'))
        scan_meter_no = data.get('barcode_data','')
        ok, buf = cv2.imencode('.jpg', detector.process_single_image_for_annotation(fpath))
        img_b64 = base64.b64encode(buf).decode() if ok else ''
        return jsonify(status='ok', reading=reading, scan_meter_no=scan_meter_no, img_b64=img_b64)
    except Exception as e:
        logger.exception('scan error')
        return jsonify(status='error', msg=str(e))

# ---------- 保存接口（含净化文件名 + orgid） ----------
@app.route('/api/app/save', methods=['POST'])
def api_app_save():
    import re
    try:
        start_t = datetime.now()
        logger.info("【SAVE】开始保存 %s", start_t.strftime('%Y-%m-%d %H:%M:%S'))

        # 1. 取参数
        cust_code = request.form.get('cust_code', '').strip()
        meter_no  = request.form.get('meter_no', '').strip()
        reading   = float(request.form.get('reading', 0))
        lat       = request.form.get('lat')
        lng       = request.form.get('lng')
        operator  = request.form.get('operator', '')
        note      = request.form.get('note', '')
        # 新增字段：防盗卡
        defendcard_one = request.form.get('defendcard_one', '').strip()
        defendcard_two = request.form.get('defendcard_two', '').strip()
        # 新增字段：表具信息
        meter_brand = request.form.get('meter_brand', '').strip()
        meter_style = request.form.get('meter_style', '').strip()
        manufacture_date = request.form.get('manufacture_date', '').strip()
        # 新增字段：表向方向
        meter_direction = request.form.get('meter_direction', '').strip()
        # 新增字段：质检
        quality_check_no = request.form.get('quality_check_no', '').strip()
        logger.info("【SAVE】参数: cust=%s, meter=%s, read=%.2f, lat=%s, lng=%s, op=%s",
                    cust_code, meter_no, reading, lat, lng, operator)

        # 2. 强制定位
        if not lat or not lng:
            logger.warning("【SAVE】定位缺失")
            return jsonify(msg='必须定位'), 400

        # 3. 远程客户
        logger.info("【SAVE】拉远程客户: cust=%s, meter=%s", cust_code, meter_no)
        info = fetch_remote(cust_code, meter_no)
        if not info:
            logger.warning("【SAVE】远程客户失败")
            return jsonify(msg='远程客户信息获取失败'), 400
        logger.info("【SAVE】远程返回: %s", info)

        # 4. 保存图片（前端已压缩，直接保存）
        fname = ''
        file = request.files.get('file')
        if file and file.filename:
            # 前端已压缩，直接保存
            file_size = file.content_length or 0
            logger.info("【SAVE】保存表照片: 文件名=%s, 大小=%.2f MB", file.filename, file_size / 1024 / 1024)
            
            # 净化文件名
            safe_meter = re.sub(r'[<>:\\"/\\|?*]', 'X', info.get('meter_no') or uuid.uuid4().hex)
            fname = f"{safe_meter}-{datetime.now().strftime('%Y%m%d')}.jpg"
            fpath = os.path.join(UPLOAD_DIR, fname)
            file.save(fpath)
            logger.info("【SAVE】表照片已保存: %s", fname)
        else:
            logger.info("【SAVE】无图片上传")

        # 4.5 处理防盗卡照片（前端已压缩，直接保存）
        fdk_photo1_name = ''
        fdk_photo2_name = ''
        fdk_dir = os.path.join(BASE_DIR, 'uploadFDK')
        os.makedirs(fdk_dir, exist_ok=True)
        
        fdk_file1 = request.files.get('fdk_photo1')
        if fdk_file1 and fdk_file1.filename:
            safe_dc1 = re.sub(r'[<>:\\"/\\|?*]', 'X', defendcard_one or uuid.uuid4().hex)
            fdk_photo1_name = f"{safe_meter}-{safe_dc1}-{datetime.now().strftime('%Y%m%d')}.jpg"
            fdk_photo1_path = os.path.join(fdk_dir, fdk_photo1_name)
            fdk_file1.save(fdk_photo1_path)
            logger.info("【SAVE】防盗卡1照片已保存: %s", fdk_photo1_name)
        
        fdk_file2 = request.files.get('fdk_photo2')
        if fdk_file2 and fdk_file2.filename:
            safe_dc2 = re.sub(r'[<>:\\"/\\|?*]', 'X', defendcard_two or uuid.uuid4().hex)
            fdk_photo2_name = f"{safe_meter}-{safe_dc2}-{datetime.now().strftime('%Y%m%d')}.jpg"
            fdk_photo2_path = os.path.join(fdk_dir, fdk_photo2_name)
            fdk_file2.save(fdk_photo2_path)
            logger.info("【SAVE】防盗卡2照片已保存: %s", fdk_photo2_name)
        
        # 4.6 处理质检照片（前端已压缩，直接保存）
        quality_check_photo_name = ''
        zjzp_dir = os.path.join(BASE_DIR, 'uploadZJZP')
        os.makedirs(zjzp_dir, exist_ok=True)
        
        zjzp_file = request.files.get('quality_check_photo')
        if zjzp_file and zjzp_file.filename:
            safe_zj = re.sub(r'[<>:\\"/\\|?*]', 'X', quality_check_no or uuid.uuid4().hex)
            quality_check_photo_name = f"{safe_meter}-{safe_zj}-{datetime.now().strftime('%Y%m%d')}.jpg"
            zjzp_path = os.path.join(zjzp_dir, quality_check_photo_name)
            zjzp_file.save(zjzp_path)
            logger.info("【SAVE】质检照片已保存: %s", quality_check_photo_name)

        # 5. 存库（含 orgid + 11个新字段）
        logger.info("【SAVE】存库: photo=%s", fname)
        with sqlite3.connect('data/readings.db', timeout=10) as conn:
            conn.execute('''
                INSERT INTO readings(cust_code,cust_name,meter_no,address,base_reading,reading,
                                     lat,lng,shot_time,operator,photo,note,orgid,
                                     defendcard_one,defendcard_two,fdk_photo1,fdk_photo2,
                                     meter_brand,meter_style,manufacture_date,meter_direction,
                                     quality_check_no,quality_check_photo)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''', (info['cust_code'], info['name'], info['meter_no'], info['address'],
                  info['base_reading'], reading, lat, lng,
                  datetime.now().strftime('%Y-%m-%d %H:%M'), operator, fname, note,
                  info.get('orgid'),
                  defendcard_one, defendcard_two,
                  fdk_photo1_name, fdk_photo2_name,
                  info.get('meter_brand', ''), info.get('meter_style', ''),
                  manufacture_date, meter_direction,
                  quality_check_no, quality_check_photo_name))
            conn.commit()
        end_t = datetime.now()
        logger.info("【SAVE】完成，耗时 %.2f 秒", (end_t - start_t).total_seconds())
        return jsonify(msg='保存成功')

    except Exception as e:
        logger.exception("【SAVE】异常")
        return jsonify(msg=str(e)), 500

# ---------- 查询/列表 ----------
@app.route('/api/app/cust')
def api_cust():
    kw = request.args.get('kw', '')
    info = fetch_remote(kw, '') or fetch_remote('', kw)
    return jsonify(info or {"msg":"未找到"})

@app.route('/api/app/today')
def api_today():
    operator = request.args.get('operator','')
    admin_role = request.args.get('admin_role', 'operator')
    user_orgid = request.args.get('user_orgid', '')
    today = datetime.now().strftime('%Y-%m-%d')
    
    logger.info(f"【TODAY】查询: operator={operator}, admin_role={admin_role}, user_orgid={user_orgid}")
    
    # 今日完成页面：始终只显示当前登录用户自己完成的任务
    # 不管角色是master、admin还是operator，都只查自己的记录
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        # 只根据operator字段过滤，显示当前登录用户自己的记录
        rows = conn.execute('''
            SELECT id,cust_code,cust_name,meter_no,address,reading,shot_time,photo,note,orgid,
                   defendcard_one,defendcard_two,fdk_photo1,fdk_photo2,
                   meter_brand,meter_style,manufacture_date,meter_direction,
                   quality_check_no,quality_check_photo
            FROM readings
            WHERE operator LIKE ? AND shot_time LIKE ?
            ORDER BY shot_time DESC
        ''', (operator, today+'%')).fetchall()
    
    logger.info(f"【TODAY】返回记录数: {len(rows)}")
    return jsonify([dict(r) for r in rows])

@app.route('/api/app/detail')
def api_detail():
    id = request.args.get('id')
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT * FROM readings WHERE id=?', (id,)).fetchone()
    return jsonify(dict(row))

@app.route('/api/app/update', methods=['POST'])
def api_update():
    try:
        data = request.get_json(force=True)
        with sqlite3.connect('data/readings.db', timeout=10) as conn:
            conn.execute('UPDATE readings SET reading=?, note=?, shot_time=? WHERE id=?',
                         (data['reading'], data.get('note',''), datetime.now().strftime('%Y-%m-%d %H:%M'), data['id']))
            conn.commit()
        return jsonify(msg='success')
    except Exception as e:
        logger.exception('update error')
        return jsonify(msg=str(e))

@app.route('/api/app/delete', methods=['POST'])
def api_delete():
    try:
        id = request.json['id']
        with sqlite3.connect('data/readings.db', timeout=10) as conn:
            conn.execute('DELETE FROM readings WHERE id=?', (id,))
            conn.commit()
        return jsonify(msg='success')
    except Exception as e:
        return jsonify(msg=str(e)), 500

@app.route('/api/app/query')
def api_query():
    kw = request.args.get('kw','')
    admin_role = request.args.get('admin_role', 'operator')
    user_orgid = request.args.get('user_orgid', '')
    
    # 获取允许查看的组织机构列表
    allowed_orgids = get_allowed_orgids(user_orgid, admin_role)
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        if '*' in allowed_orgids:
            # 查看所有数据
            rows = conn.execute('''
                SELECT * FROM readings
                WHERE cust_code LIKE ? OR meter_no LIKE ? OR cust_name LIKE ?
                ORDER BY shot_time DESC LIMIT 50
            ''', (f'%{kw}%', f'%{kw}%', f'%{kw}%')).fetchall()
        else:
            # 只能查看指定组织机构的数据
            placeholders = ','.join(['?' for _ in allowed_orgids])
            rows = conn.execute(f'''
                SELECT * FROM readings
                WHERE (cust_code LIKE ? OR meter_no LIKE ? OR cust_name LIKE ?)
                  AND orgid IN ({placeholders})
                ORDER BY shot_time DESC LIMIT 50
            ''', [f'%{kw}%', f'%{kw}%', f'%{kw}%'] + allowed_orgids).fetchall()
    
    return jsonify([dict(r) for r in rows])

# ---------- 操作员管理 ----------
@app.route('/api/app/operators', methods=['GET'])
def api_ops_get():
    operator_code = request.args.get('operator_code', '')
    admin_role = request.args.get('admin_role', 'operator')
    operator_orgid = request.args.get('operator_orgid', '')
    
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('ATTACH DATABASE ? AS rdb', ('data/readings.db',))
        
        if admin_role in ['master', 'admin']:
            # 管理员 - 查看所有操作员（带组织信息）
            if admin_role == 'master':
                # 集团超级管理员 - 查看所有
                rows = conn.execute('''
                    SELECT o.*, org.short_name, org.org_name
                    FROM operators o
                    LEFT JOIN rdb.orgs org ON o.orgid = org.orgid
                    ORDER BY org.short_name, o.code
                ''').fetchall()
            else:
                # 公司管理员 - 只查看本公司+分公司的操作员
                allowed = get_allowed_orgids(operator_orgid, admin_role)
                placeholders = ','.join(['?' for _ in allowed])
                rows = conn.execute(f'''
                    SELECT o.*, org.short_name, org.org_name
                    FROM operators o
                    LEFT JOIN rdb.orgs org ON o.orgid = org.orgid
                    WHERE o.orgid IN ({placeholders})
                    ORDER BY org.short_name, o.code
                ''', allowed).fetchall()
        else:
            # 普通操作员 - 只能看到自己
            rows = conn.execute('''
                SELECT o.*, org.short_name, org.org_name
                FROM operators o
                LEFT JOIN rdb.orgs org ON o.orgid = org.orgid
                WHERE o.code = ?
            ''', (operator_code,)).fetchone()
            conn.execute('DETACH DATABASE rdb')
            return jsonify([dict(rows)] if rows else [])
        
        conn.execute('DETACH DATABASE rdb')
    
    return jsonify([dict(r) for r in rows])

@app.route('/api/app/operators', methods=['POST'])
def api_ops_post():
    data = request.json
    creator_orgid = data.get('creator_orgid', '')
    creator_role = data.get('creator_admin_role', 'operator')
    target_orgid = data.get('orgid', '')
    
    logger.info(f"api_ops_post - POST data: {data}")
    
    # 权限检查：只有管理员可以创建操作员
    if creator_role == 'operator':
        logger.info("api_ops_post - creator_role is operator, return 403")
        return jsonify(msg='无权限创建操作员'), 403
    
    # 权限检查：公司管理员只能创建本公司+分公司的操作员
    if not can_manage_operators(creator_role, target_orgid, creator_orgid):
        logger.info(f"api_ops_post - can_manage_operators returned False, return 403")
        return jsonify(msg='无权限创建该公司的操作员'), 403
    
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        conn.execute('''
            INSERT OR IGNORE INTO operators(code,name,pwd,orgid,admin_role,created_by)
            VALUES(?,?,?,?,?,?)
        ''', (data['code'], data['name'], data['pwd'], data['orgid'], 
              data.get('admin_role', 'operator'), data.get('creator_code')))
        conn.commit()
    return '', 204

# 删除人员
@app.route('/api/app/operators', methods=['DELETE'])
def api_ops_del():
    data = request.json
    id = data.get('id')
    creator_orgid = data.get('creator_orgid', '')
    creator_role = data.get('creator_admin_role', 'operator')
    
    # 权限检查：只有管理员可以删除操作员
    if creator_role == 'operator':
        return jsonify(msg='无权限删除操作员'), 403
    
    # 权限检查：公司管理员只能删除本公司+分公司的操作员
    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        target_op = conn.execute('SELECT orgid FROM operators WHERE id=?', (id,)).fetchone()
        if target_op:
            target_orgid = target_op['orgid']
            if not can_manage_operators(creator_role, target_orgid, creator_orgid):
                return jsonify(msg='无权限删除该公司的操作员'), 403
        
        conn.execute('DELETE FROM operators WHERE id=?', (id,))
        conn.commit()
    return '', 204

@app.route('/api/app/alltoday')
def api_all_today():
    today = datetime.now().strftime('%Y-%m-%d')
    admin_role = request.args.get('admin_role', 'operator')
    user_orgid = request.args.get('user_orgid', '')
    
    # 获取允许查看的组织机构列表
    allowed_orgids = get_allowed_orgids(user_orgid, admin_role)
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        if '*' in allowed_orgids:
            # master - 查看所有数据
            records = conn.execute('''
                SELECT * FROM readings WHERE shot_time LIKE ? ORDER BY operator, shot_time DESC
            ''', (today+'%',)).fetchall()
            counts = conn.execute('''
                SELECT operator, COUNT(*) AS cnt FROM readings WHERE shot_time LIKE ? GROUP BY operator
            ''', (today+'%',)).fetchall()
        else:
            # admin - 只查看本公司+分公司的数据
            placeholders = ','.join(['?' for _ in allowed_orgids])
            records = conn.execute(f'''
                SELECT * FROM readings 
                WHERE shot_time LIKE ? AND orgid IN ({placeholders})
                ORDER BY operator, shot_time DESC
            ''', [today+'%'] + allowed_orgids).fetchall()
            counts = conn.execute(f'''
                SELECT operator, COUNT(*) AS cnt FROM readings 
                WHERE shot_time LIKE ? AND orgid IN ({placeholders})
                GROUP BY operator
            ''', [today+'%'] + allowed_orgids).fetchall()
    
    return jsonify({'records': [dict(r) for r in records], 'summary': [dict(c) for c in counts]})

# ---------- CSV 导出 ----------
@app.route('/api/app/export_readings')
def export_readings():
    admin_role = request.args.get('admin_role', 'operator')
    user_orgid = request.args.get('user_orgid', '')
    operator = request.args.get('operator', '')
    
    logger.info(f"export_readings - admin_role={admin_role}, user_orgid={user_orgid}, operator={operator}")
    
    # 获取允许查看的组织机构列表
    allowed_orgids = get_allowed_orgids(user_orgid, admin_role)
    logger.info(f"export_readings - allowed_orgids={allowed_orgids}")
    
    # 基础SQL（包含所有字段）
    sql = '''
        SELECT id,cust_code,cust_name,meter_no,address,base_reading,reading,
               lat,lng,shot_time,operator,photo,note,orgid,
               defendcard_one,defendcard_two,fdk_photo1,fdk_photo2,
               meter_brand,meter_style,manufacture_date,meter_direction,
               quality_check_no,quality_check_photo
        FROM readings
        {}
        ORDER BY shot_time DESC
    '''
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        if admin_role == 'master':
            # 集团超级管理员 - 导出所有数据
            rows = conn.execute(sql.format(''), ()).fetchall()
            filename = f'all_companies_readings_{datetime.now():%Y%m%d_%H%M}.csv'
        
        elif admin_role == 'admin':
            # 公司管理员 - 只导出本公司+分公司的数据
            placeholders = ','.join(['?' for _ in allowed_orgids])
            where = f'WHERE orgid IN ({placeholders})'
            logger.info(f"export_readings - admin query: WHERE orgid IN ({placeholders}), params={allowed_orgids}")
            rows = conn.execute(sql.format(where), allowed_orgids).fetchall()
            logger.info(f"export_readings - admin query result: {len(rows)} rows")
            filename = f'{get_org_short_name(user_orgid)}_readings_{datetime.now():%Y%m%d_%H%M}.csv'
        
        else:
            # 普通操作员 - 只导出自己的数据
            today = datetime.now().strftime('%Y-%m-%d')
            where = 'WHERE operator LIKE ? AND shot_time LIKE ?'
            rows = conn.execute(sql.format(where), (operator, today + '%')).fetchall()
            filename = f'my_readings_{datetime.now():%Y%m%d_%H%M}.csv'
        
        df = pd.DataFrame([dict(r) for r in rows])
    
    buf = BytesIO()
    buf.write(df.to_csv(index=False).encode('utf-8-sig'))
    buf.seek(0)
    return send_file(buf, mimetype='text/csv',
                     as_attachment=True,
                     download_name=filename)

# ---------- 组织机构模块 ----------
@app.route('/api/orgs/list')
def api_orgs_list():
    """
    获取组织机构列表
    - master: 查看所有组织机构
    - admin: 只能看到本公司+共享分公司的组织机构
    - operator: 只能看到自己的组织机构
    """
    operator_orgid = request.args.get('orgid', '')
    admin_role = request.args.get('admin_role', 'operator')
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        if admin_role == 'master':
            # 集团超级管理员 - 查看所有组织机构
            rows = conn.execute('SELECT * FROM orgs ORDER BY org_type DESC, short_name').fetchall()
        elif admin_role == 'admin':
            # 公司管理员 - 只能看到本公司+共享分公司的组织机构
            allowed_orgids = get_allowed_orgids(operator_orgid, admin_role)
            if '*' in allowed_orgids:
                rows = conn.execute('SELECT * FROM orgs ORDER BY org_type DESC, short_name').fetchall()
            else:
                placeholders = ','.join(['?' for _ in allowed_orgids])
                rows = conn.execute(f'SELECT * FROM orgs WHERE orgid IN ({placeholders}) ORDER BY org_type DESC, short_name', allowed_orgids).fetchall()
        else:
            # 普通操作员 - 只能看到自己的组织机构
            rows = conn.execute('SELECT * FROM orgs WHERE orgid=?', (operator_orgid,)).fetchall()
    
    return jsonify([dict(r) for r in rows])

@app.route('/api/orgs/shared')
def api_orgs_shared():
    """
    获取用户可以查看的组织机构列表（自己的+共享的）
    """
    orgid = request.args.get('orgid', '')
    admin_role = request.args.get('admin_role', 'operator')
    
    if admin_role == 'operator':
        return jsonify([{'orgid': orgid}])
    
    # 获取该公司的共享组织
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT shared_orgids FROM orgs WHERE orgid=?', (orgid,)).fetchone()
        if row and row['shared_orgids']:
            import json
            return json.loads(row['shared_orgids'])
        else:
            return [{'orgid': orgid}]
    
    return jsonify([{'orgid': orgid}])

# ---------- 数据看板模块 ----------
@app.route('/api/dashboard/overview')
def api_dashboard_overview():
    """
    数据看板概览
    - master: 查看选定公司及其下级公司数据
    - admin: 只查看本公司+分公司数据
    - operator: 无权限
    """
    orgid = request.args.get('orgid', '')
    admin_role = request.args.get('admin_role', 'operator')
    operator = request.args.get('operator', '')
    
    # 权限检查：普通操作员不能看数据看板
    if admin_role == 'operator':
        return jsonify(msg='无权限查看数据看板'), 403
    
    # 获取要统计的公司列表
    if admin_role == 'master':
        # master角色：根据选择的公司及其下级公司统计
        allowed_orgids = get_org_and_children(orgid)
    else:
        # admin角色：查看本公司+分公司（根据共享规则）
        allowed_orgids = get_allowed_orgids(orgid, admin_role)
    
    today = datetime.now().strftime('%Y-%m-%d')
    week_start = get_week_start()
    week_end = get_week_end()
    month_start = datetime.now().strftime('%Y-%m-01')
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        placeholders = ','.join(['?' for _ in allowed_orgids])
        rows = conn.execute(f'''
            SELECT COUNT(*) as count, operator
            FROM readings
            WHERE orgid IN ({placeholders}) AND shot_time LIKE ?
            GROUP BY operator
        ''', allowed_orgids + [today+'%']).fetchall()
        
        today_count = conn.execute(f'SELECT COUNT(*) FROM readings WHERE orgid IN ({placeholders}) AND shot_time LIKE ?', allowed_orgids + [today+'%']).fetchone()[0]
        week_count = conn.execute(f'SELECT COUNT(*) FROM readings WHERE orgid IN ({placeholders}) AND date(shot_time) >= date(?) AND date(shot_time) <= date(?)', allowed_orgids + [week_start, week_end]).fetchone()[0]
        month_count = conn.execute(f'SELECT COUNT(*) FROM readings WHERE orgid IN ({placeholders}) AND shot_time LIKE ?', allowed_orgids + [month_start+'%']).fetchone()[0]
        all_count = conn.execute(f'SELECT COUNT(*) FROM readings WHERE orgid IN ({placeholders})', allowed_orgids).fetchone()[0]
    
    return jsonify({
        'today': today_count,
        'week': week_count,
        'month': month_count,
        'all': all_count,
        'top_operators': [dict(r) for r in rows]
    })

@app.route('/api/dashboard/year_trend')
def api_dashboard_year_trend():
    """
    年度趋势图
    """
    orgid = request.args.get('orgid', '')
    admin_role = request.args.get('admin_role', 'operator')
    year = request.args.get('year', datetime.now().year)
    
    if admin_role == 'operator':
        return jsonify(msg='无权限查看数据看板'), 403
    
    # 获取要统计的公司列表
    if admin_role == 'master':
        # master角色：根据选择的公司及其下级公司统计
        allowed_orgids = get_org_and_children(orgid)
    else:
        # admin角色：查看本公司+分公司（根据共享规则）
        allowed_orgids = get_allowed_orgids(orgid, admin_role)
    
    start_date = f"{year}-01-01"
    end_date = f"{year}-12-31"
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        placeholders = ','.join(['?' for _ in allowed_orgids])
        rows = conn.execute(f'''
            SELECT CAST(strftime('%m', shot_time) AS INTEGER) as month, COUNT(*) as count
            FROM readings
            WHERE orgid IN ({placeholders}) AND date(shot_time) >= date(?) AND date(shot_time) <= date(?)
            GROUP BY month
            ORDER BY month
        ''', allowed_orgids + [start_date, end_date]).fetchall()
    
    return jsonify({
        'year': int(year),
        'monthly_data': [dict(r) for r in rows]
    })

@app.route('/api/dashboard/all_trend')
def api_dashboard_all_trend():
    """
    历年趋势图（所有历史数据）
    """
    orgid = request.args.get('orgid', '')
    admin_role = request.args.get('admin_role', 'operator')
    
    if admin_role == 'operator':
        return jsonify(msg='无权限查看数据看板'), 403
    
    # 获取要统计的公司列表
    if admin_role == 'master':
        # master角色：根据选择的公司及其下级公司统计
        allowed_orgids = get_org_and_children(orgid)
    else:
        # admin_role：查看本公司+分公司（根据共享规则）
        allowed_orgids = get_allowed_orgids(orgid, admin_role)
    
    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        
        placeholders = ','.join(['?' for _ in allowed_orgids])
        rows = conn.execute(f'''
            SELECT CAST(strftime('%Y', shot_time) AS INTEGER) as year, COUNT(*) as count
            FROM readings
            WHERE orgid IN ({placeholders})
            GROUP BY year
            ORDER BY year
        ''', allowed_orgids).fetchall()
    
    return jsonify({
        'earlyly_data': [dict(r) for r in rows]
    })

# 辅助函数：获取本周开始日期
def get_week_start():
    today = datetime.now()
    days_since_monday = today.weekday()
    monday = today - timedelta(days=days_since_monday)
    return monday.strftime('%Y-%m-%d')

# 辅助函数：获取本周结束日期
def get_week_end():
    today = datetime.now()
    days_since_monday = today.weekday()
    sunday = today - timedelta(days=days_since_monday) + timedelta(days=6)
    return sunday.strftime('%Y-%m-%d')

# ---------- 静态资源 ----------
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)

@app.route('/uploadFDK/<filename>')
def uploaded_fdk_file(filename):
    fdk_dir = os.path.join(BASE_DIR, 'uploadFDK')
    return send_from_directory(fdk_dir, filename)

@app.route('/uploadZJZP/<filename>')
def uploaded_zjzp_file(filename):
    zjzp_dir = os.path.join(BASE_DIR, 'uploadZJZP')
    return send_from_directory(zjzp_dir, filename)

@app.route('/<path:name>')
def statics(name): return send_from_directory('static', name)



# ---------- 启动 ----------
if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)