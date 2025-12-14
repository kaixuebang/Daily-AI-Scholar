"""邮件发送模块"""
import os
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from email.header import Header
import smtplib
import logging
from dotenv import load_dotenv

# 确保加载环境变量
load_dotenv()

logger = logging.getLogger(__name__)


class Mailer:
    """邮件发送器（使用 SMTP）"""
    
    def __init__(self, gmail_user: str = None, gmail_password: str = None):
        """
        初始化邮件发送器
        
        Args:
            gmail_user: Gmail 邮箱地址（如果为 None，从环境变量读取）
            gmail_password: Gmail 应用专用密码（如果为 None，从环境变量读取）
        """
        self.gmail_user = gmail_user or os.getenv("GMAIL_USER")
        self.gmail_password = gmail_password or os.getenv("GMAIL_PASSWORD")
        
        if not self.gmail_user or not self.gmail_password:
            raise ValueError("Gmail 用户名或密码未设置，请设置环境变量 GMAIL_USER 和 GMAIL_PASSWORD")
    
    def send_summary_email(self, to_email: str, subject: str, 
                          summary_html: str, paper_title: str = None,
                          pdf_path: str = None):
        """
        发送论文总结邮件
        
        Args:
            to_email: 收件人邮箱
            subject: 邮件主题
            summary_html: HTML 格式的总结内容（Gemini 直接输出）
            paper_title: 论文标题（可选）
            pdf_path: PDF 文件路径（可选，作为附件）
        """
        try:
            # 创建邮件对象（使用 mixed 类型以支持附件）
            msg = MIMEMultipart('mixed')
            msg['From'] = self.gmail_user
            msg['To'] = to_email
            msg['Subject'] = Header(subject, 'utf-8')
            
            # 创建 alternative 部分用于文本和 HTML
            msg_alternative = MIMEMultipart('alternative')
            msg.attach(msg_alternative)
            
            # 从 HTML 提取纯文本版本（用于不支持 HTML 的邮件客户端）
            import re
            clean_text = re.sub(r'<[^>]+>', '', summary_html)
            clean_text = re.sub(r'\s+', ' ', clean_text).strip()
            clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
            
            # 添加纯文本版本
            text_part = MIMEText(clean_text, 'plain', 'utf-8')
            msg_alternative.attach(text_part)
            
            # 添加 HTML 版本（直接使用 Gemini 输出的 HTML）
            html_part = MIMEText(summary_html, 'html', 'utf-8')
            msg_alternative.attach(html_part)
            
            # 添加 PDF 附件（如果提供）
            if pdf_path:
                pdf_file = Path(pdf_path)
                if pdf_file.exists():
                    logger.info(f"添加 PDF 附件: {pdf_file.name}")
                    with open(pdf_file, 'rb') as f:
                        pdf_attachment = MIMEBase('application', 'pdf')
                        pdf_attachment.set_payload(f.read())
                        encoders.encode_base64(pdf_attachment)
                        pdf_attachment.add_header(
                            'Content-Disposition',
                            f'attachment; filename= {Header(pdf_file.name, "utf-8").encode()}'
                        )
                        msg.attach(pdf_attachment)
                else:
                    logger.warning(f"PDF 文件不存在: {pdf_path}")
            
            # 连接 Gmail SMTP 服务器（参考 mailtest.py 的简单方式）
            logger.info("正在连接 Gmail SMTP 服务器...")
            try:
                server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
                logger.info("SMTP_SSL 连接成功")
            except Exception as e:
                logger.error(f"连接 SMTP 服务器失败: {e}")
                raise
            
            # 登录
            logger.info(f"正在登录 Gmail 账户: {self.gmail_user}")
            try:
                server.login(self.gmail_user, self.gmail_password)
                logger.info("登录成功")
            except Exception as e:
                logger.error(f"Gmail 登录失败: {e}")
                server.quit()
                raise
            
            # 发送邮件
            logger.info(f"正在发送邮件给 {to_email}...")
            try:
                server.sendmail(self.gmail_user, to_email, msg.as_string())
                logger.info("邮件已发送")
            except Exception as e:
                logger.error(f"发送邮件失败: {e}")
                server.quit()
                raise
            
            # 退出
            server.quit()
            logger.info("✅ 邮件发送成功！")
        
        except Exception as e:
            logger.error(f"❌ 邮件发送失败: {e}")
            raise
    
    def _markdown_to_html(self, markdown: str, paper_title: str = None) -> str:
        """
        将 Markdown 转换为美观的 HTML
        
        Args:
            markdown: Markdown 文本
            paper_title: 论文标题
        
        Returns:
            HTML 字符串
        """
        html = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, 'PingFang SC', 'Microsoft YaHei', sans-serif;
            line-height: 1.8;
            color: #2c3e50;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            min-height: 100vh;
        }}
        .email-wrapper {{
            max-width: 800px;
            margin: 0 auto;
            background-color: #ffffff;
            border-radius: 12px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px 30px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 28px;
            font-weight: 600;
            margin-bottom: 10px;
            text-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }}
        .header .subtitle {{
            font-size: 14px;
            opacity: 0.9;
            margin-top: 10px;
        }}
        .container {{
            padding: 40px 30px;
        }}
        h1 {{
            color: #2c3e50;
            font-size: 26px;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 3px solid #667eea;
        }}
        h2 {{
            color: #34495e;
            font-size: 22px;
            margin-top: 35px;
            margin-bottom: 15px;
            padding-left: 15px;
            border-left: 4px solid #667eea;
            background: linear-gradient(to right, rgba(102, 126, 234, 0.1), transparent);
            padding-top: 10px;
            padding-bottom: 10px;
        }}
        h3 {{
            color: #555;
            font-size: 18px;
            margin-top: 25px;
            margin-bottom: 12px;
            font-weight: 600;
        }}
        p {{
            margin: 18px 0;
            text-align: justify;
            color: #444;
            font-size: 15px;
        }}
        ul, ol {{
            margin: 18px 0;
            padding-left: 35px;
        }}
        li {{
            margin: 10px 0;
            color: #444;
            line-height: 1.8;
        }}
        code {{
            background-color: #f4f4f4;
            padding: 3px 8px;
            border-radius: 4px;
            font-family: 'Courier New', 'Consolas', monospace;
            font-size: 14px;
            color: #e83e8c;
        }}
        pre {{
            background-color: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            overflow-x: auto;
            border-left: 4px solid #667eea;
            margin: 20px 0;
        }}
        pre code {{
            background: none;
            padding: 0;
            color: #333;
        }}
        blockquote {{
            border-left: 4px solid #667eea;
            margin: 25px 0;
            padding: 15px 20px;
            background-color: #f8f9fa;
            border-radius: 4px;
            color: #555;
            font-style: italic;
        }}
        strong {{
            color: #2c3e50;
            font-weight: 600;
        }}
        .footer {{
            background-color: #f8f9fa;
            padding: 25px 30px;
            text-align: center;
            color: #666;
            font-size: 13px;
            border-top: 1px solid #e9ecef;
        }}
        .footer p {{
            margin: 5px 0;
            text-align: center;
        }}
        .highlight-box {{
            background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
            border-left: 4px solid #667eea;
            padding: 20px;
            margin: 25px 0;
            border-radius: 6px;
        }}
        @media only screen and (max-width: 600px) {{
            .container {{
                padding: 20px 15px;
            }}
            .header {{
                padding: 30px 20px;
            }}
            h1 {{
                font-size: 22px;
            }}
            h2 {{
                font-size: 20px;
            }}
        }}
    </style>
</head>
<body>
    <div class="email-wrapper">
        <div class="header">
            <h1>📚 Daily AI Scholar</h1>
            <div class="subtitle">每日学术论文总结</div>
        </div>
        <div class="container">
"""
        
        if paper_title:
            html += f"<h1>{paper_title}</h1>\n"
        
        # 改进的 Markdown 到 HTML 转换（处理所有 Markdown 语法）
        import re
        import html as html_escape
        
        # 先转义 HTML 特殊字符，然后处理 Markdown
        def escape_html(text):
            return html_escape.escape(text)
        
        # 处理代码块（先处理，避免被其他规则影响）
        markdown = re.sub(r'```[\s\S]*?```', lambda m: f'<pre style="background-color: #f8f9fa; padding: 15px; border-radius: 6px; border-left: 4px solid #667eea; margin: 15px 0; overflow-x: auto;"><code style="font-family: \'Courier New\', monospace; font-size: 14px;">{escape_html(m.group()[3:-3])}</code></pre>', markdown)
        
        # 处理行内代码
        markdown = re.sub(r'`([^`]+)`', r'<code style="background-color: #f4f4f4; padding: 3px 6px; border-radius: 3px; font-family: \'Courier New\', monospace; font-size: 14px; color: #e83e8c;">\1</code>', markdown)
        
        lines = markdown.split('\n')
        in_list = False
        list_type = None
        
        for line in lines:
            # 跳过代码块（已处理）
            if line.strip().startswith('<pre'):
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                html += f"{line}\n"
                continue
            
            # 标题
            if line.startswith('# '):
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                title_text = escape_html(line[2:].strip())
                html += f'<h1 style="color: #2c3e50; font-size: 26px; margin: 25px 0 15px 0; padding-bottom: 15px; border-bottom: 3px solid #667eea;">{title_text}</h1>\n'
            elif line.startswith('## '):
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                title_text = escape_html(line[3:].strip())
                html += f'<h2 style="color: #34495e; font-size: 22px; margin: 30px 0 15px 0; padding-left: 15px; border-left: 4px solid #667eea; background: linear-gradient(to right, rgba(102, 126, 234, 0.1), transparent); padding-top: 10px; padding-bottom: 10px;">{title_text}</h2>\n'
            elif line.startswith('### '):
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                title_text = escape_html(line[4:].strip())
                html += f'<h3 style="color: #555; font-size: 18px; margin: 25px 0 12px 0; font-weight: 600;">{title_text}</h3>\n'
            # 无序列表
            elif line.strip().startswith('- ') or line.strip().startswith('* '):
                if not in_list:
                    html += '<ul style="margin: 18px 0; padding-left: 35px;">\n'
                    in_list = True
                    list_type = 'ul'
                elif list_type != 'ul':
                    html += f"</{list_type}>\n"
                    html += '<ul style="margin: 18px 0; padding-left: 35px;">\n'
                    list_type = 'ul'
                item_text = escape_html(line.strip()[2:])
                # 处理列表项内的格式
                item_text = re.sub(r'\*\*(.+?)\*\*', r'<strong style="color: #2c3e50; font-weight: 600;">\1</strong>', item_text)
                html += f'<li style="margin: 10px 0; color: #444; line-height: 1.8;">{item_text}</li>\n'
            # 有序列表
            elif any(line.strip().startswith(f'{i}. ') for i in range(1, 10)):
                if not in_list:
                    html += '<ol style="margin: 18px 0; padding-left: 35px;">\n'
                    in_list = True
                    list_type = 'ol'
                elif list_type != 'ol':
                    html += f"</{list_type}>\n"
                    html += '<ol style="margin: 18px 0; padding-left: 35px;">\n'
                    list_type = 'ol'
                # 提取列表项内容
                parts = line.strip().split('. ', 1)
                content = escape_html(parts[1] if len(parts) > 1 else line.strip())
                # 处理列表项内的格式
                content = re.sub(r'\*\*(.+?)\*\*', r'<strong style="color: #2c3e50; font-weight: 600;">\1</strong>', content)
                html += f'<li style="margin: 10px 0; color: #444; line-height: 1.8;">{content}</li>\n'
            # 空行
            elif line.strip() == '':
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                html += "<br>\n"
            # 普通段落
            else:
                if in_list:
                    html += f"</{list_type}>\n"
                    in_list = False
                    list_type = None
                # 转义 HTML
                line_html = escape_html(line)
                # 处理加粗 **text**
                line_html = re.sub(r'\*\*(.+?)\*\*', r'<strong style="color: #2c3e50; font-weight: 600;">\1</strong>', line_html)
                # 处理斜体 *text*
                line_html = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', line_html)
                # 处理链接 [text](url)
                line_html = re.sub(r'\[([^\]]+)\]\(([^\)]+)\)', r'<a href="\2" style="color: #667eea; text-decoration: none;">\1</a>', line_html)
                html += f'<p style="margin: 18px 0; text-align: justify; color: #444; font-size: 15px; line-height: 1.8;">{line_html}</p>\n'
        
        if in_list:
            html += f"</{list_type}>\n"
        
        html += """        </div>
        <div class="footer">
            <p>📧 此邮件由 Daily AI Scholar 自动生成</p>
            <p>如有问题，请检查系统配置</p>
        </div>
    </div>
</body>
</html>"""
        
        return html
    
    def _markdown_to_text(self, markdown: str) -> str:
        """
        将 Markdown 转换为纯文本（移除所有格式）
        
        Args:
            markdown: Markdown 文本
        
        Returns:
            纯文本字符串
        """
        import re
        text = markdown
        
        # 移除代码块（先处理，避免内容被其他规则影响）
        text = re.sub(r'```[\s\S]*?```', '', text)
        
        # 移除行内代码
        text = re.sub(r'`([^`]+)`', r'\1', text)
        
        # 移除标题标记（保留标题文本）
        text = re.sub(r'^#+\s+(.+)$', r'\1', text, flags=re.MULTILINE)
        
        # 移除列表标记（保留内容）
        text = re.sub(r'^[\s]*[-*+]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^[\s]*\d+\.\s+', '', text, flags=re.MULTILINE)
        
        # 移除加粗和斜体标记
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', text)
        
        # 移除链接（保留链接文本）
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        
        # 移除引用标记
        text = re.sub(r'^>\s+', '', text, flags=re.MULTILINE)
        
        # 清理多余空行
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()
    
