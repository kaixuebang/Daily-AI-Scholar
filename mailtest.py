import smtplib
from email.mime.text import MIMEText
from email.header import Header

# ================= 用户配置区域 =================
# 1. 您的 Gmail 邮箱地址
gmail_user = "zousirui2005@gmail.com"  # <--- 请替换这里

# 2. 您的 Gmail 应用专用密码 (16位，通常中间有空格，直接粘贴即可，空格不影响)
gmail_password = "qbwmmzzcukxtfszg"   # <--- 请替换这里

# 3. 收件人配置 (已为您填好)
receiver_email = "harrycn2005@163.com"
subject_content = "test"
body_content = "This is a test email sent from Python via Gmail."
# ==============================================

def send_gmail():
    try:
        # 创建邮件对象
        msg = MIMEText(body_content, 'plain', 'utf-8')
        msg['From'] = gmail_user
        msg['To'] = receiver_email
        msg['Subject'] = Header(subject_content, 'utf-8')

        # 连接 Gmail SMTP 服务器 (SSL 安全连接)
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        
        # 登录
        print("正在登录 Gmail...")
        server.login(gmail_user, gmail_password)
        
        # 发送
        print(f"正在发送邮件给 {receiver_email} ...")
        server.sendmail(gmail_user, receiver_email, msg.as_string())
        
        # 退出
        server.quit()
        print("✅ 邮件发送成功！")

    except Exception as e:
        print(f"❌ 发送失败: {e}")

if __name__ == '__main__':
    send_gmail()