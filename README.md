# Daily AI Scholar

一个自动化的学术论文阅读助手，每天自动选取论文、生成 AI 总结并邮件推送。

## 功能特性

- 📄 **论文管理**：支持上传 PDF 论文到本地库
- 🤖 **AI 总结**：使用 Google Gemini API 自动生成论文总结
- 📧 **邮件推送**：每天自动发送总结到指定邮箱
- 🔍 **自动发现**：从 Semantic Scholar 自动获取高引用论文
- 📋 **阅读队列**：支持指定特定日期阅读特定论文
- ⏰ **定时任务**：自动在每天 06:00 选文总结，07:00 发送邮件

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填写你的 API Key：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入：
- `GEMINI_API_KEY`: Google Gemini API Key
- `SEMANTIC_SCHOLAR_API_KEY`: Semantic Scholar API Key（可选，但推荐）
- `GMAIL_USER`: 你的 Gmail 邮箱
- `GMAIL_PASSWORD`: Gmail 应用专用密码（不是普通密码）

### 3. 初始化数据库

```bash
python init_db.py
```

### 4. 运行 Web 管理界面

```bash
streamlit run src/app.py
```

访问 http://localhost:8501 使用 Web 界面管理论文和配置。

### 5. 启动定时任务服务

```bash
python -m src.scheduler_service
```

## 项目结构

```
daily-ai-scholar/
├── data/
│   ├── papers/          # PDF 论文文件
│   ├── summaries/       # 生成的总结文件
│   ├── database.db      # SQLite 数据库
│   └── secrets/         # 密钥文件（如果需要）
├── src/
│   ├── app.py           # Streamlit Web 应用
│   ├── scheduler_service.py  # 定时任务服务
│   ├── core_logic.py    # 核心业务逻辑
│   ├── db.py            # 数据库操作
│   ├── gemini_client.py # Gemini API 客户端
│   ├── mailer.py        # 邮件发送模块
│   ├── semantic_scholar.py  # Semantic Scholar API 客户端
│   └── utils.py         # 工具函数
├── requirements.txt     # Python 依赖
├── init_db.py          # 数据库初始化脚本
└── README.md           # 本文件
```

## 使用说明

### Web 界面功能

1. **论文库**：上传 PDF 论文，查看所有论文及其状态
2. **阅读队列**：指定特定日期阅读特定论文
3. **历史总结**：查看所有生成的论文总结
4. **配置**：设置 Semantic Scholar 搜索参数、Gemini 模型、收件邮箱等
5. **手动执行**：手动触发选文总结或邮件发送任务

### 定时任务

系统会在每天北京时间：
- **06:00**：自动选文并生成 AI 总结
- **07:00**：自动发送邮件

选文优先级：
1. 阅读队列中指定今天的论文
2. 本地库中未读的论文
3. 从 Semantic Scholar 自动获取的高引用论文

### 配置说明

在 Web 界面的"配置"页面可以设置：

- **Semantic Scholar 配置**：
  - 搜索关键词
  - 最小引用数
  - 年份范围
  - 是否仅开放访问 PDF

- **Gemini 配置**：
  - 使用的模型名称（默认：gemini-2.5-flash）

- **邮件配置**：
  - 收件人邮箱地址

## 部署（使用 systemd）

### 创建定时任务服务

创建 `/etc/systemd/system/daily-ai-scholar-scheduler.service`：

```ini
[Unit]
Description=Daily AI Scholar Scheduler
After=network.target

[Service]
Type=exec
WorkingDirectory=/path/to/daily-ai-scholar
ExecStart=/path/to/venv/bin/python -m src.scheduler_service
Restart=on-failure
RestartSec=10
StartLimitIntervalSec=300
StartLimitBurst=5
Environment=GEMINI_API_KEY=your_key
Environment=SEMANTIC_SCHOLAR_API_KEY=your_key
Environment=GMAIL_USER=your_email
Environment=GMAIL_PASSWORD=your_password

[Install]
WantedBy=multi-user.target
```

### 创建 Web 服务

创建 `/etc/systemd/system/daily-ai-scholar-web.service`：

```ini
[Unit]
Description=Daily AI Scholar Streamlit
After=network.target

[Service]
Type=exec
WorkingDirectory=/path/to/daily-ai-scholar
ExecStart=/path/to/venv/bin/streamlit run src/app.py --server.port 8501 --server.address 0.0.0.0
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 启动服务

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now daily-ai-scholar-scheduler
sudo systemctl enable --now daily-ai-scholar-web
```

### 查看日志

```bash
journalctl -u daily-ai-scholar-scheduler -f
journalctl -u daily-ai-scholar-web -f
```

## 注意事项

1. **Gmail 应用专用密码**：需要使用 Gmail 的"应用专用密码"，不是普通密码。在 Google 账户设置中生成。
2. **API 限制**：注意 Gemini API 和 Semantic Scholar API 的使用限制和配额。
3. **时区设置**：系统使用北京时间（Asia/Shanghai），确保服务器时区正确。
4. **文件存储**：确保 `data/` 目录有足够的存储空间。

## 许可证

MIT License

