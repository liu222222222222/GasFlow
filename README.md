# GasFlow - 燃气表外勤助手

> 传统行业外勤人员的AI智能抄表工具——自动识别读数、GPS定位、效率提升70%

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.9+-green.svg)
![Flask](https://img.shields.io/badge/Flask-2.2.5-orange.svg)

## ✨ 特性

- 🤖 **AI 智能识别**：基于 YOLOv8 深度学习模型，自动识别燃气表读数和条形码
- 📍 **GPS 定位**：集成 GPS 定位功能，自动记录抄表位置
- 📊 **数据管理**：支持多组织机构管理，数据隔离，权限控制
- 📈 **数据看板**：实时统计今日/本周完成量，可视化展示
- 🔒 **权限控制**：三级权限体系（集团超级管理员、公司管理员、普通操作员）
- 📱 **移动适配**：响应式设计，支持手机、平板、电脑等设备
- 🖼️ **图片管理**：支持燃气表照片、防盗卡照片、质检照片上传
- 💾 **数据导出**：支持数据导出 Excel 格式

## 📸 功能截图

- 智能识别燃气表读数
- GPS 定位记录
- 数据看板统计
- 多组织机构管理
- 权限控制

## 🚀 快速开始

### 环境要求

- Python 3.9 或更高版本
- pip 包管理器

### 安装步骤

1. **克隆仓库**

```bash
git clone https://github.com/liu222222222222/GasSnap.git
cd GasSnap
```

2. **创建虚拟环境**

```bash
python -m venv myenv
# Windows
myenv\Scripts\activate
# Linux/Mac
source myenv/bin/activate
```

3. **安装依赖**

```bash
pip install -r requirements.txt
```

4. **配置应用**

```bash
# 复制配置模板
copy config.example.py config.local.py
```

编辑 `config.local.py`，根据实际情况修改配置：

```python
# 远程接口配置
REMOTE_URL = "https://your-api-url.com/api/customer"
REMOTE_KEY = "your_secret_key_here"

# 默认密码配置
DEFAULT_ADMIN_PASSWORD = "admin123"
DEFAULT_MASTER_PASSWORD = "master123"
```

5. **初始化数据**

编辑 `init_data.py`，根据实际情况修改组织机构和操作员数据：

```python
# 组织机构数据
ORGS_DATA = [
    ('1001', '您的燃气集团有限公司', '集团', None, '总公司'),
    # 添加更多组织机构...
]

# 操作员数据
OPERATORS_DATA = [
    ('admin', '管理员', 'admin123', '1001', 'admin', 'system'),
    # 添加更多操作员...
]
```

运行初始化脚本：

```bash
python init_data.py
```

6. **启动应用**

```bash
python app.py
```

应用将在 `http://localhost:5000` 启动。

7. **登录系统**

- 默认管理员账号：`admin` / `admin123`
- 默认集团超级管理员：`master` / `master123`

> ⚠️ **安全提示**：生产环境请务必修改默认密码！

## 📁 项目结构

```
GasSnap/
├── app.py                    # Flask 后端主程序
├── config.py                 # 配置文件
├── config.example.py         # 配置模板
├── gas_meter_detector.py     # 燃气表检测器
├── init_data.py              # 数据初始化脚本
├── requirements.txt          # Python 依赖
├── README.md                 # 项目说明
├── .gitignore               # Git 忽略文件
├── yolov8m_best.pt          # YOLO 模型文件
├── static/                  # 静态资源
│   ├── css/                 # 样式文件
│   ├── js/                  # JavaScript 文件
│   ├── index.html           # 登录页面
│   ├── scan.html            # 扫描页面
│   ├── dashboard.html       # 数据看板
│   ├── query.html           # 查询页面
│   └── ...                  # 其他页面
├── data/                    # 数据目录（运行时生成）
│   ├── operators.db         # 操作员数据库
│   └── readings.db          # 抄表记录数据库
├── logs/                    # 日志目录（运行时生成）
├── uploads/                 # 燃气表照片上传目录（运行时生成）
├── uploadFDK/               # 防盗卡照片上传目录（运行时生成）
└── uploadZJZP/              # 质检照片上传目录（运行时生成）
```

## 🔧 配置说明

### 远程接口配置

如果您的系统需要从远程接口获取客户信息，请在 `config.local.py` 中配置：

```python
REMOTE_URL = "https://your-api-url.com/api/customer"
REMOTE_KEY = "your_secret_key_here"
```

远程接口需要返回以下格式的 JSON 数据：

```json
{
  "success": true,
  "attributes": {
    "userinfocode": "客户编号",
    "username": "客户姓名",
    "meternumber": "表号",
    "address": "地址",
    "meterbase": "基表读数",
    "orgid": "组织机构ID",
    "f_defendcard_one": "防盗卡号1",
    "f_defendcard_two": "防盗卡号2",
    "f_meter_brand": "表具品牌",
    "f_meter_style": "表具型号",
    "f_manufacture_date": "生产日期"
  }
}
```

### 组织机构配置

在 `init_data.py` 中配置您的组织机构：

```python
ORGS_DATA = [
    # (orgid, org_name, short_name, parent_orgid, org_type)
    ('1001', '燃气集团有限公司', '集团', None, '总公司'),
    ('100101', '第一分公司', '一分公司', '1001', '分公司'),
    ('100102', '第二分公司', '二分公司', '1001', '分公司'),
]
```

### 数据共享规则

配置哪些组织机构可以共享数据：

```python
SHARED_ORGS = {
    '1001': ['1001', '100101', '100102'],  # 集团可以看到所有
    '100101': ['1001', '100101', '100102'],  # 分公司可以看到集团和其他分公司
}
```

## 👥 权限体系

系统支持三级权限：

1. **集团超级管理员 (master)**
   - 查看所有组织机构的数据
   - 管理所有组织机构的操作员
   - 最高权限

2. **公司管理员 (admin)**
   - 查看本公司及共享组织机构的数据
   - 管理本公司及共享组织机构的操作员
   - 创建和编辑组织机构

3. **普通操作员 (operator)**
   - 只能查看和操作自己的抄表记录
   - 完成抄表任务

## 📊 API 接口

主要 API 接口：

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/captcha` | GET | 获取验证码 |
| `/api/login` | POST | 用户登录 |
| `/api/app/scan` | POST | 识别燃气表 |
| `/api/app/save` | POST | 保存抄表记录 |
| `/api/app/query` | GET | 查询抄表记录 |
| `/api/app/today` | GET | 查询今日抄表 |
| `/api/admin/operators` | GET | 查询操作员列表 |
| `/api/admin/operator/add` | POST | 添加操作员 |

## 🔒 安全建议

1. **修改默认密码**：首次部署后立即修改默认管理员密码
2. **使用 HTTPS**：生产环境必须使用 HTTPS，要不然不能定位
3. **配置防火墙**：限制应用服务器的访问
4. **定期备份**：定期备份数据库
5. **日志监控**：定期检查日志文件，发现异常及时处理

## 🐛 常见问题

### Q: 模型文件在哪里？
A: 模型文件 `yolov8m_best.pt` 可以发邮件咨询，或者扫图片wechat，尺寸太大，传不上来。

### Q: 如何自定义识别阈值？
A: 在 `config.local.py` 中修改 `CONF_THRESHOLD` 和 `IOU_THRESHOLD` 参数。

### Q: 如何修改上传图片的最大尺寸？
A: 在 `config.local.py` 中修改 `MAX_IMG_EDGE` 和 `JPEG_QUALITY` 参数。

### Q: 数据库文件在哪里？
A: 数据库文件位于 `data/` 目录下，包括 `operators.db` 和 `readings.db`。

### Q: 如何重置系统？
A: 删除 `data/` 目录下的数据库文件，重新运行 `init_data.py` 初始化脚本。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 开源协议

本项目采用 MIT 协议开源。

## 📮 联系方式

- 项目地址：https://github.com/liu222222222222/GasSnap/
- 问题反馈：https://github.com/liu222222222222/GasSnap/issues
- 邮箱：17251086@qq.com
- Wehcat：
<img width="400" height="400" alt="image" src="https://github.com/user-attachments/assets/0afdc0d6-2110-4257-a9fe-7618478f21dc" />

- 杠杆说AI 公众号：
<img width="400" height="400" alt="image" src="https://github.com/user-attachments/assets/8645b2f6-f133-4d81-b47b-da9871cf2099" />

- 也可以请我喝杯咖啡 &#9749;
<img width="400" height="400" alt="image" src="https://github.com/user-attachments/assets/d0fec072-9d03-4c98-8a49-64f80d703a37" />


## 🙏 致谢

- [YOLOv8](https://github.com/ultralytics/ultralytics) - 目标检测模型
- [Flask](https://flask.palletsprojects.com/) - Web 框架
- [OpenCV](https://opencv.org/) - 图像处理
- [pyzbar](https://github.com/NaturalHistoryMuseum/pyzbar) - 条形码识别

---

**⭐ 如果这个项目对你有帮助，请给个 Star 支持一下！**
**申请虫部落 17251086**
