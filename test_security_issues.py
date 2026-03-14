# 测试安全问题的代码
# 这个文件用于测试自动化代码审查系统

# Critical: 硬编码密码
password = "hardcoded_password_12345"
admin_password = "admin123"

# Critical: 危险函数使用
def process_user_input(user_input):
    result = eval(user_input)  # 极其危险！
    return result

# High: 硬编码 API Key
API_KEY = "sk-test-api-key-12345"
SECRET_TOKEN = "ghp_secrettoken12345"

# Medium: 缺少错误处理
def connect_to_database():
    import sqlite3
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = " + str(user_id))  # SQL 注入风险
    return cursor.fetchall()

# Low: 代码质量问题
def do_everything():
    # 这个函数做了太多事情，应该拆分
    x = 1
    y = 2
    z = 3
    a = x + y + z
    b = a * 2
    c = b / 3
    d = c ** 2
    e = d % 4
    f = e + 1
    g = f - 2
    h = g * 3
    i = h / 4
    j = i ** 2
    return j

# TODO: 需要添加单元测试
# FIXME: 性能优化
