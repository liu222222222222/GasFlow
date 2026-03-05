"""
初始化数据脚本
用于初始化组织机构和操作员数据

使用方法：
1. 根据实际情况修改下面的组织机构数据
2. 运行此脚本：python init_data.py
3. 启动应用：python app.py
"""

import sqlite3
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

# ========== 组织机构数据配置 ==========
# 请根据实际情况修改下面的数据
# 格式：(orgid, org_name, short_name, parent_orgid, org_type)
# orgid: 组织机构ID（唯一标识）
# org_name: 组织机构全称
# short_name: 组织机构简称
# parent_orgid: 上级组织机构ID（如果是总公司则为 None）
# org_type: 组织类型（总公司、分公司、子公司等）

ORGS_DATA = [
    # 示例数据，请替换为实际数据
    ('1001', '示例燃气集团有限公司', '集团', None, '总公司'),
    ('100101', '示例燃气股份有限公司第一分公司', '一分公司', '1001', '分公司'),
    ('100102', '示例燃气股份有限公司第二分公司', '二分公司', '1001', '分公司'),
    ('100201', '示例燃气服务公司', '服务公司', None, '子公司'),
]

# ========== 数据共享规则配置 ==========
# 配置哪些组织机构可以共享数据
# 格式：{orgid: [可共享的orgid列表]}
SHARED_ORGS = {
    # 示例配置：集团可以看到所有分公司的数据
    '1001': ['1001', '100101', '100102'],
    # 示例配置：分公司可以看到集团和其他分公司的数据
    '100101': ['1001', '100101', '100102'],
    '100102': ['1001', '100101', '100102'],
}

# ========== 操作员数据配置 ==========
# 格式：(code, name, pwd, orgid, admin_role, created_by)
# code: 操作员代码（登录账号）
# name: 操作员姓名
# pwd: 密码（明文，实际应用中应该加密）
# orgid: 所属组织机构ID
# admin_role: 角色（master=集团超级管理员, admin=公司管理员, operator=普通操作员）
# created_by: 创建者

OPERATORS_DATA = [
    # 示例数据，请替换为实际数据
    ('admin', '管理员', 'admin123', '1001', 'admin', 'system'),
    ('master', '集团超级管理员', 'master123', '1001', 'master', 'system'),
    # 可以添加更多操作员
    # ('op001', '张三', 'password123', '100101', 'operator', 'admin'),
]

# ========== 初始化函数 ==========

def init_orgs():
    """初始化组织机构数据"""
    logger.info("开始初始化组织机构数据...")

    with sqlite3.connect('data/readings.db', timeout=10) as conn:
        # 清空现有数据（可选）
        # conn.execute('DELETE FROM orgs')

        # 插入组织机构数据
        for orgid, org_name, short_name, parent_orgid, org_type in ORGS_DATA:
            conn.execute('''
                INSERT OR REPLACE INTO orgs(orgid, org_name, short_name, parent_orgid, org_type)
                VALUES(?, ?, ?, ?, ?)
            ''', (orgid, org_name, short_name, parent_orgid, org_type))

        # 设置数据共享规则
        for orgid, shared_orgids in SHARED_ORGS.items():
            import json
            conn.execute('UPDATE orgs SET shared_orgids = ? WHERE orgid = ?',
                        (json.dumps(shared_orgids), orgid))

        conn.commit()
        logger.info(f"组织机构数据初始化完成，共插入 {len(ORGS_DATA)} 条记录")

def init_operators():
    """初始化操作员数据"""
    logger.info("开始初始化操作员数据...")

    with sqlite3.connect('data/operators.db', timeout=10) as conn:
        # 插入操作员数据
        for code, name, pwd, orgid, admin_role, created_by in OPERATORS_DATA:
            conn.execute('''
                INSERT OR REPLACE INTO operators(code, name, pwd, orgid, admin_role, created_by)
                VALUES(?, ?, ?, ?, ?, ?)
            ''', (code, name, pwd, orgid, admin_role, created_by))

        conn.commit()
        logger.info(f"操作员数据初始化完成，共插入 {len(OPERATORS_DATA)} 条记录")

def main():
    """主函数"""
    logger.info("=" * 50)
    logger.info("开始初始化数据...")
    logger.info("=" * 50)

    try:
        # 创建 data 目录
        import os
        os.makedirs('data', exist_ok=True)

        # 初始化组织机构
        init_orgs()

        # 初始化操作员
        init_operators()

        logger.info("=" * 50)
        logger.info("数据初始化完成！")
        logger.info("=" * 50)
        logger.info("提示：请检查数据是否正确，然后启动应用：python app.py")

    except Exception as e:
        logger.error(f"初始化失败：{e}")
        raise

if __name__ == '__main__':
    main()